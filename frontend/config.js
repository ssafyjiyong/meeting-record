// Frontend configuration. After deploying the backend, set API_BASE to your
// API Gateway / Lambda URL (e.g. "https://abc123.execute-api.ap-northeast-2.amazonaws.com").
// For local development with `uvicorn`, leave it as the localhost default.
window.MEETING_RECORD_CONFIG = {
  API_BASE: "http://localhost:8000",
};
