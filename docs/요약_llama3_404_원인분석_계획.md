# 요약 에러 "model 'llama3' not found (404)" 원인 분석 계획

## 1. 현상

- **에러 메시지:** `Error during summarization: model 'llama3' not found (status code: 404)`
- **표시 위치:** Editor 화면의 요약 영역 (저장된 JSON의 `summary` 필드)
- **영향:** 해당 회의는 과거 파이프라인 실행 시 요약 단계에서 실패한 결과가 그대로 저장된 상태

## 2. 원인 추적 경로

### 2.1 저장된 데이터로 확인한 사실

- `data/recordings/web_meeting_20260210_*.json` 등에 위 에러 문자열이 **이미 저장**되어 있음.
- 즉, **과거에 파이프라인 실행 시** 요약 단계에서 `model_name='llama3'` 로 Ollama를 호출했고, 404가 발생한 뒤 그 결과가 JSON에 기록된 상태.

### 2.2 코드상에서 "llama3"가 나올 수 있는 경로

| 단계 | 위치 | 내용 |
|------|------|------|
| 1 | **업로드 API** | `upload.py`: `model_name: str = Form(None)` → 클라이언트가 보낸 `model_name` 값을 그대로 사용 |
| 2 | **스트리밍 녹음** | `stream.py`: `run_pipeline_background(str(audio_path))` → **model_name 인자 없음** → `None` 전달 |
| 3 | **파이프라인** | `pipeline.run(audio_path, None, model_name)` → `Summarizer(model_name=model_name)` |
| 4 | **Summarizer** | `model_name`이 `None` 또는 `"auto"`면 `.env`의 `OLLAMA_MODEL` 또는 자동 선택 사용. **그 외 값은 그대로 Ollama에 전달** |

결론: **`model_name='llama3'`가 들어오는 경우는 다음 둘 중 하나.**

- **A.** 업로드 시 **프론트/클라이언트가 `model_name`으로 `"llama3"`를 전송**한 경우  
  (예: 예전 UI에 "llama3" 옵션이 있었거나, 다른 클라이언트에서 해당 값으로 요청)
- **B.** **스트리밍은 model_name 미전달(None)** → 이때는 `Summarizer`가 `OLLAMA_MODEL`만 사용.  
  따라서 **과거 어느 시점에 `.env`에 `OLLAMA_MODEL=llama3`** 로 되어 있었을 가능성

### 2.3 현재 코드/설정 확인 결과

- **프로젝트 코드:** 기본값은 모두 `llama3.1:8b`. `"llama3"` 문자열을 쓰는 곳 없음 (문서/주석 제외).
- **.env:** 현재 `OLLAMA_MODEL=llama3.1:8b` 로 설정되어 있음.
- **업로드 폼(Upload.tsx):** 모델 옵션에 `llama3` 없음 (`llama3.1:8b` 등만 존재).

따라서 **과거 데이터**에 대해서는:

- 해당 회의가 **업로드**로 처리됐다면 → 당시 요청에 `model_name=llama3`가 포함됐을 가능성.
- **웹 스트리밍 녹음**으로 생성된 `web_meeting_*` 라면 → 당시 **서버의 .env에 `OLLAMA_MODEL=llama3`** 가 있었을 가능성이 높음.

## 3. 원인 확정을 위한 추가 확인 계획

1. **서버/백엔드 로그**
   - 파이프라인 실행 시 `model_name`을 로그로 남기기 (예: `services.run_pipeline_background` 진입 시, `pipeline.run` 호출 직전에 `model_name` 출력).
   - 다음 업로드/스트리밍 후 로그에 찍힌 `model_name`이 무엇인지 확인.

2. **업로드 API 요청 검사**
   - `upload.py`에서 `model_name` 수신 값을 로그로 출력 (예: `logger.info(f"upload model_name={model_name!r}")`).
   - 프론트에서 실제 전송하는 `FormData`의 `model_name` 값 확인 (개발자 도구 Network 탭).

3. **.env 이력**
   - 해당 환경에서 예전에 `OLLAMA_MODEL=llama3` 로 바꾼 적이 있는지 확인 (배포 스크립트, 다른 브랜치, 다른 머신 등).

4. **재현 테스트**
   - 의도적으로 `model_name="llama3"` 로 업로드 API를 호출했을 때, 동일한 404 에러 메시지가 JSON `summary`에 저장되는지 확인.

## 4. 재발 방지 및 이미 저장된 에러 대응

- **백엔드:** `model_name`이 `"llama3"`(또는 설치되지 않은 구 모델명)일 때, 자동으로 `.env`의 `OLLAMA_MODEL`로 치환하거나, 허용 목록에 없으면 기본값 사용. (이미 `Summarizer`에 fallback 로직이 있으면, **업로드/스트리밍에서 넘기기 전에** 정규화해 두면 좋음.)
- **스트리밍:** `stream.py`에서 `run_pipeline_background(str(audio_path), None)` 처럼 `model_name`을 명시적으로 `None`으로 두어, 항상 `.env` 기본값을 쓰도록 통일.
- **이미 저장된 회의:** Editor에서 "요약 다시 생성" 버튼을 두고, 해당 회의 전사본으로 다시 요약 API를 호출해 `summary`만 갱신하는 플로우 추가 검토.

이 문서는 위 계획대로 로그/재현을 진행하면서 원인을 확정하고, 재발 방지 조치를 적용할 때 참고용으로 사용하면 됩니다.
