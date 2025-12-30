"""
Main pipeline orchestrating all phases
"""
import os
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, List
from dotenv import load_dotenv
from tqdm import tqdm

from .downloader import VideoDownloader
from .transcriber import Transcriber
from .aligner import AudioAligner
from .analyzer import StyleAnalyzer
from .editor import VideoEditor

load_dotenv()


class VideoEditPipeline:
    def __init__(self, downloads_dir: str = "downloads", outputs_dir: str = "outputs", use_api_transcription: bool = True):
        self.downloader = VideoDownloader(downloads_dir)
        self.transcriber = Transcriber(
            use_api=use_api_transcription,
            model_size="large",
            transcripts_dir=str(Path(downloads_dir) / "transcripts")
        )
        self.aligner = AudioAligner()
        self.analyzer = StyleAnalyzer()
        self.downloads_dir = Path(downloads_dir)
        
        # Create timestamped subdirectory in outputs_dir
        timestamp = datetime.now().strftime("%Y-%m-%d-%H%M%S")
        self.outputs_base_dir = Path(outputs_dir)
        self.outputs_dir = self.outputs_base_dir / timestamp
        
        self.editor = VideoEditor(str(self.outputs_dir))
        
        self.downloads_dir.mkdir(exist_ok=True)
        self.outputs_base_dir.mkdir(exist_ok=True)
        self.outputs_dir.mkdir(exist_ok=True)
    
    def run(self, video_a_url: str, video_b_url: str, video_b1_url: str):
        """
        Run the complete pipeline
        
        Args:
            video_a_url: Source video URL (to be edited)
            video_b_url: Reference original video URL
            video_b1_url: Reference edited video URL
        """
        print("=" * 60)
        print("Reference-Based Auto Video Editor")
        print("=" * 60)
        
        phases = [
            ("Phase 1: Ingestion", self._phase1_ingestion, (video_a_url, video_b_url, video_b1_url)),
            ("Phase 2: Analysis", self._phase2_analysis, None),
            ("Phase 3: Selection", self._phase3_selection, None),
            ("Phase 4: Production", self._phase4_production, None),
        ]
        
        results = {}
        
        with tqdm(total=len(phases), desc="Overall Progress", unit="phase") as pbar:
            # Phase 1: Ingestion
            phase_name, phase_func, phase_args = phases[0]
            pbar.set_description(phase_name)
            phase1_results = phase_func(*phase_args)
            results['phase1'] = phase1_results
            pbar.update(1)
            
            # Phase 2: Analysis
            phase_name, phase_func, _ = phases[1]
            pbar.set_description(phase_name)
            phase2_results = phase_func(phase1_results)
            results['phase2'] = phase2_results
            pbar.update(1)
            
            # Phase 3: Selection
            phase_name, phase_func, _ = phases[2]
            pbar.set_description(phase_name)
            phase3_results = phase_func(phase1_results, phase2_results)
            results['phase3'] = phase3_results
            pbar.update(1)
            
            # Phase 4: Production
            phase_name, phase_func, _ = phases[3]
            pbar.set_description(phase_name)
            phase4_results = phase_func(phase1_results, phase3_results)
            results['phase4'] = phase4_results
            pbar.update(1)
        
        print("\n" + "=" * 60)
        print("Pipeline completed successfully!")
        print("=" * 60)
        
        return phase4_results
    
    def _phase1_ingestion(self, video_a_url: str, video_b_url: str, video_b1_url: str) -> Dict:
        """Phase 1: Download and transcribe all videos"""
        results = {}
        
        videos = {
            'A': video_a_url,
            'B': video_b_url,
            'B_1': video_b1_url
        }
        
        print("\n[Phase 1] Ingestion - Downloading and transcribing videos...")
        
        with tqdm(total=len(videos), desc="Processing videos", unit="video") as pbar:
            for video_id, url in videos.items():
                pbar.set_description(f"Processing {video_id}")
                
                # Get video info
                info = self.downloader.get_video_info(url)
                actual_video_id = info.get('id', video_id)
                print(f"\n  [{video_id}] Title: {info['title']}")
                print(f"  [{video_id}] Duration: {info['duration']}s")
                print(f"  [{video_id}] Video ID: {actual_video_id}")
                
                # Download audio (with caching)
                audio_path = self.downloader.download_audio(url, actual_video_id)
                print(f"  [{video_id}] Audio: {audio_path}")
                
                # Transcribe (with caching)
                print(f"  [{video_id}] Starting transcription...")
                transcript = self.transcriber.transcribe(audio_path, video_id=actual_video_id)
                print(f"  [{video_id}] ✓ Transcription completed")
                
                # Transcript is already saved by transcriber, just get the path
                transcript_path = self.downloads_dir / "transcripts" / f"{actual_video_id}.json"
                print(f"  [{video_id}] Transcript: {transcript_path}")
                
                # Download video (optional, for final rendering, with caching)
                video_path = self.downloader.download_video(url, actual_video_id)
                if video_path:
                    print(f"  [{video_id}] Video: {video_path}")
                
                results[video_id] = {
                    'url': url,
                    'info': info,
                    'audio_path': audio_path,
                    'video_path': video_path,
                    'transcript': transcript,
                    'transcript_path': str(transcript_path)
                }
                
                pbar.update(1)
        
        return results
    
    def _phase2_analysis(self, phase1_results: Dict) -> Dict:
        """Phase 2: Analyze B vs B_1 to extract editing patterns"""
        print("\n[Phase 2] Analysis - Learning editing patterns...")
        
        b_data = phase1_results['B']
        b1_data = phase1_results['B_1']
        
        # Alignment: Find keep ranges
        print("  Aligning B and B_1...")
        with tqdm(total=2, desc="Analysis steps", unit="step", leave=False) as pbar:
            # Try transcript-based alignment first (more accurate for speech)
            pbar.set_description("Aligning transcripts")
            keep_ranges = self.aligner.align_by_transcript(
                b_data['transcript'],
                b1_data['transcript']
            )
            pbar.update(1)
            
            # If transcript alignment fails, try audio alignment
            if not keep_ranges:
                print("  Transcript alignment failed, trying audio alignment...")
                pbar.set_description("Aligning audio")
                keep_ranges = self.aligner.align_audio(
                    b_data['audio_path'],
                    b1_data['audio_path']
                )
            pbar.update(1)
        
        print(f"  ✓ Found {len(keep_ranges)} keep ranges")
        for i, (start, end) in enumerate(keep_ranges):
            print(f"    Range {i+1}: {start:.1f}s - {end:.1f}s")
        
        # Style extraction
        print("  Extracting editing style with LLM...")
        style_analysis = self.analyzer.extract_style(
            b_data['transcript'].get('segments', []),
            keep_ranges
        )
        
        print(f"  ✓ Style analysis completed:")
        print(f"    Topics: {style_analysis.get('topics', [])}")
        print(f"    Tone: {style_analysis.get('tone', 'unknown')}")
        print(f"    Highlights: {style_analysis.get('highlights', [])}")
        
        return {
            'keep_ranges': keep_ranges,
            'style_analysis': style_analysis
        }
    
    def _phase3_selection(self, phase1_results: Dict, phase2_results: Dict) -> Dict:
        """Phase 3: Apply patterns to video A"""
        print("\n[Phase 3] Selection - Applying patterns to source video...")
        
        a_data = phase1_results['A']
        style_analysis = phase2_results['style_analysis']
        
        # Content filtering
        print("  Selecting segments from A based on style criteria...")
        with tqdm(total=2, desc="Selection steps", unit="step", leave=False) as pbar:
            pbar.set_description("LLM segment selection")
            selected_segments = self.analyzer.select_segments(
                a_data['transcript'],
                style_analysis
            )
            pbar.update(1)
            
            # Music/effect logic
            pbar.set_description("Identifying music points")
            music_points = self.analyzer.identify_music_points(
                selected_segments,
                a_data['transcript']
            )
            pbar.update(1)
        
        print(f"  ✓ Selected {len(selected_segments)} segments")
        print(f"  ✓ Found {len(music_points)} music insertion points")
        
        # Create EDL format
        edl_segments = []
        for seg in selected_segments:
            edl_segments.append({
                "start": seg.get('start', 0),
                "end": seg.get('end', 0),
                "action": "keep",
                "music": any(
                    mp.get('start', 0) <= seg.get('start', 0) <= mp.get('end', 0)
                    for mp in music_points
                )
            })
        
        # Remove overlapping segments and sort by start time
        edl_segments = self._remove_overlapping_segments(edl_segments)
        edl_segments = sorted(edl_segments, key=lambda x: x.get('start', 0))
        
        return {
            'selected_segments': selected_segments,
            'music_points': music_points,
            'edl_segments': edl_segments
        }
    
    def _remove_overlapping_segments(self, segments: List[Dict]) -> List[Dict]:
        """Remove overlapping segments, keeping the longer one"""
        if not segments:
            return []
        
        # Sort by start time
        sorted_segments = sorted(segments, key=lambda x: x.get('start', 0))
        non_overlapping = []
        
        for current in sorted_segments:
            current_start = current.get('start', 0)
            current_end = current.get('end', 0)
            
            # Check if current overlaps with any existing segment
            overlaps = False
            for existing in non_overlapping:
                existing_start = existing.get('start', 0)
                existing_end = existing.get('end', 0)
                
                # Check for overlap
                if not (current_end <= existing_start or current_start >= existing_end):
                    overlaps = True
                    # Keep the longer segment
                    current_duration = current_end - current_start
                    existing_duration = existing_end - existing_start
                    
                    if current_duration > existing_duration:
                        # Replace existing with current
                        non_overlapping.remove(existing)
                        non_overlapping.append(current)
                    break
            
            if not overlaps:
                non_overlapping.append(current)
        
        return non_overlapping
    
    def _phase4_production(self, phase1_results: Dict, phase3_results: Dict) -> Dict:
        """Phase 4: Generate EDL and render final video"""
        print("\n[Phase 4] Production - Rendering final video...")
        
        a_data = phase1_results['A']
        edl_segments = phase3_results['edl_segments']
        
        # Create EDL
        print("  Creating Edit Decision List (EDL)...")
        edl_path = self.outputs_dir / "edit_decision_list.json"
        edl = self.editor.create_edl(edl_segments, str(edl_path))
        print(f"  ✓ EDL created: {edl_path}")
        
        # Render video (if video was downloaded)
        output_video_path = None
        if a_data.get('video_path'):
            print("  Rendering final video (this may take a while)...")
            output_video_path = self.outputs_dir / "output_A_1.mp4"
            self.editor.render_video(
                a_data['video_path'],
                str(edl_path),
                str(output_video_path)
            )
            print(f"  ✓ Video rendered: {output_video_path}")
        else:
            print("  ⚠ Warning: Video not downloaded, skipping rendering")
            print("  EDL created - you can use it with external tools")
        
        # Save music flags
        print("  Saving music flags...")
        music_flags_path = self.outputs_dir / "music_flags.json"
        self.editor.add_music_flags(
            str(output_video_path) if output_video_path else "",
            phase3_results['music_points'],
            str(music_flags_path)
        )
        print(f"  ✓ Music flags saved: {music_flags_path}")
        
        return {
            'edl_path': str(edl_path),
            'output_video_path': str(output_video_path) if output_video_path else None,
            'music_flags_path': str(music_flags_path)
        }

