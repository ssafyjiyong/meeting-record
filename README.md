# Meeting Record 🎙️

버튼 하나로 **녹음 → 받아쓰기 → 요약 → 이메일 발송**을 자동화하는 회의/세미나 기록 도구입니다.
온라인 미팅(Zoom·Teams·Google Meet)과 오프라인 미팅을 **동일한 파이프라인**으로 처리합니다.

## 핵심 아이디어

온라인 미팅 도구마다 API/봇을 따로 연동하는 대신, 브라우저가 **마이크 + 시스템(탭/화면) 오디오**를
함께 캡처합니다. 실시간 처리가 필요 없고 음성만으로 충분하므로, 캡처한 오디오를 그대로
받아쓰기·요약하면 온/오프라인 구분 없이 동작합니다.

```
브라우저 (프론트엔드)                       AWS 백엔드
────────────────────                       ─────────────────────────────────
마이크(getUserMedia) ┐                      ┌─▶ S3 (오디오/스크립트/세션)
                     ├─ Web Audio 믹싱 ─업로드─┤
시스템·탭(getDisplayMedia) ┘                 └─▶ Amazon Transcribe (ko-KR/en-US)
                                                      │ 스크립트
                                                      ▼
                                              Bedrock Claude Opus 4.6
                                                      │ 요약(미팅/세미나 템플릿)
                                                      ▼
                                              Amazon SES (이메일 발송)
```

## 기능

- **언어 선택**: 한국어(ko-KR) / 영어(en-US)
- **오디오 소스 선택**: 마이크 / 시스템·탭 오디오 / 둘 다 (믹싱)
- **받아쓰기**: Amazon Transcribe 배치 작업 + 화자 분리(speaker labels)
- **요약**: Bedrock Claude — 미팅/세미나 두 가지 통일 템플릿
- **이메일**: Amazon SES로 요약 + 전체 스크립트 발송
- **원클릭 파이프라인**: 녹음 종료 시 업로드→받아쓰기→요약→(자동)이메일까지 진행

## 디렉터리 구조

```
backend/                FastAPI 백엔드 (로컬 실행 + Lambda 배포 공용)
  app/
    config.py           환경변수 설정
    main.py             FastAPI 앱
    lambda_handler.py   Lambda 어댑터(Mangum)
    routes.py           API 엔드포인트(파이프라인)
    models.py           요청/응답 스키마
    services/
      aws.py            boto3 클라이언트(캐시)
      storage.py        S3 업로드/세션 메타/스크립트
      transcription.py  Amazon Transcribe
      summarization.py  Bedrock Claude
      emailer.py        Amazon SES
      prompts.py        미팅/세미나 × 한/영 요약 템플릿
frontend/               정적 웹앱(녹음 UI)
infra/template.yaml     AWS SAM (S3 + Lambda + HTTP API)
```

## 사전 준비 (AWS)

1. **Bedrock 모델 액세스**: 콘솔에서 사용할 Claude 모델 액세스를 활성화하고,
   리전에서 사용 가능한 모델/추론 프로파일 id를 확인합니다.
   ```bash
   aws bedrock list-inference-profiles --region ap-northeast-2
   ```
   그 값을 `BEDROCK_MODEL_ID`에 설정합니다.
2. **SES 발신자 인증**: `SES_SENDER`로 쓸 이메일(또는 도메인)을 SES에서 인증합니다.
   샌드박스 상태에서는 **수신자도 인증**되어 있어야 메일이 발송됩니다(운영 전 샌드박스 해제 신청).
3. AWS 자격증명(`aws configure`)이 설정되어 있어야 합니다.

## 로컬 개발

> 참고: 의존성(fastapi/pydantic/boto3/mangum)은 이 PC의 **Python 3.14에서도 설치·실행이 확인**되었습니다.
> 다만 **AWS Lambda 런타임은 3.12**이므로, 배포 산출물과 동일하게 맞추려면 3.12 가상환경 사용을 권장합니다.

```bash
# 1) 백엔드
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1      # PowerShell
pip install -r requirements-dev.txt   # 런타임 + 로컬 도구(uvicorn 등)

# 환경변수 설정 (.env.example 참고)
$env:MEDIA_BUCKET="your-bucket"; $env:SES_SENDER="you@dom.com"; $env:BEDROCK_MODEL_ID="..."
uvicorn app.main:app --reload --port 8000

# 2) 프론트엔드 (다른 터미널) — localhost는 보안 컨텍스트라 마이크 사용 가능
cd frontend
python -m http.server 5500
# 브라우저에서 http://localhost:5500 접속
```

`frontend/config.js`의 `API_BASE`를 백엔드 주소(`http://localhost:8000`)로 둡니다.

## 배포 (AWS SAM)

> 📘 **콘솔 기반 단계별 가이드: [docs/DEPLOY.md](docs/DEPLOY.md)** — Bedrock 액세스, SES 인증,
> 백엔드/프론트엔드(S3+CloudFront) 배포, 문제 해결까지 화면 단위로 안내합니다.

```bash
cd infra
sam build
sam deploy --guided \
  --parameter-overrides SesSender=you@dom.com BedrockModelId=global.anthropic.claude-opus-4-6-v1
```

배포 후 출력되는 `ApiUrl`을 `frontend/config.js`의 `API_BASE`에 넣습니다.
프론트엔드는 S3 정적 호스팅, CloudFront, 또는 Amplify Hosting 중 편한 방식으로 배포하세요.
(브라우저의 마이크/화면공유는 **HTTPS 또는 localhost**에서만 동작합니다.)

## 동작 흐름 (API)

| 단계 | 엔드포인트 | 설명 |
|---|---|---|
| 세션 생성 | `POST /api/sessions` | presigned 업로드 URL 발급 |
| 업로드 | (S3 presigned PUT) | 브라우저가 오디오를 직접 S3로 업로드 |
| 받아쓰기 시작 | `POST /api/sessions/{id}/process` | Transcribe 작업 시작 |
| 상태 조회 | `GET /api/sessions/{id}` | 작업 완료 시 스크립트 반환(상태머신 진행) |
| 요약 | `POST /api/sessions/{id}/summarize` | Bedrock 요약 생성 |
| 이메일 | `POST /api/sessions/{id}/email` | SES로 발송 |

## 비용·한계 메모

- Transcribe·Bedrock·SES·S3 사용량만큼 과금됩니다(저volume에서 소액).
- Transcribe 배치 작업은 수십 초~수 분 소요(길이에 비례). 실시간이 아니라 의도된 동작입니다.
- 데스크톱 앱(예: Zoom 클라이언트) 오디오를 잡으려면 화면 공유 시 **전체 화면 + 오디오 공유**를
  선택해야 할 수 있습니다(브라우저/OS 정책에 따라 다름). 브라우저 탭(Meet 등)은 탭 오디오 공유로 충분합니다.
```
