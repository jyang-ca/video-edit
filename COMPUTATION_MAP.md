# 연산 사용 현황 맵 (Computation Map)

## 현재 구조 분석

```
┌─────────────────────────────────────────────────────────────────┐
│                    Video Edit Pipeline                           │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
        ┌─────────────────────────────────────┐
        │   Phase 1: Ingestion                │
        └─────────────────────────────────────┘
                      │
        ┌─────────────┼─────────────┐
        │             │             │
        ▼             ▼             ▼
    [Downloader]  [Transcriber]  [Downloader]
        │             │             │
        │             │             │
    yt-dlp      🔴 로컬 Whisper    yt-dlp
    (다운로드)   (전사 처리)      (다운로드)
        │             │             │
        │             │             │
        └─────────────┴─────────────┘
                      │
                      ▼
        ┌─────────────────────────────────────┐
        │   Phase 2: Analysis                 │
        └─────────────────────────────────────┘
                      │
        ┌─────────────┼─────────────┐
        │             │             │
        ▼             ▼             ▼
    [Aligner]    [StyleAnalyzer]  [Aligner]
        │             │             │
        │             │             │
    🔴 로컬 처리   ✅ OpenAI API   🔴 로컬 처리
    (librosa)    (GPT-4o)        (librosa)
    (numpy)                      (numpy)
    (scipy)                      (scipy)
        │             │             │
        │             │             │
        └─────────────┴─────────────┘
                      │
                      ▼
        ┌─────────────────────────────────────┐
        │   Phase 3: Selection                │
        └─────────────────────────────────────┘
                      │
                      ▼
                [StyleAnalyzer]
                      │
                      │
                ✅ OpenAI API
                (GPT-4o)
                      │
                      ▼
        ┌─────────────────────────────────────┐
        │   Phase 4: Production               │
        └─────────────────────────────────────┘
                      │
                      ▼
                 [VideoEditor]
                      │
                      │
                 🔴 로컬 처리
                 (MoviePy)
                 (ffmpeg)
```

## 상세 연산 분류

### 🔴 로컬 연산 (Local Computation)

#### 1. **Transcriber (src/transcriber.py)**
- **기술**: `openai-whisper` (로컬 모델)
- **모델**: Whisper Large
- **처리**: CPU/GPU에서 음성 전사
- **변경 가능**: ✅ OpenAI Whisper API로 변경 가능

#### 2. **AudioAligner (src/aligner.py)**
- **기술**: 
  - `librosa` - 오디오 특징 추출 (MFCC, Chroma)
  - `numpy` - 수치 연산
  - `scipy` - DTW (Dynamic Time Warping) 정렬
- **처리**: 오디오 정렬 및 매칭
- **변경 가능**: ⚠️ 부분적 변경 가능 (전사 기반 정렬은 이미 사용 중)

#### 3. **VideoEditor (src/editor.py)**
- **기술**: 
  - `MoviePy` - 비디오 편집
  - `ffmpeg` - 비디오 렌더링
- **처리**: 비디오 클립 추출 및 병합
- **변경 가능**: ❌ 클라우드 서비스 필요 (AWS MediaConvert, etc.)

### ✅ OpenAI API 사용 중

#### 1. **StyleAnalyzer (src/analyzer.py)**
- **기술**: `langchain-openai` + `ChatOpenAI`
- **모델**: GPT-4o (현재 gpt-5로 설정되어 있으나 실제로는 gpt-4o 사용)
- **처리**: 
  - 편집 스타일 추출
  - 구간 선택
- **상태**: ✅ 이미 API 사용 중

### 📥 다운로드 (Network I/O)

#### 1. **VideoDownloader (src/downloader.py)**
- **기술**: `yt-dlp`
- **처리**: YouTube 비디오/오디오 다운로드
- **변경 불가**: ❌ 필수 (로컬 파일 필요)

## OpenAI API로 변경 가능한 부분

### ✅ 1. Whisper 전사 → OpenAI Whisper API

**현재:**
```python
# src/transcriber.py
self.model = whisper.load_model("large")  # 로컬 모델
result = self.model.transcribe(audio_path)
```

**변경 후:**
```python
# OpenAI Whisper API 사용
from openai import OpenAI
client = OpenAI(api_key=api_key)
with open(audio_path, "rb") as audio_file:
    transcript = client.audio.transcriptions.create(
        model="whisper-1",
        file=audio_file,
        language="ko"
    )
```

**장점:**
- 빠른 처리 속도 (GPU 서버 사용)
- 로컬 리소스 사용 안 함
- 모델 로딩 시간 없음

**단점:**
- API 비용 발생
- 파일 크기 제한 (25MB)

### ⚠️ 2. 오디오 정렬 → 전사 기반 정렬 (이미 구현됨)

**현재:**
- 오디오 특징 기반 정렬 (librosa) - 복잡하고 느림
- 전사 기반 정렬 - 이미 구현되어 있고 더 정확함

**권장:**
- 전사 기반 정렬만 사용 (이미 `align_by_transcript` 메서드 존재)
- 오디오 특징 기반 정렬은 fallback으로만 사용

### ❌ 3. 비디오 편집 → 클라우드 서비스

**현재:**
- MoviePy로 로컬 렌더링

**대안:**
- AWS MediaConvert
- Google Cloud Video Intelligence
- Azure Media Services

**권장:**
- 현재 구조 유지 (로컬 렌더링이 더 실용적)

## 변경 우선순위

1. **높음**: Whisper → OpenAI Whisper API
2. **중간**: 오디오 정렬 최적화 (전사 기반만 사용)
3. **낮음**: 비디오 편집 (현재 구조 유지 권장)

## 예상 비용 (OpenAI API)

### Whisper API
- $0.006 / 분 (오디오 길이 기준)
- 예: 10분 영상 3개 = 30분 = $0.18

### GPT-4o
- 입력: $2.50 / 1M tokens
- 출력: $10.00 / 1M tokens
- 예상: 영상당 $0.10-0.50 (대본 길이에 따라)

## 구현 계획

1. `Transcriber` 클래스를 OpenAI Whisper API로 변경
2. `AudioAligner`에서 전사 기반 정렬만 사용하도록 수정
3. 설정 옵션 추가 (로컬/API 선택 가능)



