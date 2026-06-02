# 배포 & 설정 가이드 (AWS 콘솔 기준)

이 문서는 **Meeting Record**를 AWS에 배포하고 사용 가능한 상태로 만드는 전 과정을, AWS Management
Console 화면을 중심으로 단계별로 안내합니다. 명령줄(CLI)이 꼭 필요한 부분(백엔드 배포)만 CLI를 사용합니다.

> 전체 소요 시간: 약 40~60분 (Bedrock/SES 승인 대기 제외)
> 리전은 예시로 **서울(ap-northeast-2)** 을 사용합니다. 다른 리전을 쓰면 모든 단계에서 동일 리전을 유지하세요.

---

## 0. 준비물 체크리스트

- [ ] AWS 계정 (결제 활성화)
- [ ] 관리자 권한 또는 아래 서비스 권한: S3, Lambda, API Gateway, CloudFormation, IAM, Transcribe, Bedrock, SES, CloudFront
- [ ] 로컬에 설치: [AWS CLI](https://aws.amazon.com/cli/), [AWS SAM CLI](https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/install-sam-cli.html), Python 3.12
- [ ] 발신용 이메일 주소 1개 (예: `notify@yourdomain.com` 또는 개인 Gmail 가능)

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

1. Console 검색창에 **SES** → **Amazon Simple Email Service** 진입 (리전 = 서울 확인).
2. 좌측 **Identities** → **Create identity**.
3. **Email address** 선택 → 발신용 이메일 입력 → **Create identity**.
4. 해당 메일함으로 온 **확인 메일의 링크 클릭** → 상태가 **Verified** 로 변경됨.

### 샌드박스(Sandbox) 주의
신규 계정의 SES는 **샌드박스 상태**라 **인증된 주소로만** 발송 가능합니다.

- 테스트 단계: **수신자 이메일도** 위 2~4번 방식으로 각각 인증하면 바로 사용 가능.
- 운영 단계: SES 좌측 **Account dashboard** → **Request production access** 로 샌드박스 해제 신청
  (사용 목적/예상 발송량 기재, 보통 24시간 내 승인).

> 인증한 발신 주소(예: `notify@yourdomain.com`)를 메모해 둡니다 → 4단계에서 `SesSender`로 사용.

---

## 3. 배포 자격증명 준비 (AWS CLI)

SAM 배포는 로컬에서 AWS 자격증명으로 실행됩니다.

1. Console 검색창에 **IAM** → **Users** → **Create user**.
2. 사용자 이름 입력(예: `meeting-record-deployer`) → **Next**.
3. 권한: 테스트라면 **AdministratorAccess** 정책을 연결(운영 시에는 최소권한으로 축소 권장) → 사용자 생성.
4. 생성된 사용자 → **Security credentials** 탭 → **Create access key** → 용도 **CLI** 선택 →
   **Access key ID / Secret access key** 발급(한 번만 표시되므로 안전하게 보관).
5. 로컬 터미널에서 설정:
   ```bash
   aws configure
   # AWS Access Key ID:     (위에서 발급한 값)
   # AWS Secret Access Key: (위에서 발급한 값)
   # Default region name:   ap-northeast-2
   # Default output format:  json
   ```
6. 확인:
   ```bash
   aws sts get-caller-identity
   ```

---

## 4. 백엔드 배포 (AWS SAM)

백엔드(FastAPI on Lambda + API Gateway + S3)는 `infra/template.yaml` 한 파일로 배포됩니다.

```bash
cd meeting-record/infra
sam build
sam deploy --guided
```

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
