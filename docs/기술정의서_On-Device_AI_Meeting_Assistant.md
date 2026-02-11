# On-Device AI Meeting Assistant 기술 정의서 (Technical Specification)

**문서 버전:** 1.0  
**작성 관점:** 수석 소프트웨어 아키텍트  
**대상 솔루션:** Local Meeting AI (가칭)  
**기술 스택:** Python 3.10+

---

## 1. 문서 목적 및 범위

본 기술 정의서는 **외부 네트워크 없이 로컬 GPU**를 활용하는 회의 녹음·전사·화자 분리·요약 데스크톱 애플리케이션의 **아키텍처, 기술 스택, 데이터 파이프라인, 비기능 요구사항**을 정의한다. 개발 착수 전 설계 검토 및 구현 가이드로 활용한다.

---

## 2. 시스템 개요

### 2.1 비즈니스 목표

| 목표 | 설명 |
|------|------|
| **완전 로컬 처리** | 음성·텍스트·요약까지 모든 AI 처리가 사용자 PC에서 수행되며, 데이터가 외부 서버로 전송되지 않음 |
| **비용 제로화** | 클라우드 STT/LLM API 비용 없음 |
| **화자 식별** | 참여자 수·이름 입력을 활용해 "누가 무슨 말을 했는지" 식별 및 매핑 |

### 2.2 제약 조건 (Constraints)

- **플랫폼:** Windows 10/11
- **GPU:** NVIDIA GeForce RTX 4070 Laptop (VRAM 8GB) 전제
- **네트워크:** 오프라인(또는 최소한의 초기 모델 다운로드만 허용)

### 2.3 핵심 아키텍처 원칙

1. **Sequential Pipeline:** STT, Diarization, LLM을 동시에 로드하지 않고, 단계별로 모델 로드 → 처리 → 언로드하여 VRAM 8GB 내에서 동작 보장.
2. **On-Premises First:** 모든 민감 데이터(녹음, 전사, 요약)는 로컬 디스크 및 로컬 DB에만 저장.
3. **Config via Environment:** Hugging Face Token 등 API/인증 정보는 `.env`로 관리하며 코드에 하드코딩하지 않음.

---

## 3. 기술 스택 상세

### 3.1 스택 요약

| 구분 | 기술/라이브러리 | 버전 권장 | 선정 이유 |
|------|-----------------|-----------|-----------|
| **런타임** | Python | 3.10+ | 타입 힌트, 최신 라이브러리 호환 |
| **GUI** | PyQt6 | 6.x | 복잡한 폼(참여자 입력, 화자 매핑), QThread 기반 비동기 처리 |
| **오디오 I/O** | SoundDevice + NumPy | - | 저지연 녹음, numpy 배열로 실시간 파형 처리 |
| **STT** | Faster-Whisper | - | Whisper 대비 4배 속도, small/medium으로 VRAM 절약 |
| **화자 분리** | Pyannote.audio | 3.x | SOTA 오픈소스 Diarization, GPU 지원, `num_speakers` 힌트 |
| **LLM** | Ollama + ollama-python | - | 로컬 추론, 4bit 양자화로 5~6GB VRAM |
| **DB** | SQLite | 3.x | 회의 메타데이터·기록 로컬 저장, 단일 파일 배포 용이 |
| **외부 의존** | FFmpeg | - | Whisper/Pyannote 오디오 디코딩 필수 (Path 등록 필수) |

### 3.2 STT: Faster-Whisper

- **저장소:** [SYSTRAN/faster-whisper](https://github.com/SYSTRAN/faster-whisper)
- **역할:** 오디오 → 텍스트 변환. CTranslate2 기반으로 OpenAI Whisper 대비 고속·저메모리.
- **주요 파라미터:**
  - `model_size`: `small` 또는 `medium` (VRAM 8GB 제약 시 권장)
  - `language="ko"`: 한국어 고정 시 인식률 향상
  - `vad_filter=True`: 무음 구간 필터로 처리량 감소
  - `beam_size`: 품질/속도 트레이드오프 (문서 참고)
- **메모리:** 단계 종료 후 반드시 모델 언로드하여 다음 단계(LLM)에 VRAM 양보.

### 3.3 화자 분리: Pyannote.audio

- **저장소:** [pyannote/pyannote-audio](https://github.com/pyannote/pyannote-audio)
- **모델 카드:** [pyannote/speaker-diarization-3.1](https://huggingface.co/pyannote/speaker-diarization-3.1)
- **사전 준비:** Hugging Face 계정, Access Token 발급, 모델 카드 페이지에서 **라이선스 동의(Accept license)** 필수.
- **인증:** `use_auth_token` 또는 `token`은 `.env`의 `HUGGINGFACE_TOKEN` 등으로 주입.
- **핵심 API:** `min_speakers`, `max_speakers`를 사용자 입력 인원 수로 고정하면 클러스터링 정확도가 크게 향상됨.

```python
# 예시 (토큰은 환경변수에서 로드)
from pyannote.audio import Pipeline
import os
from dotenv import load_dotenv
load_dotenv()

pipeline = Pipeline.from_pretrained(
    "pyannote/speaker-diarization-3.1",
    use_auth_token=os.getenv("HUGGINGFACE_TOKEN")
)
pipeline.to(torch.device("cuda"))
n = 3  # 사용자 입력: 참여자 수
diarization = pipeline("meeting.wav", min_speakers=n, max_speakers=n)
# 처리 후 pipeline / 모델 참조 해제하여 VRAM 반환
```

### 3.4 LLM: Ollama

- **실행 환경:** [Ollama](https://ollama.com) — 로컬에서 모델 실행하는 백엔드(별도 설치).
- **모델 라이브러리:** [Ollama Library](https://ollama.com/library) — llama3, mistral, gemma, EEVE(한국어) 등.
- **Python 연동:** [ollama/ollama-python](https://github.com/ollama/ollama-python) — `ollama.chat()`, `ollama.generate()` 등.
- **권장 모델:** Llama-3-8B-Instruct 또는 EEVE 계열 4bit 양자화로 VRAM 약 5~6GB.
- **역할:** 화자별 스크립트를 입력받아 "논의 안건 / 결정 사항 / Action Items" 등 구조화된 요약 생성.

### 3.5 GUI: PyQt6

- **문서:** [Qt for Python (PyQt6)](https://doc.qt.io/qtforpython-6/)
- **핵심 패턴:** Signals & Slots(이벤트), **QThread**(녹음/STT/Diarization/LLM 작업을 워커 스레드에서 수행해 UI 프리즈 방지).
- **구현 시 유의:** 장시간 작업은 반드시 QThread 또는 ThreadPool에서 실행하고, 결과는 Signal로 메인 스레드에 전달.

### 3.6 오디오: SoundDevice

- **문서:** [python-sounddevice](https://python-sounddevice.readthedocs.io/)
- **참고 예제:** "Recording with Arbitrary Duration" — numpy 배열로 실시간 버퍼 수집, WAV 저장 및 파형 시각화에 활용.

### 3.7 필수 유틸리티: FFmpeg

- **역할:** Faster-Whisper, Pyannote 등이 오디오 파일을 읽을 때 내부 사용. 미설치 시 `FileNotFoundError` 발생.
- **설치:** [FFmpeg Builds (Gyan.dev)](https://www.gyan.dev/ffmpeg/builds/) 등에서 다운로드 후, **bin** 폴더 경로를 Windows **시스템 환경 변수 Path**에 추가.

---

## 4. 데이터 파이프라인 (Sequential Pipeline)

VRAM 8GB 제약 하에 **순서 엄격 준수**.

| 단계 | 작업 | GPU 사용 | 입출력 | 비고 |
|------|------|----------|--------|------|
| **1** | 녹음 | 없음 | 마이크 → `meeting_audio.wav` | CPU/RAM만, SoundDevice |
| **2** | 화자 분리 | Pyannote (~2–3GB) | WAV + `num_speakers` → 세그먼트(화자별 타임스탬프) | 완료 후 **모델 언로드** |
| **3** | STT | Faster-Whisper (~1–2GB) | WAV + 세그먼트 → "화자 ID: 텍스트" 스크립트 | 완료 후 **모델 언로드** |
| **4** | 요약 | Ollama LLM (~5–6GB) | 스크립트 → 구조화 요약문 | 필요 시 유지 또는 언로드 |

- **긴 회의:** 스크립트를 청크 단위로 나누어 요약 후 **Map-Reduce** 방식으로 통합하는 로직이 기술적으로 가장 난이도 높음. (청크별 요약 → 최종 요약 또는 액션 아이템 병합)

---

## 5. 데이터 모델 및 저장

### 5.1 SQLite 스키마 (개념)

- **meetings:** id, title, created_at, audio_path, num_speakers, status …
- **participants:** meeting_id, display_name, speaker_index (매핑 결과)
- **segments:** meeting_id, speaker_index, start_sec, end_sec, text
- **summaries:** meeting_id, summary_type (full/action_items/…), content, updated_at

(실제 테이블명·컬럼은 구현 시 정규화 규칙에 맞게 조정.)

### 5.2 파일 저장

- **녹음:** `data/recordings/` 또는 사용자 지정 경로, WAV.
- **내보내기:** PDF, Markdown, TXT — 요약+스크립트 조합으로 생성.

---

## 6. UI/UX 요구사항 (기능 관점)

| 화면 | 기능 요구사항 |
|------|----------------|
| **대시보드** | 새 회의 만들기, 지난 회의 목록(로컬 DB 기반) |
| **회의 설정** | 회의 제목, 참여자 이름 추가(버튼으로 동적 추가), 인원 수 = 참여자 리스트 길이 |
| **녹음** | 타이머, 실시간 파형, 녹음 종료 버튼 |
| **결과/편집** | 좌: 타임라인별 대화(화자 ID별); 화자 매핑 드롭다운(Speaker 0 → 김철수 등); 우: AI 요약(수정 가능) |
| **내보내기** | PDF, Markdown, TXT 저장 |

---

## 7. 비기능 요구사항

- **보안:** 음성·텍스트·요약이 외부로 전송되지 않음. (.env 등 설정 파일 역시 버전 관리 제외)
- **성능:** UI 스레드와 무거운 작업 분리(QThread), 파이프라인 단계별 메모리 해제로 OOM 방지.
- **안정성:** FFmpeg Path, Hugging Face 토큰/라이선스, CUDA 환경 검증 스크립트 권장.
- **로깅:** 단계별 진행 로그, 오류 시 스택 트레이스 기록해 디버깅 용이하게 구성.

---

## 8. 개발 환경 및 참고 자료

- **CUDA / cuDNN:** NVIDIA 드라이버 및 CUDA 툴킷 설치. (현재 환경: Driver 591.44, CUDA 13.1)
- **가상환경:** `venv` 또는 `conda` 권장, `requirements.txt`로 의존성 고정.
- **참고 링크 정리:**
  - Faster-Whisper: https://github.com/SYSTRAN/faster-whisper
  - Pyannote.audio: https://github.com/pyannote/pyannote-audio
  - Pyannote HF: https://huggingface.co/pyannote/speaker-diarization-3.1
  - Ollama: https://ollama.com
  - ollama-python: https://github.com/ollama/ollama-python
  - Qt for Python: https://doc.qt.io/qtforpython-6/
  - SoundDevice: https://python-sounddevice.readthedocs.io/
  - FFmpeg (Windows): https://www.gyan.dev/ffmpeg/builds/

---

## 9. 리스크 및 완화

| 리스크 | 완화 방안 |
|--------|-----------|
| VRAM OOM | Sequential pipeline + 단계별 언로드; 모델 크기 small/medium, 4bit 양자화 |
| 긴 회의 요약 품질 | Map-Reduce 설계(청크 요약 → 통합), 프롬프트 템플릿 표준화 |
| Pyannote 라이선스/토큰 | 문서화 및 설치 가이드에 HF 계정·동의·.env 설정 명시 |
| FFmpeg 미설치 | 설치 검사 스크립트 또는 실행 시 안내 메시지 |

---

**문서 끝.**  
본 기술 정의서는 프로젝트 범위 및 기술 결정의 기준 문서로 유지하며, 구현 진행에 따라 버전을 갱신한다.
