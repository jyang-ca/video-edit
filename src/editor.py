"""
Video editing and rendering using MoviePy
"""
try:
    # MoviePy 2.x - direct imports from moviepy
    from moviepy import VideoFileClip, concatenate_videoclips, CompositeVideoClip
except ImportError:
    # MoviePy 1.x fallback
    try:
        from moviepy.editor import VideoFileClip, concatenate_videoclips, CompositeVideoClip
    except ImportError:
        # Alternative fallback
        from moviepy import VideoFileClip
        from moviepy import concatenate_videoclips
        from moviepy import CompositeVideoClip

from typing import List, Dict
import json
from pathlib import Path


class VideoEditor:
    def __init__(self, output_dir: str = "outputs"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
    
    def create_edl(self, segments: List[Dict], output_path: str):
        """
        Create Edit Decision List (EDL) in JSON format
        
        Args:
            segments: List of dicts with 'start', 'end', 'action', 'music' keys
            output_path: Path to save EDL JSON file
        """
        edl = {
            "version": "1.0",
            "segments": segments
        }
        
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(edl, f, ensure_ascii=False, indent=2)
        
        print(f"EDL saved to: {output_path}")
        return edl
    
    def render_video(self, video_path: str, edl_path: str, output_path: str):
        """
        Render final edited video based on EDL
        
        Args:
            video_path: Path to source video
            edl_path: Path to EDL JSON file
            output_path: Path to save final video
        """
        print(f"Loading video: {video_path}")
        source_video = VideoFileClip(video_path)
        
        print(f"Loading EDL: {edl_path}")
        with open(edl_path, 'r', encoding='utf-8') as f:
            edl = json.load(f)
        
        segments = edl.get('segments', [])
        
        # Extract clips based on EDL
        clips = []
        for seg in segments:
            if seg.get('action') == 'keep':
                start = seg.get('start', 0)
                end = seg.get('end', 0)
                
                # Ensure times are within video duration
                start = max(0, min(start, source_video.duration))
                end = max(start, min(end, source_video.duration))
                
                if end > start:
                    # MoviePy 2.x uses subclipped instead of subclip
                    try:
                        clip = source_video.subclipped(start, end)
                    except AttributeError:
                        # Fallback for MoviePy 1.x
                        clip = source_video.subclip(start, end)
                    clips.append(clip)
        
        if not clips:
            print("No clips to render!")
            return None
        
        print(f"Concatenating {len(clips)} clips...")
        final_video = concatenate_videoclips(clips, method="compose")
        
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        print(f"Rendering final video to: {output_path}")
        # MoviePy 2.x doesn't support verbose and logger parameters
        try:
            # Try MoviePy 2.x (without verbose/logger)
            final_video.write_videofile(
                str(output_path),
                codec='libx264',
                audio_codec='aac',
                temp_audiofile=str(self.output_dir / 'temp_audio.m4a'),
                remove_temp=True
            )
        except TypeError as e:
            # If it still fails, try with minimal parameters
            if 'verbose' in str(e) or 'logger' in str(e):
                final_video.write_videofile(
                    str(output_path),
                    codec='libx264',
                    audio_codec='aac'
                )
            else:
                raise
        
        # Clean up
        source_video.close()
        final_video.close()
        
        print(f"Video rendered successfully: {output_path}")
        return str(output_path)
    
    def add_music_flags(self, video_path: str, music_points: List[Dict], output_path: str):
        """
        Add music at specified points (placeholder - actual music insertion would require audio files)
        For now, this just creates metadata about where music should be added
        """
        # This is a placeholder - actual music insertion would require:
        # 1. Music files
        # 2. Audio mixing with MoviePy
        # 3. Volume ducking for speech
        
        metadata = {
            "video": video_path,
            "music_points": music_points
        }
        
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(metadata, f, ensure_ascii=False, indent=2)
        
        print(f"Music flags saved to: {output_path}")
        return metadata

