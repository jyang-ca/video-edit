"""
LLM-based style extraction and content analysis
"""
import os
from typing import List, Dict
from langchain_openai import ChatOpenAI
from dotenv import load_dotenv
from tqdm import tqdm

# Import HumanMessage - compatible with different LangChain versions
try:
    from langchain_core.messages import HumanMessage
except ImportError:
    try:
        from langchain.schema.messages import HumanMessage
    except ImportError:
        try:
            from langchain.schema import HumanMessage
        except ImportError:
            # Create a simple wrapper if HumanMessage is not available
            class HumanMessage:
                def __init__(self, content):
                    self.content = content

load_dotenv()


class StyleAnalyzer:
    def __init__(self):
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise ValueError("OPENAI_API_KEY not found in environment variables")
        
        self.llm = ChatOpenAI(
            model="gpt-5",
            temperature=0.3,
            api_key=api_key
        )
    
    def extract_style(self, transcript_segments: List[Dict], keep_ranges: List[tuple]) -> Dict:
        """
        Analyze selected segments to extract editing style and patterns
        
        Args:
            transcript_segments: List of transcript segments with text and timestamps
            keep_ranges: List of (start, end) tuples for kept segments
        
        Returns:
            Dictionary with style analysis including:
            - topics: main topics covered
            - tone: overall tone (funny, serious, etc.)
            - highlights: what makes segments interesting
            - music_points: where music should be inserted
        """
        # Extract text from kept segments
        kept_texts = []
        for start, end in keep_ranges:
            segment_texts = [
                seg.get('text', '') for seg in transcript_segments
                if start <= seg.get('start', 0) <= end or start <= seg.get('end', 0) <= end
            ]
            kept_texts.extend(segment_texts)
        
        combined_text = " ".join(kept_texts)
        
        prompt = f"""다음은 편집된 영상에서 선택된 구간들의 대본입니다:

{combined_text}

이 구간들이 선택된 이유와 편집 스타일을 분석해주세요. 다음 항목을 포함해서 JSON 형식으로 답변해주세요:

1. topics: 주요 주제들 (리스트)

2. tone: 전체적인 톤을 구체적으로 분석해주세요. 화자들의 관계, 대화 스타일, 사용하는 언어(전문 용어 vs 일상 언어), 분위기 등을 종합적으로 고려하여 상세히 설명해주세요.
   예시: "최신 AI 기술에 대해 깊이 있는 지식을 가진 전문가들이 친구처럼 편안하게 수다를 떠는 '테크 덕후' 감성. 전문 용어와 인터넷 은어가 자연스럽게 섞여 있으며, 새로운 기술에 대해 감탄하고 분석하며 호기심을 불태우는 열정적이고 유쾌한 탐구 분위기."

3. editing_pattern: 편집 패턴을 구체적으로 분석해주세요. 영상 형식(팟캐스트, 다큐멘터리, 튜토리얼 등), 화면 구성(스크린 쉐어, 리액션, 오버레이 등), 편집 리듬(빠른 전환, 긴 대화 유지 등), 시각 자료 활용 방식 등을 상세히 설명해주세요.
   예시: "2인 대화형 팟캐스트 형식을 취하되, 화자들이 현재 보고 있는 화면(웹사이트, 기술 논문, 게임 데모 영상 등)을 메인으로 보여주는 '스크린 쉐어' 및 '리액션' 스타일의 편집. 대화의 호흡이 빠르고 정보량이 많으므로, 언급되는 특정 기술 데모가 나올 때마다 해당 자료 화면으로 즉각적인 전환이 필요함. 긴 대화의 흐름을 유지하되, 지루하지 않게 관련 시각 자료를 지속적으로 오버레이하는 다큐멘터리식 해설 편집 패턴."

4. highlights: 왜 이 구간들이 선택되었는지 분석해주세요. 다음 기준을 종합적으로 고려해주세요:
   - editing_pattern과의 일치성: 편집 패턴에 부합하는 구간인가? (예: 스크린 쉐어가 필요한 기술 데모 언급, 리액션이 필요한 감탄 구간 등)
   - 청자 이해도 향상: 청자가 내용을 이해하는 데 도움이 되는 구간인가? (핵심 개념 설명, 구체적 사례, 시각 자료와 연계되는 설명 등)
   - 정보 밀도: 중요한 정보가 집약된 구간인가?
   - 감정적 임팩트: 화자의 열정, 감탄, 호기심 등이 드러나는 구간인가?
   - 흐름 유지: 대화의 자연스러운 흐름을 유지하는 구간인가?
   각 highlight는 구체적인 이유와 함께 설명해주세요.

5. music_points: 음악이 삽입되어야 할 구간의 특징 (예: 감정 고조, 분위기 전환, 액션 장면, 긴 설명 구간 등)

JSON 형식으로만 답변해주세요. tone과 editing_pattern은 상세한 설명 문자열로, highlights는 각각의 구체적인 선택 이유를 포함한 리스트로 작성해주세요."""

        with tqdm(desc="Analyzing style with LLM", leave=False):
            try:
                response = self.llm.invoke([HumanMessage(content=prompt)])
            except:
                # Fallback: use string directly
                response = self.llm.invoke(prompt)
        
        # Parse response (simple extraction, can be improved)
        analysis_text = response.content
        
        # Try to extract JSON from response
        import json
        import re
        
        # Find JSON in response
        json_match = re.search(r'\{.*\}', analysis_text, re.DOTALL)
        if json_match:
            try:
                analysis = json.loads(json_match.group())
            except:
                analysis = self._parse_analysis_text(analysis_text)
        else:
            analysis = self._parse_analysis_text(analysis_text)
        
        return analysis
    
    def _parse_analysis_text(self, text: str) -> Dict:
        """Fallback parser if JSON extraction fails"""
        return {
            "topics": [],
            "tone": "unknown",
            "highlights": [],
            "music_points": [],
            "editing_pattern": "unknown"
        }
    
    def select_segments(self, transcript: Dict, style_criteria: Dict) -> List[Dict]:
        """
        Select segments from transcript based on style criteria
        
        Args:
            transcript: Full transcript with segments
            style_criteria: Style analysis from extract_style
        
        Returns:
            List of selected segments with metadata
        """
        segments = transcript.get('segments', [])
        
        # Build prompt for LLM to select segments
        transcript_text = "\n".join([
            f"[{seg.get('start', 0):.1f}s - {seg.get('end', 0):.1f}s] {seg.get('text', '')}"
            for seg in segments
        ])
        
        topics = ', '.join(style_criteria.get('topics', []))
        tone = style_criteria.get('tone', '')
        editing_pattern = style_criteria.get('editing_pattern', '')
        highlights = style_criteria.get('highlights', [])
        
        highlights_text = "\n".join([f"  - {h}" for h in highlights]) if highlights else "  (없음)"
        
        criteria_text = f"""
주제: {topics}

톤: {tone}

편집 패턴: {editing_pattern}

하이라이트 선정 기준:
{highlights_text}
"""
        
        prompt = f"""다음은 원본 영상의 전체 대본입니다:

{transcript_text}

다음 기준에 따라 선택해야 할 구간들을 선정해주세요:

{criteria_text}

선정 시 다음을 반드시 고려해주세요:

1. 편집 패턴 일치성:
   - 편집 패턴에 부합하는 구간을 우선 선택하세요
   - 스크린 쉐어가 필요한 기술 데모, 웹사이트, 논문 언급 구간
   - 리액션이 필요한 감탄, 호기심 표현 구간
   - 시각 자료와 연계되는 설명 구간

2. 청자 이해도 향상:
   - 핵심 개념을 명확히 설명하는 구간
   - 구체적인 사례나 예시를 제시하는 구간
   - 시각 자료와 함께 이해하기 쉬운 구간
   - 전문 용어를 쉽게 풀어 설명하는 구간

3. 정보 밀도와 흐름:
   - 중요한 정보가 집약된 구간
   - 대화의 자연스러운 흐름을 유지하는 구간
   - 지루하지 않게 다양한 주제가 다뤄지는 구간

4. 감정적 임팩트:
   - 화자의 열정, 감탄, 호기심이 드러나는 구간
   - 유머나 재미있는 표현이 있는 구간
   - 감동적이거나 인상적인 구간

각 구간의 시작 시간과 끝 시간을 JSON 배열 형식으로 반환해주세요:
[
  {{"start": 10.5, "end": 45.2, "reason": "선택 이유 (편집 패턴, 청자 이해, 정보 밀도 등을 구체적으로 설명)"}},
  ...
]

JSON 배열만 반환해주세요."""

        with tqdm(desc="Selecting segments with LLM", leave=False):
            try:
                response = self.llm.invoke([HumanMessage(content=prompt)])
            except:
                # Fallback: use string directly
                response = self.llm.invoke(prompt)
        
        # Parse response
        import json
        import re
        
        json_match = re.search(r'\[.*\]', response.content, re.DOTALL)
        if json_match:
            try:
                selected = json.loads(json_match.group())
                return selected
            except:
                pass
        
        # Fallback: return empty list
        return []
    
    def identify_music_points(self, selected_segments: List[Dict], transcript: Dict) -> List[Dict]:
        """
        Identify where music should be inserted based on audio analysis and content
        """
        music_points = []
        
        for seg in selected_segments:
            start = seg.get('start', 0)
            end = seg.get('end', 0)
            
            # Find corresponding transcript segment
            transcript_seg = next(
                (s for s in transcript.get('segments', [])
                 if abs(s.get('start', 0) - start) < 1.0),
                None
            )
            
            if transcript_seg:
                text = transcript_seg.get('text', '')
                
                # Simple heuristics for music insertion
                # Can be improved with more sophisticated analysis
                music_needed = False
                reason = ""
                
                # Check for emotional keywords or action indicators
                emotional_keywords = ['감동', '웃음', '박수', '축하', '액션', '하이라이트']
                if any(keyword in text for keyword in emotional_keywords):
                    music_needed = True
                    reason = "감정 고조 구간"
                
                # Check segment length (longer segments might need music)
                if (end - start) > 30:
                    music_needed = True
                    reason = "긴 구간 - 배경음악 필요"
                
                if music_needed:
                    music_points.append({
                        "start": start,
                        "end": end,
                        "reason": reason
                    })
        
        return music_points

