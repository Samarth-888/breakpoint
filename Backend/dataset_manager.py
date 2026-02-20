"""
DeepGuard Dataset Manager
Handles structured file storage and SHA256-based caching.

Upload flow:
  1. Save file into dataset/<media_type>/ folder
  2. Compute SHA256 hash
  3. Check database for existing result (cache hit)
  4. If cache miss -> run detector -> store result in DB
"""

import hashlib
import json
import os
import shutil
from pathlib import Path

from sqlalchemy.orm import Session

from database import MediaAnalysis

# ------------------------------------------------------------------
# Dataset directory structure
# ------------------------------------------------------------------
BASE_DATASET_DIR = os.path.join(os.path.dirname(__file__), "dataset")

MEDIA_FOLDERS = {
    "image": "images",
    "video": "videos",
    "audio": "audio",
}


def _ensure_dirs():
    """Create dataset directories if they don't exist."""
    for folder in MEDIA_FOLDERS.values():
        os.makedirs(os.path.join(BASE_DATASET_DIR, folder), exist_ok=True)


_ensure_dirs()


# ------------------------------------------------------------------
# Core utilities
# ------------------------------------------------------------------
def compute_sha256(file_path: str) -> str:
    """Return the SHA256 hex digest of a file."""
    sha = hashlib.sha256()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            sha.update(chunk)
    return sha.hexdigest()


def save_to_dataset(source_path: str, original_filename: str, media_type: str) -> str:
    """
    Copy a file into the structured dataset directory.
    Returns the absolute path to the saved file.
    """
    folder = MEDIA_FOLDERS.get(media_type, "other")
    dest_dir = os.path.join(BASE_DATASET_DIR, folder)
    os.makedirs(dest_dir, exist_ok=True)

    # Prevent name collisions by prepending the hash prefix
    file_hash_prefix = compute_sha256(source_path)[:12]
    safe_name = f"{file_hash_prefix}_{original_filename}"
    dest_path = os.path.join(dest_dir, safe_name)

    shutil.copy2(source_path, dest_path)
    return dest_path


# ------------------------------------------------------------------
# Cache layer (check DB before running model)
# ------------------------------------------------------------------
def lookup_cache(db: Session, file_hash: str):
    """
    Look up a previous analysis result by file hash.
    Returns dict if cache hit, None if miss.
    """
    record = db.query(MediaAnalysis).filter(MediaAnalysis.file_hash == file_hash).first()
    if record:
        print(f"[CACHE] HIT for hash {file_hash[:12]}...")
        result = record.to_dict()
        result["cached"] = True
        return result
    print(f"[CACHE] MISS for hash {file_hash[:12]}...")
    return None


def store_result(
    db: Session,
    *,
    file_name: str,
    file_hash: str,
    media_type: str,
    result_label: str,
    confidence_score: float,
    details: dict = None,
) -> dict:
    """Persist an analysis result to the database."""
    record = MediaAnalysis(
        file_name=file_name,
        file_hash=file_hash,
        media_type=media_type,
        result=result_label,
        confidence_score=confidence_score,
        details_json=json.dumps(details) if details else None,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    print(f"[DB] Stored result for {file_name} (hash {file_hash[:12]}...)")
    out = record.to_dict()
    out["cached"] = False
    return out


# ------------------------------------------------------------------
# High-level "analyze with cache" helpers
# ------------------------------------------------------------------
def analyze_image_with_cache(
    db: Session,
    image_path: str,
    original_filename: str,
    detector,
) -> dict:
    """
    Full pipeline: hash -> cache check -> detect -> store.
    """
    file_hash = compute_sha256(image_path)

    # 1. Check cache
    cached = lookup_cache(db, file_hash)
    if cached:
        return cached

    # 2. Run model
    result = detector.analyze_image(image_path)

    # 3. Store in DB
    return store_result(
        db,
        file_name=original_filename,
        file_hash=file_hash,
        media_type="image",
        result_label=result.get("label", "Unknown"),
        confidence_score=result.get("score", 0.5),
        details=result.get("details"),
    )


def analyze_audio_with_cache(
    db: Session,
    audio_path: str,
    original_filename: str,
    voice_detector,
) -> dict:
    """Full pipeline for voice clone detection with caching."""
    file_hash = compute_sha256(audio_path)

    # 1. Check cache
    cached = lookup_cache(db, file_hash)
    if cached:
        return cached

    # 2. Run voice comparison
    result = voice_detector.compare_voice(audio_path)

    label = "Clone" if result.get("is_clone") else "Original"
    score = result.get("similarity", 0.0)

    # 3. Store in DB
    return store_result(
        db,
        file_name=original_filename,
        file_hash=file_hash,
        media_type="audio",
        result_label=label,
        confidence_score=score,
        details=result,
    )


def get_analysis_history(db: Session, media_type: str = None) -> list:
    """
    Fetch past analysis records from the database.
    Optionally filter by media_type. Newest first.
    """
    query = db.query(MediaAnalysis)
    if media_type:
        query = query.filter(MediaAnalysis.media_type == media_type)
    records = query.order_by(MediaAnalysis.created_at.desc()).all()
    return [r.to_dict() for r in records]
