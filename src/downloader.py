"""
Video and audio downloader using yt-dlp
"""
import os
import yt_dlp
from pathlib import Path
from typing import Optional, Dict


class VideoDownloader:
    def __init__(self, output_dir: str = "downloads"):
        self.output_dir = Path(output_dir)
        self.videos_dir = self.output_dir / "videos"
        self.audio_dir = self.output_dir / "audio"
        
        # Create directories
        self.videos_dir.mkdir(parents=True, exist_ok=True)
        self.audio_dir.mkdir(parents=True, exist_ok=True)
    
    def _get_video_id_from_url(self, url: str) -> str:
        """Extract video ID from URL for caching"""
        try:
            ydl_opts = {'quiet': True, 'no_warnings': True}
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=False)
                return info.get('id', '')
        except:
            # Fallback: use hash of URL
            import hashlib
            return hashlib.md5(url.encode()).hexdigest()[:12]
    
    def download_audio(self, url: str, video_id: str = None) -> str:
        """Download audio from YouTube URL and return path to audio file"""
        if video_id is None:
            video_id = self._get_video_id_from_url(url)
        
        audio_path = self.audio_dir / f"{video_id}.wav"
        
        # Check if audio already exists
        if audio_path.exists():
            print(f"  ✓ Audio already exists: {audio_path}")
            return str(audio_path)
        
        # Try other formats
        for ext in ['.wav', '.m4a', '.mp3']:
            candidate = self.audio_dir / f"{video_id}{ext}"
            if candidate.exists():
                print(f"  ✓ Audio already exists: {candidate}")
                return str(candidate)
        
        print(f"  Downloading audio...")
        
        ydl_opts = {
            'format': 'bestaudio/best',
            'outtmpl': str(audio_path.with_suffix('')),
            'postprocessors': [{
                'key': 'FFmpegExtractAudio',
                'preferredcodec': 'wav',
                'preferredquality': '192',
            }],
            'quiet': False,
            'no_warnings': False,
        }
        
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([url])
        
        # yt-dlp may add extension, so find the actual file
        actual_path = audio_path
        if not actual_path.exists():
            # Try without extension
            for ext in ['.wav', '.m4a', '.mp3']:
                candidate = audio_path.with_suffix(ext)
                if candidate.exists():
                    actual_path = candidate
                    break
        
        # Move to audio directory if not already there
        if actual_path.parent != self.audio_dir:
            new_path = self.audio_dir / actual_path.name
            if actual_path.exists():
                import shutil
                shutil.move(str(actual_path), str(new_path))
                actual_path = new_path
        
        return str(actual_path)
    
    def download_video(self, url: str, video_id: str = None) -> Optional[str]:
        """Download video from YouTube URL and return path to video file"""
        if video_id is None:
            video_id = self._get_video_id_from_url(url)
        
        video_path = self.videos_dir / f"{video_id}.mp4"
        
        # Check if video already exists
        if video_path.exists():
            print(f"  ✓ Video already exists: {video_path}")
            return str(video_path)
        
        # Try other formats
        for ext in ['.mp4', '.webm', '.mkv']:
            candidate = self.videos_dir / f"{video_id}{ext}"
            if candidate.exists():
                print(f"  ✓ Video already exists: {candidate}")
                return str(candidate)
        
        print(f"  Downloading video...")
        
        ydl_opts = {
            'format': 'bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best',
            'outtmpl': str(video_path.with_suffix('')),
            'quiet': False,
            'no_warnings': False,
        }
        
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([url])
        
        # Find actual file
        if video_path.exists():
            return str(video_path)
        
        # Try to find any video file
        for ext in ['.mp4', '.webm', '.mkv']:
            candidate = video_path.with_suffix(ext)
            if candidate.exists():
                # Move to videos directory if not already there
                if candidate.parent != self.videos_dir:
                    new_path = self.videos_dir / candidate.name
                    import shutil
                    shutil.move(str(candidate), str(new_path))
                    return str(new_path)
                return str(candidate)
        
        return None
    
    def get_video_info(self, url: str) -> Dict:
        """Get video metadata without downloading"""
        ydl_opts = {
            'quiet': True,
            'no_warnings': True,
        }
        
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
            return {
                'title': info.get('title', ''),
                'duration': info.get('duration', 0),
                'id': info.get('id', ''),
            }

