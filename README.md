# Reference-Based Auto Video Editor

이 프로젝트는 참조 영상을 기반으로 자동으로 비디오를 편집하는 시스템입니다.

## 개요

세 가지 입력을 받아서:
1. **Source Video A** (편집 대상 라이브 영상)
2. **Reference Video B** (참조 원본 라이브 영상)
3. **Reference Video B_1** (B에서 편집된 예시 영상)

B와 B_1의 편집 패턴을 분석하여 A에 동일한 스타일을 적용한 **Output Video A_1**을 생성합니다.

## 설치

### 1. Python 환경 설정

```bash
python3.10+ -m venv venv
source venv/bin/activate  # Windows: venv\\Scripts\\activate
```

### 2. 의존성 설치

```bash
pip install -r requirements.txt
```

### 3. FFmpeg 설치

FFmpeg가 시스템에 설치되어 있어야 합니다:

- **macOS**: `brew install ffmpeg`
- **Linux**: `sudo apt-get install ffmpeg`
- **Windows**: [FFmpeg 다운로드](https://ffmpeg.org/download.html)

### 4. 환경 변수 설정

`.env` 파일을 생성하고 OpenAI API 키를 설정하세요:

```
OPENAI_API_KEY=your_api_key_here
```

## 사용법

```bash
python main.py
```

또는 코드에서 직접:

```python
from src.pipeline import VideoEditPipeline

pipeline = VideoEditPipeline()
results = pipeline.run(
    video_a_url="https://youtube.com/...",
    video_b_url="https://youtube.com/...",
    video_b1_url="https://youtube.com/..."
)
```

## 프로젝트 구조

```
video-edit/
├── src/
│   ├── __init__.py
│   ├── downloader.py      # Phase 1: 비디오/오디오 다운로드
│   ├── transcriber.py     # Phase 1: 음성 전사
│   ├── aligner.py         # Phase 2: 오디오/대본 정렬
│   ├── analyzer.py        # Phase 2, 3: LLM 기반 스타일 분석
│   ├── editor.py          # Phase 4: 비디오 편집 및 렌더링
│   └── pipeline.py        # 전체 파이프라인 오케스트레이션
├── main.py                # 메인 실행 스크립트
├── requirements.txt        # Python 의존성
├── .env                   # 환경 변수 (API 키)
└── README.md
```

## 파이프라인 단계

### Phase 1: Ingestion (데이터 추출)
- `yt-dlp`로 비디오/오디오 다운로드
- `Whisper`로 전사 및 타임스탬프 추출

### Phase 2: Analysis (학습 및 분석)
- B와 B_1의 정렬 데이터를 활용한 Few-shot 패턴 학습
- A, B, B_1을 단일 컨텍스트에 포함하여 LLM 기반 스타일 추출 및 적용 전략 수립

### Phase 3: Selection (적용 단계)
- A의 대본을 분석하여 하이라이트 구간 선정 (B/B_1 패턴 반영)

### Phase 4: Production (렌더링)
- EDL (Edit Decision List) 생성
- 최종 편집 영상 렌더링

## 출력 파일

- `downloads/`: 다운로드된 비디오/오디오 및 전사 파일
- `outputs/edit_decision_list.json`: 편집 결정 리스트
- `outputs/output_A_1.mp4`: 최종 편집된 영상

## 주의사항

- YouTube 라이브 스트림의 경우 다운로드가 제한될 수 있습니다
- Whisper 모델은 처음 실행 시 자동으로 다운로드됩니다
- 비디오 렌더링은 시간이 오래 걸릴 수 있습니다
- OpenAI API 사용량에 주의하세요

## 라이선스

MIT License

