# Project Context & Goal

이 프로젝트는 "Reference-Based Auto Video Editor"를 구축하는 것입니다.
사용자는 세 가지 입력을 제공합니다:

1. `Source Video A` (Target Live Video)
2. `Reference Video B` (Example Live Video)
3. `Reference Video B_1` (Example Edited Video from B)

**핵심 목표:**
B와 B_1의 관계(어떤 구간이 선택되었는지, 편집 스타일, 길이 등)를 분석하여 로직을 도출하고, 이를 `Source Video A`에 적용하여 편집본 `Output Video A_1`을 생성합니다.

**편집의 정의:**

- **Crop (Cut):** 불필요한 구간 제거 및 하이라이트 구간 추출.
- **Merge:** 추출된 클립들을 하나의 영상으로 병합.
- **Music Flag:** 배경음악(BGM)이나 효과음이 필요한 구간에 메타데이터(타임스탬프) 표시.

---

# Tech Stack & Libraries

- **Language:** Python 3.10+
- **Video/Audio Download:** `yt-dlp` (필수)
- **Audio Processing:** `pydub`, `librosa` (음성 활동 감지 및 오디오 분석)
- **Video Editing:** `MoviePy` or `ffmpeg-python` (실제 렌더링 및 컷 편집)
- **Transcription (STT):** `openai-whisper` (로컬) 또는 OpenAI API `whisper-1`
- **LLM Integration:** `LangChain` + `OpenAI GPT-4o` (편집 판단 및 대본 분석용)
- **Data Handling:** `pandas` (타임스탬프 및 스크립트 데이터 관리)
- **Environment:** `.env` file for API Keys management.

---

# Architectural Pipeline

### Phase 1: Ingestion (Data Extraction)

1. **Downloader:** `yt-dlp`를 사용하여 A, B, B_1의 오디오(.mp3/.wav)와 비디오 메타데이터를 다운로드. (영상은 필요 시 다운로드 혹은 스트리밍 URL 사용)
2. **Transcriber:** `Whisper`를 사용하여 A, B, B_1의 전체 대본(Transcript)과 단어 레벨의 타임스탬프를 추출.

### Phase 2: Analysis (The "Learning" Phase)

1. **Alignment (B vs B_1):**
   - 원본 B와 편집본 B_1의 오디오/스크립트를 대조(Alignment)하여 B_1에 포함된 구간이 B의 어느 타임스탬프에 해당하는지 매핑.
   - **Output:** B_1의 `Keep Ranges` (예: 00:10~00:50, 05:20~06:00).
2. **Style Extraction (LLM Analysis):**
   - 선택된 구간의 대본 내용을 LLM에 주입하여 "어떤 주제/톤/재미 요소"가 선택되었는지 분석.
   - 음악 삽입 포인트(감정 고조, 분위기 전환 등) 패턴 파악.

### Phase 3: Selection (Applying to A)

1. **Content Filtering:**
   - A의 대본을 Phase 2에서 도출된 기준(프롬프트)에 따라 분석.
   - 살려야 할 구간(Highlights) 선정.
2. **Music/Effect Logic:**
   - 오디오 파형 분석(Silence detection) 또는 대본의 감정 분석을 통해 음악 삽입 구간 플래그(`MUSIC_INSERT_NEEDED`) 생성.

### Phase 4: Production (Rendering)

1. **Edit Decision List (EDL) Generation:** JSON 형태로 편집 리스트 생성.
   ```json
   [
     {"start": 120.5, "end": 180.0, "action": "keep", "music": false},
     {"start": 450.0, "end": 510.5, "action": "keep", "music": true}
   ]
   ```
