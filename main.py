#!/usr/bin/env python3
"""
Main entry point for Reference-Based Auto Video Editor
"""
import sys
import os
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent))

from src.pipeline import VideoEditPipeline
from dotenv import load_dotenv


def main():
    # Load environment variables
    load_dotenv()
    
    # Ensure API key is provided via environment (.env) and do not hardcode secrets
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError(
            "OPENAI_API_KEY is not set. Please create a .env file with "
            "OPENAI_API_KEY=your_api_key_here"
        )
    
    # Video URLs
    video_a_url = "https://www.youtube.com/live/j6TKdDmRnW0?si=Jzk4Oxz_YJwuoXo-"
    video_b_url = "https://www.youtube.com/live/MZmon_BmJxw?si=KSBlNxZFgi6PC2jk"
    video_b1_url = "https://youtu.be/drjhiket54Q?si=BE2t2KzXMDX7F55Y"
    
    # Initialize pipeline with API transcription (set to False to use local Whisper)
    pipeline = VideoEditPipeline(
        downloads_dir="downloads",
        outputs_dir="outputs",
        use_api_transcription=True  # Use OpenAI Whisper API instead of local model
    )
    
    # Run pipeline
    try:
        results = pipeline.run(video_a_url, video_b_url, video_b1_url)
        
        print("\n" + "=" * 60)
        print("Results:")
        print("=" * 60)
        print(f"EDL: {results['edl_path']}")
        if results['output_video_path']:
            print(f"Output Video: {results['output_video_path']}")
        print(f"Music Flags: {results['music_flags_path']}")
        print("=" * 60)
        
    except Exception as e:
        print(f"\nError: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()

