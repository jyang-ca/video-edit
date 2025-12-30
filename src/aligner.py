"""
Audio alignment between original and edited videos
"""
import numpy as np
import librosa
from typing import List, Tuple, Dict
from scipy import signal
from scipy.spatial.distance import cdist


class AudioAligner:
    def __init__(self):
        pass
    
    def extract_features(self, audio_path: str, hop_length: int = 512) -> np.ndarray:
        """Extract MFCC features from audio"""
        y, sr = librosa.load(audio_path, sr=16000)
        
        # Extract MFCC features
        mfcc = librosa.feature.mfcc(y=y, sr=sr, n_mfcc=13, hop_length=hop_length)
        
        # Extract chroma features
        chroma = librosa.feature.chroma(y=y, sr=sr, hop_length=hop_length)
        
        # Combine features
        features = np.vstack([mfcc, chroma])
        
        return features.T  # Shape: (time_frames, features)
    
    def align_audio(self, original_audio: str, edited_audio: str) -> List[Tuple[float, float]]:
        """
        Align edited audio to original audio and return keep ranges
        
        Returns:
            List of (start_time, end_time) tuples in original audio timeline
        """
        print("Extracting features from original audio...")
        orig_features = self.extract_features(original_audio)
        
        print("Extracting features from edited audio...")
        edit_features = self.extract_features(edited_audio)
        
        print("Computing alignment...")
        # Use dynamic time warping (DTW) for alignment
        keep_ranges = self._dtw_alignment(orig_features, edit_features)
        
        return keep_ranges
    
    def _dtw_alignment(self, orig_features: np.ndarray, edit_features: np.ndarray) -> List[Tuple[float, float]]:
        """
        Use DTW to find matching segments
        This is a simplified version - in production, you'd use a more sophisticated approach
        """
        # Compute distance matrix
        distance_matrix = cdist(orig_features, edit_features, metric='euclidean')
        
        # Simple approach: find best matching window
        # For production, use proper DTW algorithm
        window_size = min(len(edit_features), len(orig_features) // 2)
        
        best_matches = []
        i = 0
        
        while i < len(orig_features) - window_size:
            # Find best matching window
            window_distances = []
            for j in range(len(edit_features) - window_size + 1):
                orig_window = orig_features[i:i+window_size]
                edit_window = edit_features[j:j+window_size]
                dist = np.mean(cdist(orig_window, edit_window, metric='euclidean'))
                window_distances.append((j, dist))
            
            if window_distances:
                best_match_idx, best_dist = min(window_distances, key=lambda x: x[1])
                
                # If distance is reasonable, consider it a match
                if best_dist < np.percentile([d for _, d in window_distances], 25):
                    # Convert frame indices to time (assuming 512 hop_length at 16kHz)
                    hop_length = 512
                    sr = 16000
                    time_per_frame = hop_length / sr
                    
                    start_time = i * time_per_frame
                    end_time = (i + window_size) * time_per_frame
                    best_matches.append((start_time, end_time))
                    i += window_size
                else:
                    i += window_size // 2
            else:
                i += window_size
        
        return best_matches
    
    def align_by_transcript(self, orig_transcript: Dict, edit_transcript: Dict) -> List[Tuple[float, float]]:
        """
        Align by matching transcript segments (more accurate for speech)
        """
        orig_segments = orig_transcript.get('segments', [])
        edit_segments = edit_transcript.get('segments', [])
        
        keep_ranges = []
        
        # Match edit segments to original segments
        for edit_seg in edit_segments:
            edit_text = edit_seg.get('text', '').strip()
            if not edit_text:
                continue
            
            # Find best matching original segment
            best_match = None
            best_score = 0
            
            for orig_seg in orig_segments:
                orig_text = orig_seg.get('text', '').strip()
                
                # Simple text similarity (can be improved with fuzzy matching)
                similarity = self._text_similarity(edit_text, orig_text)
                
                if similarity > best_score and similarity > 0.5:  # Threshold
                    best_score = similarity
                    best_match = orig_seg
            
            if best_match:
                keep_ranges.append((
                    best_match.get('start', 0),
                    best_match.get('end', 0)
                ))
        
        # Merge overlapping ranges
        keep_ranges = self._merge_ranges(keep_ranges)
        
        return keep_ranges
    
    def _text_similarity(self, text1: str, text2: str) -> float:
        """Simple text similarity using word overlap"""
        words1 = set(text1.split())
        words2 = set(text2.split())
        
        if not words1 or not words2:
            return 0.0
        
        intersection = words1.intersection(words2)
        union = words1.union(words2)
        
        return len(intersection) / len(union) if union else 0.0
    
    def _merge_ranges(self, ranges: List[Tuple[float, float]], gap_threshold: float = 2.0) -> List[Tuple[float, float]]:
        """Merge overlapping or close ranges"""
        if not ranges:
            return []
        
        sorted_ranges = sorted(ranges, key=lambda x: x[0])
        merged = [sorted_ranges[0]]
        
        for current in sorted_ranges[1:]:
            last = merged[-1]
            
            # If current overlaps or is close to last, merge them
            if current[0] <= last[1] + gap_threshold:
                merged[-1] = (last[0], max(last[1], current[1]))
            else:
                merged.append(current)
        
        return merged



