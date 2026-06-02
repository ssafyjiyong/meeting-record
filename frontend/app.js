"use strict";

const API = (window.MEETING_RECORD_CONFIG || {}).API_BASE || "http://localhost:8000";

const $ = (id) => document.getElementById(id);
const recordBtn = $("record-btn");
const statusEl = $("status");

let recorder = null;
let chunks = [];
let streams = [];
let audioCtx = null;
let timerInterval = null;
let startedAt = 0;
let currentSession = null;

// ---- UI helpers -----------------------------------------------------------

function setStatus(msg, isError = false) {
  statusEl.textContent = msg;
  statusEl.classList.toggle("error", isError);
}

function setStep(name, state) {
  const li = document.querySelector(`#steps li[data-step="${name}"]`);
  if (!li) return;
  li.classList.remove("active", "done");
  if (state) li.classList.add(state);
}

function resetSteps() {
  document.querySelectorAll("#steps li").forEach((li) => li.classList.remove("active", "done"));
}

function formatTime(sec) {
  const m = String(Math.floor(sec / 60)).padStart(2, "0");
  const s = String(sec % 60).padStart(2, "0");
  return `${m}:${s}`;
}

// ---- Recording ------------------------------------------------------------

async function buildMixedStream() {
  streams = [];
  audioCtx = new (window.AudioContext || window.webkitAudioContext)();
  const dest = audioCtx.createMediaStreamDestination();
  let haveSource = false;

  if ($("capture-mic").checked) {
    const mic = await navigator.mediaDevices.getUserMedia({ audio: true });
    streams.push(mic);
    audioCtx.createMediaStreamSource(mic).connect(dest);
    haveSource = true;
  }

  if ($("capture-system").checked) {
    // getDisplayMedia requires a video track in most browsers; we keep audio only.
    const disp = await navigator.mediaDevices.getDisplayMedia({ video: true, audio: true });
    streams.push(disp);
    if (disp.getAudioTracks().length === 0) {
      setStatus("⚠️ 시스템 오디오가 캡처되지 않았습니다. 공유 시 '오디오 공유'를 체크하세요.", true);
    } else {
      audioCtx.createMediaStreamSource(disp).connect(dest);
      haveSource = true;
    }
    // We don't need the video frames — stop the video track to save resources.
    disp.getVideoTracks().forEach((t) => (t.enabled = false));
  }

  if (!haveSource) throw new Error("선택된 오디오 소스가 없습니다.");
  return dest.stream;
}

function stopAllTracks() {
  streams.forEach((s) => s.getTracks().forEach((t) => t.stop()));
  streams = [];
  if (audioCtx) { audioCtx.close().catch(() => {}); audioCtx = null; }
}

async function startRecording() {
  resetSteps();
  $("output").classList.add("hidden");
  setStatus("");
  try {
    const mixed = await buildMixedStream();
    chunks = [];
    const mime = MediaRecorder.isTypeSupported("audio/webm;codecs=opus") ? "audio/webm;codecs=opus" : "audio/webm";
    recorder = new MediaRecorder(mixed, { mimeType: mime });
    recorder.ondataavailable = (e) => { if (e.data.size > 0) chunks.push(e.data); };
    recorder.onstop = onRecordingStopped;
    recorder.start(1000);

    recordBtn.classList.add("recording");
    recordBtn.textContent = "■ 녹음 종료";
    setStep("record", "active");
    startedAt = Date.now();
    timerInterval = setInterval(() => {
      $("timer").textContent = formatTime(Math.floor((Date.now() - startedAt) / 1000));
    }, 500);
  } catch (err) {
    setStatus("녹음 시작 실패: " + err.message, true);
    stopAllTracks();
  }
}

function stopRecording() {
  if (recorder && recorder.state !== "inactive") recorder.stop();
  clearInterval(timerInterval);
  recordBtn.classList.remove("recording");
  recordBtn.textContent = "● 녹음 시작";
}

// ---- Pipeline -------------------------------------------------------------

async function api(path, options = {}) {
  const res = await fetch(API + path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!res.ok) {
    const detail = await res.text();
    throw new Error(`${res.status}: ${detail}`);
  }
  return res.json();
}

async function onRecordingStopped() {
  setStep("record", "done");
  const blob = new Blob(chunks, { type: "audio/webm" });
  stopAllTracks();
  recordBtn.disabled = true;
  try {
    await runPipeline(blob);
  } catch (err) {
    setStatus("처리 실패: " + err.message, true);
  } finally {
    recordBtn.disabled = false;
  }
}

async function runPipeline(blob) {
  // 1) Create session + get presigned upload URL.
  setStatus("세션 생성 중...");
  const session = await api("/api/sessions", {
    method: "POST",
    body: JSON.stringify({
      language: $("language").value,
      mode: $("mode").value,
      title: $("title").value,
      content_type: "audio/webm",
      ext: "webm",
    }),
  });
  currentSession = session;

  // 2) Upload audio to S3.
  setStep("upload", "active");
  setStatus("오디오 업로드 중...");
  const put = await fetch(session.upload_url, {
    method: "PUT",
    headers: { "Content-Type": session.content_type },
    body: blob,
  });
  if (!put.ok) throw new Error("업로드 실패 (" + put.status + ")");
  setStep("upload", "done");

  // 3) Start transcription.
  setStep("transcribe", "active");
  setStatus("받아쓰기 시작...");
  await api(`/api/sessions/${session.id}/process`, {
    method: "POST",
    body: JSON.stringify({ media_format: "webm" }),
  });

  // 4) Poll until transcribed.
  const state = await pollUntil(session.id, (s) => ["transcribed", "failed"].includes(s.status));
  if (state.status === "failed") throw new Error(state.error || "받아쓰기 실패");
  setStep("transcribe", "done");
  $("transcript").textContent = state.transcript_by_speaker || state.transcript;

  // 5) Summarize.
  setStep("summarize", "active");
  setStatus("요약 생성 중...");
  const summarized = await api(`/api/sessions/${session.id}/summarize`, {
    method: "POST",
    body: JSON.stringify({}),
  });
  setStep("summarize", "done");
  $("summary").textContent = summarized.summary;
  $("output").classList.remove("hidden");

  // 6) Optional auto-email.
  if ($("auto-email").checked && recipients().length) {
    await sendEmail();
  } else {
    setStatus("✅ 완료. 요약을 확인하세요.");
  }
}

async function pollUntil(id, predicate, intervalMs = 4000, timeoutMs = 30 * 60 * 1000) {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    const state = await api(`/api/sessions/${id}`);
    if (predicate(state)) return state;
    setStatus(`받아쓰기 진행 중... (${state.status})`);
    await new Promise((r) => setTimeout(r, intervalMs));
  }
  throw new Error("시간 초과");
}

function recipients() {
  return $("recipients").value.split(",").map((s) => s.trim()).filter(Boolean);
}

async function sendEmail() {
  if (!currentSession) return;
  const to = recipients();
  if (!to.length) { setStatus("수신자를 입력하세요.", true); return; }
  setStep("email", "active");
  setStatus("이메일 발송 중...");
  await api(`/api/sessions/${currentSession.id}/email`, {
    method: "POST",
    body: JSON.stringify({ recipients: to, include_transcript: true }),
  });
  setStep("email", "done");
  setStatus("✅ 이메일을 발송했습니다.");
}

// ---- Events ---------------------------------------------------------------

recordBtn.addEventListener("click", () => {
  if (recorder && recorder.state === "recording") stopRecording();
  else startRecording();
});

document.querySelectorAll(".tab").forEach((tab) => {
  tab.addEventListener("click", () => {
    document.querySelectorAll(".tab").forEach((t) => t.classList.remove("active"));
    tab.classList.add("active");
    const which = tab.dataset.tab;
    $("summary").classList.toggle("hidden", which !== "summary");
    $("transcript").classList.toggle("hidden", which !== "transcript");
  });
});

$("email-btn").addEventListener("click", () => sendEmail().catch((e) => setStatus(e.message, true)));
$("copy-btn").addEventListener("click", () => {
  navigator.clipboard.writeText($("summary").textContent).then(() => setStatus("요약을 복사했습니다."));
});
