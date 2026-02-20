"""
DeepGuard — Video Processing Module
BACKEND PERSON 1's FILE

Extracts frames from videos for face matching + deepfake detection.
Uses OpenCV (CPU-only, no GPU needed).
"""

import cv2
import os
from pathlib import Path


class VideoProcessor:
    def __init__(self, frames_dir: str):
        self.frames_dir = frames_dir
        os.makedirs(frames_dir, exist_ok=True)

    def extract_frames(
        self, 
        video_path: str, 
        frame_interval: int = 30,
        max_frames: int = 20
    ) -> list[str]:
        """
        Extract frames from a video file.
        
        Args:
            video_path: Path to video file
            frame_interval: Extract 1 frame every N frames (default: 30 = ~1 per second)
            max_frames: Maximum number of frames to extract (keep low for CPU)
            
        Returns:
            List of paths to extracted frame images
        """
        cap = cv2.VideoCapture(video_path)
        
        if not cap.isOpened():
            print(f"[ERROR] Cannot open video: {video_path}")
            return []

        fps = cap.get(cv2.CAP_PROP_FPS)
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        duration = total_frames / fps if fps > 0 else 0

        print(f"[VIDEO] {fps:.0f} FPS, {total_frames} frames, {duration:.1f}s duration")

        # Create unique directory for this video's frames
        video_id = Path(video_path).stem
        video_frames_dir = os.path.join(self.frames_dir, video_id)
        os.makedirs(video_frames_dir, exist_ok=True)

        frame_paths = []
        frame_count = 0
        saved_count = 0

        while cap.isOpened() and saved_count < max_frames:
            ret, frame = cap.read()
            if not ret:
                break

            if frame_count % frame_interval == 0:
                frame_filename = f"frame_{saved_count:04d}.jpg"
                frame_path = os.path.join(video_frames_dir, frame_filename)
                cv2.imwrite(frame_path, frame)
                frame_paths.append(frame_path)
                saved_count += 1

            frame_count += 1

        cap.release()
        print(f"[OK] Extracted {saved_count} frames from video")

        return frame_paths

    def get_video_info(self, video_path: str) -> dict:
        """Get basic video metadata"""
        cap = cv2.VideoCapture(video_path)
        
        if not cap.isOpened():
            return {"error": "Cannot open video"}

        info = {
            "fps": cap.get(cv2.CAP_PROP_FPS),
            "total_frames": int(cap.get(cv2.CAP_PROP_FRAME_COUNT)),
            "width": int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
            "height": int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)),
        }
        info["duration_seconds"] = info["total_frames"] / info["fps"] if info["fps"] > 0 else 0

        cap.release()
        return info
