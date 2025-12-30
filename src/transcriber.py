"""
Audio transcription using OpenAI Whisper API
"""
import os
import time
from typing import List, Dict, Optional
import json
from pathlib import Path
from tqdm import tqdm
from openai import OpenAI
from dotenv import load_dotenv
from concurrent.futures import ThreadPoolExecutor, as_completed

load_dotenv()


class Transcriber:
    def __init__(self, use_api: bool = True, model_size: str = "large", transcripts_dir: str = "downloads/transcripts"):
        """
        Initialize Transcriber
        
        Args:
            use_api: If True, use OpenAI Whisper API. If False, use local Whisper model
            model_size: Only used if use_api=False (tiny, base, small, medium, large)
            transcripts_dir: Directory to save/load transcripts
        """
        self.use_api = use_api
        self.transcripts_dir = Path(transcripts_dir)
        self.transcripts_dir.mkdir(parents=True, exist_ok=True)
        
        if use_api:
            api_key = os.getenv("OPENAI_API_KEY")
            if not api_key:
                raise ValueError("OPENAI_API_KEY not found in environment variables")
            self.client = OpenAI(api_key=api_key)
            print("Using OpenAI Whisper API for transcription")
        else:
            import whisper
            print(f"Loading local Whisper model: {model_size}...")
            self.model = whisper.load_model(model_size)
            print("Local Whisper model loaded successfully!")
    
    def _split_audio_into_chunks(self, audio_path: str, chunk_duration_minutes: int = 20) -> List[tuple]:
        """
        Split audio file into chunks that fit within API size limit
        Returns list of (chunk_path, start_time, end_time) tuples
        
        Note: 20 minutes of audio at reasonable quality should be under 25MB
        """
        try:
            from pydub import AudioSegment
            
            print(f"  Splitting audio into chunks (no quality loss)...")
            audio = AudioSegment.from_file(audio_path)
            
            duration_ms = len(audio)
            duration_seconds = duration_ms / 1000.0
            chunk_duration_ms = chunk_duration_minutes * 60 * 1000
            
            chunks = []
            chunk_index = 0
            
            for start_ms in range(0, duration_ms, chunk_duration_ms):
                end_ms = min(start_ms + chunk_duration_ms, duration_ms)
                chunk = audio[start_ms:end_ms]
                
                # Create chunk file
                chunk_path = str(Path(audio_path).parent / f"{Path(audio_path).stem}_chunk_{chunk_index}.wav")
                chunk.export(chunk_path, format="wav")
                
                chunk_size_mb = os.path.getsize(chunk_path) / (1024 * 1024)
                
                # If chunk is still too large, reduce chunk duration
                if chunk_size_mb > 25.0:
                    print(f"  ⚠ Chunk {chunk_index} still too large ({chunk_size_mb:.2f} MB)")
                    print(f"  Reducing chunk duration...")
                    # Try smaller chunks
                    return self._split_audio_into_chunks(audio_path, chunk_duration_minutes // 2)
                
                start_time = start_ms / 1000.0
                end_time = end_ms / 1000.0
                chunks.append((chunk_path, start_time, end_time))
                chunk_index += 1
            
            print(f"  ✓ Split into {len(chunks)} chunks")
            return chunks
            
        except Exception as e:
            print(f"  ⚠ Audio splitting failed: {e}")
            return []
    
    def _transcribe_chunk(self, chunk_path: str, chunk_start_time: float, word_timestamps: bool) -> Dict:
        """Transcribe a single audio chunk using API"""
        with open(chunk_path, "rb") as audio_file:
            transcript = self.client.audio.transcriptions.create(
                model="whisper-1",
                file=audio_file,
                language="ko",
                response_format="verbose_json",
                timestamp_granularities=["segment", "word"] if word_timestamps else ["segment"]
            )
        
        # Adjust timestamps to account for chunk offset
        result = {
            'text': transcript.text,
            'segments': []
        }
        
        # OpenAI API returns objects, not dicts - use attribute access
        if hasattr(transcript, 'segments') and transcript.segments:
            for seg in transcript.segments:
                # Handle both object and dict formats
                start = getattr(seg, 'start', None) or (seg.get('start', 0) if isinstance(seg, dict) else 0)
                end = getattr(seg, 'end', None) or (seg.get('end', 0) if isinstance(seg, dict) else 0)
                text = getattr(seg, 'text', None) or (seg.get('text', '') if isinstance(seg, dict) else '')
                
                result['segments'].append({
                    'start': start + chunk_start_time,
                    'end': end + chunk_start_time,
                    'text': text
                })
        
        if word_timestamps and hasattr(transcript, 'words') and transcript.words:
            words = []
            for word in transcript.words:
                # Handle both object and dict formats
                start = getattr(word, 'start', None) or (word.get('start', 0) if isinstance(word, dict) else 0)
                end = getattr(word, 'end', None) or (word.get('end', 0) if isinstance(word, dict) else 0)
                word_text = getattr(word, 'word', None) or (word.get('word', '') if isinstance(word, dict) else '')
                
                words.append({
                    'start': start + chunk_start_time,
                    'end': end + chunk_start_time,
                    'word': word_text
                })
            result['words'] = words
        
        return result
    
    def _transcribe_local(self, audio_path: str, word_timestamps: bool, start_time: float) -> Dict:
        """Fallback to local Whisper model"""
        print(f"  Using local Whisper model (this may take several minutes on CPU)...")
        print(f"  Processing... Please wait (this is normal, the model is working)")
        
        result = self.model.transcribe(
            audio_path,
            word_timestamps=word_timestamps,
            language="ko",
            verbose=False
        )
        
        elapsed_time = time.time() - start_time
        print(f"  ✓ Transcription completed in {elapsed_time:.1f} seconds (Local)")
        
        return {
            'text': result['text'],
            'segments': result.get('segments', []),
            'words': result.get('segments', [])
        }
    
    def transcribe(self, audio_path: str, word_timestamps: bool = True, video_id: str = None) -> Dict:
        """
        Transcribe audio file and return transcript with timestamps
        
        Args:
            audio_path: Path to audio file
            word_timestamps: Whether to include word-level timestamps
            video_id: Video ID for caching (if None, derived from audio_path)
        
        Returns:
            {
                'text': full transcript text,
                'segments': list of segments with start, end, text,
                'words': list of words with start, end, word (if word_timestamps=True)
            }
        """
        import os
        import tempfile
        
        # Generate video_id from audio_path if not provided
        if video_id is None:
            video_id = Path(audio_path).stem
        
        # Check if transcript already exists
        transcript_path = self.transcripts_dir / f"{video_id}.json"
        if transcript_path.exists():
            print(f"  ✓ Transcript already exists: {transcript_path}")
            return self.load_transcript(str(transcript_path))
        
        print(f"Transcribing: {audio_path}")
        
        file_size_mb = os.path.getsize(audio_path) / (1024 * 1024)
        print(f"  Audio file size: {file_size_mb:.2f} MB")
        
        start_time = time.time()
        
        if self.use_api:
            # OpenAI Whisper API (25MB file size limit)
            print(f"  Using OpenAI Whisper API...")
            
            if file_size_mb > 25:
                print(f"  ⚠ File size ({file_size_mb:.2f} MB) exceeds 25MB API limit")
                print(f"  Splitting into chunks (no quality loss)...")
                
                # Split audio into chunks
                chunks = self._split_audio_into_chunks(audio_path, chunk_duration_minutes=20)
                
                if not chunks:
                    print(f"  ⚠ Failed to split audio, falling back to local Whisper model...")
                    return self._transcribe_local(audio_path, word_timestamps, start_time)
                
                # Transcribe each chunk in parallel
                all_segments = []
                all_words = []
                full_text_parts = []
                temp_files = []
                
                try:
                    print(f"  Transcribing {len(chunks)} chunks in parallel...")
                    
                    # Use ThreadPoolExecutor for parallel API calls
                    with ThreadPoolExecutor(max_workers=5) as executor:
                        # Submit all chunk transcription tasks
                        future_to_chunk = {
                            executor.submit(
                                self._transcribe_chunk,
                                chunk_path,
                                chunk_start,
                                word_timestamps
                            ): (chunk_idx, chunk_path, chunk_start)
                            for chunk_idx, (chunk_path, chunk_start, chunk_end) in enumerate(chunks)
                        }
                        
                        temp_files = [chunk_path for _, (chunk_path, _, _) in enumerate(chunks)]
                        
                        # Process completed tasks with progress bar
                        with tqdm(total=len(chunks), desc="Transcribing chunks", unit="chunk") as pbar:
                            for future in as_completed(future_to_chunk):
                                chunk_idx, chunk_path, chunk_start = future_to_chunk[future]
                                
                                try:
                                    chunk_result = future.result()
                                    
                                    all_segments.extend(chunk_result.get('segments', []))
                                    if word_timestamps:
                                        all_words.extend(chunk_result.get('words', []))
                                    full_text_parts.append(chunk_result.get('text', ''))
                                    
                                except Exception as e:
                                    print(f"  ⚠ Error transcribing chunk {chunk_idx + 1}: {e}")
                                    # Continue with other chunks
                                
                                pbar.update(1)
                    
                    # Merge results
                    result = {
                        'text': ' '.join(full_text_parts),
                        'segments': sorted(all_segments, key=lambda x: x.get('start', 0)),
                        'words': sorted(all_words, key=lambda x: x.get('start', 0)) if word_timestamps else []
                    }
                    
                    elapsed_time = time.time() - start_time
                    print(f"  ✓ Transcription completed in {elapsed_time:.1f} seconds (API, {len(chunks)} chunks, parallel)")
                
                finally:
                    # Clean up temporary chunk files
                    for temp_file in temp_files:
                        try:
                            if os.path.exists(temp_file):
                                os.remove(temp_file)
                        except:
                            pass
                
                # Save transcript for caching
                self.save_transcript(result, str(transcript_path))
                
                return result
            
            else:
                # File is small enough, transcribe directly
                try:
                    with open(audio_path, "rb") as audio_file:
                        with tqdm(desc="Transcribing with API", leave=False):
                            transcript = self.client.audio.transcriptions.create(
                                model="whisper-1",
                                file=audio_file,
                                language="ko",
                                response_format="verbose_json",
                                timestamp_granularities=["segment", "word"] if word_timestamps else ["segment"]
                            )
                except Exception as e:
                    # If API call fails, fallback to local
                    print(f"  ⚠ API call failed: {e}")
                    print(f"  Falling back to local Whisper model...")
                    return self._transcribe_local(audio_path, word_timestamps, start_time)
            
            # Convert OpenAI API response to our format
            result = {
                'text': transcript.text,
                'segments': []
            }
            
            # Process segments - OpenAI API returns objects, not dicts
            if hasattr(transcript, 'segments') and transcript.segments:
                for seg in transcript.segments:
                    # Handle both object and dict formats
                    start = getattr(seg, 'start', None) or (seg.get('start', 0) if isinstance(seg, dict) else 0)
                    end = getattr(seg, 'end', None) or (seg.get('end', 0) if isinstance(seg, dict) else 0)
                    text = getattr(seg, 'text', None) or (seg.get('text', '') if isinstance(seg, dict) else '')
                    
                    result['segments'].append({
                        'start': start,
                        'end': end,
                        'text': text
                    })
            
            # Process words if available
            if word_timestamps and hasattr(transcript, 'words') and transcript.words:
                words = []
                for word in transcript.words:
                    # Handle both object and dict formats
                    start = getattr(word, 'start', None) or (word.get('start', 0) if isinstance(word, dict) else 0)
                    end = getattr(word, 'end', None) or (word.get('end', 0) if isinstance(word, dict) else 0)
                    word_text = getattr(word, 'word', None) or (word.get('word', '') if isinstance(word, dict) else '')
                    
                    words.append({
                        'start': start,
                        'end': end,
                        'word': word_text
                    })
                result['words'] = words
            
            elapsed_time = time.time() - start_time
            print(f"  ✓ Transcription completed in {elapsed_time:.1f} seconds (API)")
            
            # Save transcript for caching
            self.save_transcript(result, str(transcript_path))
            
        else:
            # Local Whisper model
            print(f"  Using local Whisper model (this may take several minutes on CPU)...")
            print(f"  Processing... Please wait (this is normal, the model is working)")
            
            result = self.model.transcribe(
                audio_path,
                word_timestamps=word_timestamps,
                language="ko",
                verbose=False
            )
            
            elapsed_time = time.time() - start_time
            print(f"  ✓ Transcription completed in {elapsed_time:.1f} seconds (Local)")
            
            result = {
                'text': result['text'],
                'segments': result.get('segments', []),
                'words': result.get('segments', [])
            }
            
            # Save transcript for caching
            self.save_transcript(result, str(transcript_path))
        
        return result
    
    def save_transcript(self, transcript: Dict, output_path: str):
        """Save transcript to JSON file"""
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(transcript, f, ensure_ascii=False, indent=2)
    
    def load_transcript(self, transcript_path: str) -> Dict:
        """Load transcript from JSON file"""
        with open(transcript_path, 'r', encoding='utf-8') as f:
            return json.load(f)

