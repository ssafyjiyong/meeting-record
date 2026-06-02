# 배포 & 설정 가이드 (AWS 콘솔 기준)

이 문서는 **Meeting Record**를 AWS에 배포하고 사용 가능한 상태로 만드는 전 과정을, AWS Management
Console 화면을 중심으로 단계별로 안내합니다. 명령줄(CLI)이 꼭 필요한 부분(백엔드 배포)만 CLI를 사용합니다.

> 전체 소요 시간: 약 40~60분 (Bedrock/SES 승인 대기 제외)
> 리전은 예시로 **서울(ap-northeast-2)** 을 사용합니다. 다른 리전을 쓰면 모든 단계에서 동일 리전을 유지하세요.

---

## 0. 준비물 체크리스트

- [ ] AWS 계정 (결제 활성화)
- [ ] 관리자 권한 또는 아래 서비스 권한: S3, Lambda, API Gateway, CloudFormation, Transcribe, Bedrock, SES, CloudFront
- [ ] 발신용 이메일 주소 1개 (예: `notify@yourdomain.com` 또는 개인 Gmail 가능)

> ✅ **배포는 AWS CloudShell(브라우저 터미널)에서 진행하는 것을 권장합니다.** AWS CLI·SAM CLI·git·python이
> 미리 설치돼 있고, **콘솔 로그인 자격증명을 그대로 사용**하므로 별도 IAM 액세스 키 발급이 필요 없습니다.
> (로컬 PC에서 하려면 AWS CLI·SAM CLI·Python 3.12를 직접 설치하면 됩니다 — 선택 사항.)

---

## 1. Bedrock 모델 액세스 활성화

요약 기능은 Bedrock의 Claude Opus 4.6 (`global.anthropic.claude-opus-4-6-v1`)를 사용합니다.

1. AWS Console 우측 상단에서 **리전을 서울(ap-northeast-2)** 로 선택.
2. 검색창에 **Bedrock** 입력 → **Amazon Bedrock** 진입.
3. 좌측 메뉴 하단 **Model access**(모델 액세스) 클릭.
4. **Enable specific models** (또는 **Modify model access**) 클릭.
5. 목록에서 **Anthropic › Claude Opus 4.6** 체크 → **Next** → **Submit**.
6. 상태가 **Access granted** 로 바뀌면 완료(보통 즉시~수 분).

> 💡 `global.` 로 시작하는 ID는 **크로스 리전 추론 프로파일**입니다. 만약 배포 후 요약 단계에서
> "model id not found" 류 오류가 나면, Bedrock 콘솔의 **Inference profiles** 또는 아래 CLI로
> 본인 계정/리전에서 유효한 ID를 확인해 `BEDROCK_MODEL_ID`를 교체하세요.
> ```bash
> aws bedrock list-inference-profiles --region ap-northeast-2
> ```

---

## 2. SES 발신 이메일 인증

이메일 발송에는 Amazon SES를 사용합니다. 발신자 주소를 먼저 인증해야 합니다.

> ⚠️ **"설정 시작(Get started)" 마법사를 쓰지 마세요.** 그 마법사는 *도메인 인증*을 요구해
> DNS 레코드를 넣어야 하므로 복잡합니다. 아래처럼 **이메일 주소 하나만 인증**하면 DNS 없이 끝납니다.
> (이미 마법사 안에 들어와 있다면 화면 오른쪽 아래 **"취소"** 를 눌러 빠져나오세요.)

### 2-A. 이메일 주소 인증 (권장 · DNS 불필요)

1. Console 검색창에 **SES** 입력 → **Amazon Simple Email Service** 진입 (우측 상단 리전 = **서울** 확인).
2. 왼쪽 메뉴 **구성(Configuration) → 자격 증명(Identities)** 클릭.
3. 오른쪽 **자격 증명 생성(Create identity)** 클릭.
4. 자격 증명 유형에서 **이메일 주소(Email address)** 선택.
5. 발신용 이메일 입력 (개인 Gmail 예: `you@gmail.com` 도 가능) → **자격 증명 생성(Create identity)** 클릭.
6. 입력한 메일함에 온 **AWS 확인 메일의 링크 클릭**.
7. SES 화면에서 상태가 **확인됨(Verified)** 으로 바뀌면 완료 ✅.

### 2-B. 샌드박스(Sandbox) 주의 — 받는 사람도 인증

신규 계정의 SES는 **샌드박스 상태**라 **인증된 주소끼리만** 메일이 오갑니다.

- 테스트 단계: **메일을 받을 주소도** 위 2-A의 3~7번을 똑같이 반복해 인증하세요.
- 운영 단계(아무에게나 발송): SES 왼쪽 **계정 대시보드(Account dashboard)** →
  **프로덕션 액세스 요청(Request production access)** 으로 샌드박스 해제 신청
  (사용 목적/예상 발송량 기재, 보통 24시간 내 승인).

> 인증한 발신 주소를 메모해 둡니다 → 4단계에서 `SesSender` 값으로 사용.

### 2-C. (선택) 도메인을 쓰고 싶다면

회사 도메인(예: `yourcompany.com`)으로 발신하려면 도메인 인증이 필요합니다. DNS 관리가 가능해야 합니다.

1. 자격 증명 생성 시 유형을 **도메인(Domain)** 으로 선택, 도메인 입력. **MAIL FROM 도메인은 비워도 됩니다.**
2. 생성 후 SES가 보여주는 **CNAME(DKIM) 레코드 3개**(및 안내된 레코드)를 도메인의 DNS에 추가.
   - Route 53을 쓰면 **"Route 53에 레코드 게시(Publish records to Route 53)"** 버튼으로 자동 추가.
   - 외부 등록기관(가비아/Cloudflare 등)은 해당 CNAME들을 수동 입력.
3. 전파 후(수 분~수십 분) 상태가 **확인됨** 으로 바뀌면 완료. 이후 `SesSender`는 그 도메인의 주소(예: `notify@yourcompany.com`)를 사용.

---

## 3. CloudShell 열고 코드 가져오기

배포는 **AWS CloudShell**에서 진행합니다. 콘솔 로그인 자격증명을 그대로 쓰므로 IAM 액세스 키 발급이
필요 없습니다.

### 3-1. CloudShell 열기
1. AWS Console 우측 상단 **리전을 서울(ap-northeast-2)** 로 선택.
2. 상단 바의 **터미널 아이콘(`>_`)** 클릭 → CloudShell이 열립니다(처음엔 1분 정도 준비).
3. 확인:
   ```bash
   aws sts get-caller-identity   # 본인 계정/사용자가 보이면 OK
   sam --version                 # SAM CLI 버전 출력
   make --version || sudo dnf install -y make   # make 없으면 설치
   ```

### 3-2. 프로젝트 코드 올리기 (둘 중 하나)

**방법 A — Git 원격이 있는 경우(권장):**
```bash
git clone <YOUR_REPO_URL> meeting-record
cd meeting-record
```

**방법 B — 로컬 파일을 압축해 업로드:**
1. 로컬에서 `meeting-record` 폴더를 zip으로 압축(`.git`, `.venv` 제외).
2. CloudShell 우측 상단 **Actions(작업) → Upload file** 로 zip 업로드.
3. CloudShell에서:
   ```bash
   unzip meeting-record.zip -d meeting-record && cd meeting-record
   ```

---

## 4. 백엔드 배포 (AWS SAM)

백엔드(FastAPI on Lambda + API Gateway + S3)는 `infra/template.yaml` 한 파일로 배포됩니다.
빌드는 Docker 없이 동작하도록 구성돼 있어 CloudShell에서 바로 됩니다(Makefile 빌드).

```bash
cd infra
sam build
sam deploy --guided
```

> `sam build`가 `python3 -m pip ... --python-version 3.12 --only-binary=:all:` 로 Lambda용
> 올바른 패키지를 내려받습니다. CloudShell의 파이썬 버전과 무관하게 동작합니다.

`--guided` 진행 중 입력값:

| 프롬프트 | 입력 |
|---|---|
| Stack Name | `meeting-record` |
| AWS Region | `ap-northeast-2` |
| Parameter BedrockModelId | `global.anthropic.claude-opus-4-6-v1` (기본값 Enter) |
| Parameter SesSender | 2단계에서 인증한 발신 이메일 |
| Parameter CorsOrigins | 우선 `*` (프론트 도메인 확정 후 좁히기 권장) |
| Confirm changes before deploy | `y` |
| Allow SAM CLI IAM role creation | `y` |
| Disable rollback | `N` |
| Save arguments to configuration file | `y` (다음부터 `sam deploy`만으로 재배포) |

배포가 끝나면 **Outputs** 에 다음이 출력됩니다. 메모하세요.

```
ApiUrl            = https://xxxxxxxx.execute-api.ap-northeast-2.amazonaws.com
MediaBucketName   = meeting-record-mediabucket-xxxxxxxx
```

> 콘솔에서 확인하려면: **CloudFormation → Stacks → meeting-record → Outputs** 탭.

---

## 5. 프론트엔드 설정 & 배포 (S3 + CloudFront)

### 5-1. API 주소 연결
`frontend/config.js` 를 열어 4단계의 `ApiUrl` 로 교체:

```js
window.MEETING_RECORD_CONFIG = {
  API_BASE: "https://xxxxxxxx.execute-api.ap-northeast-2.amazonaws.com",
};
```

### 5-2. 프론트엔드용 S3 버킷 생성 (콘솔)
1. Console → **S3** → **Create bucket**.
2. 버킷 이름(전역 고유, 예: `meeting-record-web-yourname`), 리전 서울 → **Create bucket**.
3. 생성한 버킷 → **Objects** → **Upload** → `frontend/` 안의 `index.html`, `app.js`,
   `config.js`, `styles.css` 4개 파일 업로드.

### 5-3. CloudFront 배포 (HTTPS 필수)
> 브라우저의 **마이크/화면공유는 HTTPS(또는 localhost)에서만** 동작하므로 CloudFront로 HTTPS를 제공합니다.

1. Console → **CloudFront** → **Create distribution**.
2. **Origin domain**: 위 S3 버킷 선택.
3. **Origin access**: **Origin access control settings (recommended)** 선택 →
   **Create control setting** → 생성. (S3를 비공개로 두고 CloudFront만 접근)
4. **Default root object**: `index.html` 입력.
5. **Viewer protocol policy**: **Redirect HTTP to HTTPS**.
6. **Create distribution** 클릭.
7. 배포 후 상단에 **"버킷 정책 업데이트" 안내 배너** 가 뜨면 **Copy policy** → S3 버킷의
   **Permissions → Bucket policy → Edit** 에 붙여넣고 저장(CloudFront가 S3를 읽도록 허용).
8. 배포 상태가 **Enabled** 가 되면 **Distribution domain name**
   (예: `https://d123abc.cloudfront.net`) 으로 접속.

> 파일을 다시 올린 뒤 변경이 안 보이면: CloudFront → 해당 배포 → **Invalidations** →
> **Create invalidation** → `/*` 로 캐시 무효화.

### 5-4. CORS 좁히기 (권장)
프론트 도메인이 확정됐으면 보안을 위해 백엔드 CORS를 그 도메인으로 제한:
```bash
cd infra
sam deploy --parameter-overrides \
  SesSender=notify@yourdomain.com \
  CorsOrigins=https://d123abc.cloudfront.net
```
S3 미디어 버킷의 CORS(`AllowedOrigins`)도 동일 도메인으로 좁히려면
`infra/template.yaml`의 `MediaBucket › CorsConfiguration`을 수정 후 재배포하세요.

---

## 6. 동작 테스트

1. CloudFront 도메인(HTTPS)으로 접속.
2. 언어/형식/제목 선택, 수신자 입력(샌드박스면 인증된 주소).
3. **녹음 시작** → 브라우저가 마이크 권한 요청 → 허용.
   - "시스템/탭 오디오 포함"을 켰다면 화면 공유 창에서 공유할 탭/화면 선택 +
     **"오디오 공유" 체크** (온라인 미팅 탭 소리를 잡으려면 필수).
4. 잠깐 말하고 **녹음 종료**.
5. 스테퍼가 업로드 → 받아쓰기 → 요약 순으로 진행되고 요약이 표시됨.
6. **이메일 발송**(또는 자동 발송 체크 시 자동)으로 수신 확인.

---

## 7. 문제 해결

| 증상 | 원인/해결 |
|---|---|
| 마이크/화면공유 창이 안 뜸 | HTTP로 접속함. **HTTPS(CloudFront)** 또는 `localhost`로 접속 |
| 시스템 오디오가 안 잡힘 | 화면 공유 시 **"오디오 공유"** 미체크. 데스크톱 앱은 **전체 화면 + 오디오** 공유 필요(OS 정책) |
| 업로드 403 | S3 미디어 버킷 CORS의 `AllowedOrigins`에 프론트 도메인 누락 |
| 받아쓰기가 끝나지 않음 | 오디오 길이에 비례해 수십 초~수 분 소요(배치). Transcribe 콘솔 → **Transcription jobs** 에서 상태 확인 |
| 요약 단계 오류(model id) | 1단계 모델 액세스 미승인 또는 ID 불일치 → `BEDROCK_MODEL_ID` 교체 후 재배포 |
| 이메일 미수신 | SES 샌드박스에서 **수신자 미인증**, 또는 발신자 미인증. 2단계 확인 |
| Lambda 타임아웃 | 긴 요약 시 `infra/template.yaml`의 `Timeout` 상향 후 재배포 |

---

## 8. 비용 메모 (저volume 기준 소액)

- **Transcribe**: 오디오 분량당 과금(분 단위).
- **Bedrock(Claude Opus 4.6)**: 입력/출력 토큰당 과금 — 스크립트가 길면 비용↑.
- **SES**: 발송 건당 소액.
- **S3/Lambda/API Gateway/CloudFront**: 트래픽·요청량 기준 소액. 오디오는 30일 후 자동 삭제(수명주기 규칙).

> 비용 통제: 미디어 버킷 수명주기(이미 30일), Bedrock `BEDROCK_MAX_TOKENS` 조정, 필요 시
> 긴 스크립트는 분할 요약 로직 추가를 고려하세요.
