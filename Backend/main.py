"""
DeepGuard — Identity Theft Early Warning System
Main FastAPI Application

MERGED: Person 1 (Face/Video/Frontend) + Person 2 (DB Cache/Alerts/History)
"""

from fastapi import FastAPI, UploadFile, File, Form, HTTPException, Depends, Query, Header
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from pydantic import BaseModel
import os
import shutil
import uuid
import tempfile
import jwt
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

# ─── Import our modules ─────────────────────────────────────────
from face_matching import FaceMatcher
from deepfake_detection import DeepfakeDetector
from voice_detection import VoiceDetector
from video_processor import VideoProcessor
from alerts import AlertSystem
from database import User, get_db
from dataset_manager import (
    save_to_dataset,
    analyze_image_with_cache,
    analyze_audio_with_cache,
    get_analysis_history,
)
import hashlib

def get_password_hash(password: str):
    return hashlib.sha256(password.encode()).hexdigest()

def verify_password(plain_password: str, hashed_password: str):
    return get_password_hash(plain_password) == hashed_password

# ─── App Setup ───────────────────────────────────────────────────
app = FastAPI(
    title="DeepGuard",
    description="Identity Theft Early Warning System",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ─── Directory Setup ─────────────────────────────────────────────
BASE_DIR = Path(__file__).parent
UPLOAD_DIR = BASE_DIR / "uploads"
REGISTERED_FACES_DIR = UPLOAD_DIR / "registered_faces"
SCAN_DATASET_DIR = UPLOAD_DIR / "scan_dataset"
VOICE_DIR = UPLOAD_DIR / "voices"
VIDEO_DIR = UPLOAD_DIR / "videos"
FRAMES_DIR = UPLOAD_DIR / "frames"

for d in [REGISTERED_FACES_DIR, SCAN_DATASET_DIR, VOICE_DIR, VIDEO_DIR, FRAMES_DIR]:
    d.mkdir(parents=True, exist_ok=True)

# ─── Initialize Modules ─────────────────────────────────────────
face_matcher = FaceMatcher(str(REGISTERED_FACES_DIR))
deepfake_detector = DeepfakeDetector()
voice_detector = VoiceDetector()
video_processor = VideoProcessor(str(FRAMES_DIR))
alert_system = AlertSystem()

# ─── Mount static files ─────────────────────────────────────────
FRONTEND_DIR = BASE_DIR.parent / "Frontend"
if not FRONTEND_DIR.exists():
    # Fallback to lowercase just in case
    FRONTEND_DIR = BASE_DIR.parent / "frontend"

if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")

# Mount uploads directory to serve images/videos
if UPLOAD_DIR.exists():
    app.mount("/uploads", StaticFiles(directory=str(UPLOAD_DIR)), name="uploads")


# ─── Helper ──────────────────────────────────────────────────────
def _save_upload_to_temp(upload: UploadFile) -> str:
    """Write an UploadFile to a temp file and return its path."""
    suffix = os.path.splitext(upload.filename or "file")[1]
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=suffix)
    try:
        shutil.copyfileobj(upload.file, tmp)
    finally:
        tmp.close()
    return tmp.name


# ═══════════════════════════════════════════════════════════════════
# PERSON 1's ENDPOINTS (Frontend + Face + Video)
# ═══════════════════════════════════════════════════════════════════

@app.get("/")
async def root():
    """Serve the frontend"""
    index_path = FRONTEND_DIR / "index.html"
    if index_path.exists():
        return HTMLResponse(content=index_path.read_text(encoding="utf-8"))
    return {"message": "DeepGuard API is running. Frontend not found."}


# ─── Auth ────────────────────────────────────────────────────────

SECRET_KEY = "deepshield_secret_key"
ALGORITHM = "HS256"

class LoginRequest(BaseModel):
    email: str
    password: str

class RegisterRequest(BaseModel):
    email: str
    password: str
    name: str

def create_jwt_token(data: dict):
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(days=7) # Long-lived for demo
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)

def verify_token(authorization: str = Header(None)):
    if not authorization:
        # For demo/guest mode, we can allow no auth if we want, 
        # but let's just make the frontend always send a token.
        print("[AUTH] Missing Authorization header.")
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    if not authorization.startswith("Bearer "):
        print(f"[AUTH] Invalid header format")
        raise HTTPException(status_code=401, detail="Invalid token format")
        
    token = authorization.split(" ")[1]
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload
    except Exception as e:
        print(f"[AUTH] Token error: {e}")
        raise HTTPException(status_code=401, detail="Invalid or expired token")

@app.post("/register")
async def register(req: RegisterRequest, db: Session = Depends(get_db)):
    print(f"[AUTH] Register attempt: {req.email}")
    existing_user = db.query(User).filter(User.email == req.email).first()
    if existing_user:
        raise HTTPException(status_code=400, detail="Email already registered")
    
    new_user = User(
        email=req.email,
        hashed_password=get_password_hash(req.password),
        name=req.name
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    
    token = create_jwt_token({"sub": req.email, "user_id": req.name})
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {"email": req.email, "name": req.name}
    }

@app.post("/login")
async def login(req: LoginRequest, db: Session = Depends(get_db)):
    print(f"[AUTH] Login attempt: {req.email}")
    
    # Special case for guest
    if req.email == "guest@deepshield.ai":
        token = create_jwt_token({"sub": "guest@deepshield.ai", "user_id": "Guest"})
        return {
            "access_token": token,
            "token_type": "bearer",
            "user": {"email": "guest@deepshield.ai", "name": "Guest"}
        }

    user = db.query(User).filter(User.email == req.email).first()
    if not user or not verify_password(req.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    
    token = create_jwt_token({"sub": user.email, "user_id": user.name})
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "email": user.email, 
            "name": user.name, 
            "profile_image": user.profile_image
        }
    }



@app.post("/api/register-face")
async def register_face(
    file: UploadFile = File(...),
    user_payload: dict = Depends(verify_token),
    db: Session = Depends(get_db)
):
    """Register a user's face for monitoring and link to account."""
    user_email = user_payload.get("sub")
    user = db.query(User).filter(User.email == user_email).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    file_ext = Path(file.filename).suffix or ".jpg"
    file_id = f"{user.name}_{uuid.uuid4().hex[:8]}{file_ext}"
    file_path = REGISTERED_FACES_DIR / file_id

    with open(file_path, "wb") as f:
        shutil.copyfileobj(file.file, f)

    success, message = face_matcher.register_face(str(file_path), user.name)

    if not success:
        os.remove(file_path)
        raise HTTPException(status_code=400, detail=message)

    # Save to user profile!
    user.profile_image = f"/uploads/registered_faces/{file_id}"
    db.commit()

    return {
        "status": "success",
        "message": f"Face registered for {user.name}",
        "profile_image": user.profile_image
    }


@app.post("/api/scan-images")
async def scan_images(db: Session = Depends(get_db)):
    """
    Scan the dataset for registered faces + deepfake detection.
    Now with DB caching — repeat scans return instant results!
    """
    image_extensions = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
    dataset_images = [
        str(f) for f in SCAN_DATASET_DIR.iterdir()
        if f.suffix.lower() in image_extensions
    ]

    if not dataset_images:
        return {
            "status": "warning",
            "message": "No images in scan dataset. Add images to backend/uploads/scan_dataset/",
            "matches": []
        }

    # Run face matching
    matches = face_matcher.find_matches(dataset_images)

    # Run deepfake detection on matched images (with DB caching!)
    results = []
    for match in matches:
        # Use cached analysis if available
        cached_result = analyze_image_with_cache(
            db, match["image_path"], Path(match["image_path"]).name, deepfake_detector
        )

        deepfake_score = cached_result.get("confidence_score", 0.5)
        deepfake_label = cached_result.get("result", "Unknown")

        results.append({
            "image_path": match["image_path"],
            "image_name": Path(match["image_path"]).name,
            "matched_user": match["matched_user"],
            "face_confidence": round(match["confidence"], 2),
            "deepfake_score": deepfake_score,
            "deepfake_label": deepfake_label,
            "is_suspicious": deepfake_score > 0.6,
            "cached": cached_result.get("cached", False),
        })

        # Create alert if suspicious
        if deepfake_score > 0.6:
            alert_system.create_alert("deepfake_image", {
                "score": deepfake_score,
                "file_name": Path(match["image_path"]).name,
                "label": deepfake_label,
                "matched_user": match["matched_user"],
            })

    results.sort(key=lambda x: x["deepfake_score"], reverse=True)
    suspicious_count = sum(1 for r in results if r["is_suspicious"])

    return {
        "status": "success",
        "total_scanned": len(dataset_images),
        "faces_found": len(results),
        "suspicious_count": suspicious_count,
        "results": results
    }


@app.post("/api/scan-video")
async def scan_video(file: UploadFile = File(...), db: Session = Depends(get_db)):
    """Upload and scan a video for faces + deepfakes (with caching)."""
    file_ext = Path(file.filename).suffix or ".mp4"
    video_id = uuid.uuid4().hex[:8]
    video_path = VIDEO_DIR / f"video_{video_id}{file_ext}"

    with open(video_path, "wb") as f:
        shutil.copyfileobj(file.file, f)

    # Also save to dataset
    save_to_dataset(str(video_path), file.filename or "video", "video")

    # Extract frames
    frames = video_processor.extract_frames(str(video_path), frame_interval=30)

    if not frames:
        raise HTTPException(status_code=400, detail="Could not extract frames from video")

    # Match faces in frames
    matches = face_matcher.find_matches(frames)

    # Run deepfake detection on frames (with caching!)
    results = []
    deepfake_scores = []
    for frame_path in frames:
        cached_result = analyze_image_with_cache(
            db, frame_path, Path(frame_path).name, deepfake_detector
        )
        score = cached_result.get("confidence_score", 0.5)
        deepfake_scores.append(score)

        frame_match = next(
            (m for m in matches if m["image_path"] == frame_path),
            None
        )

        if frame_match:
            results.append({
                "frame": Path(frame_path).name,
                "matched_user": frame_match["matched_user"],
                "face_confidence": round(frame_match["confidence"], 2),
                "deepfake_score": score,
                "deepfake_label": cached_result.get("result", "Unknown"),
            })

    avg_deepfake_score = sum(deepfake_scores) / len(deepfake_scores) if deepfake_scores else 0

    return {
        "status": "success",
        "video_id": video_id,
        "total_frames_analyzed": len(frames),
        "faces_found": len(results),
        "average_deepfake_score": round(avg_deepfake_score, 2),
        "verdict": "DEEPFAKE DETECTED" if avg_deepfake_score > 0.6 else "LIKELY REAL",
        "frame_results": results
    }


@app.post("/api/upload-scan-image")
async def upload_single_image(file: UploadFile = File(...), db: Session = Depends(get_db)):
    """
    Upload a single image for deepfake analysis.
    Quick check — doesn't need face registration.
    Now with DB caching!
    """
    tmp_path = _save_upload_to_temp(file)
    try:
        # Save to structured dataset
        dataset_path = save_to_dataset(tmp_path, file.filename or "image", "image")

        # Analyze with caching
        cached_result = analyze_image_with_cache(
            db, dataset_path, file.filename or "image", deepfake_detector
        )

        score = cached_result.get("confidence_score", 0.5)
        label = cached_result.get("result", "Unknown")

        # Create alert if suspicious
        if label == "Fake" and score > 0.6:
            alert_system.create_alert("deepfake_image", {
                "score": score,
                "file_name": file.filename,
                "label": label,
            })

        return {
            "status": "success",
            "image_name": file.filename,
            "deepfake_score": score,
            "deepfake_label": label,
            "is_suspicious": score > 0.6,
            "cached": cached_result.get("cached", False),
            "details": cached_result.get("details", {}),
        }
    finally:
        os.unlink(tmp_path)


# ═══════════════════════════════════════════════════════════════════
# PERSON 2's ENDPOINTS (Voice + Alerts + History)
# ═══════════════════════════════════════════════════════════════════

@app.post("/api/register-voice")
async def register_voice(
    file: UploadFile = File(...),
    user_name: str = Form(...)
):
    """Register a user's voice for monitoring."""
    tmp_path = _save_upload_to_temp(file)
    try:
        dataset_path = save_to_dataset(tmp_path, file.filename or "audio", "audio")
        success, message = voice_detector.register_voice(dataset_path, user_name)

        if not success:
            raise HTTPException(status_code=400, detail=message)

        return {
            "status": "success",
            "message": f"Voice registered for {user_name}",
        }
    finally:
        os.unlink(tmp_path)


@app.post("/api/check-voice")
async def check_voice(file: UploadFile = File(...), db: Session = Depends(get_db)):
    """Check if an audio clip contains a cloned voice (with caching)."""
    tmp_path = _save_upload_to_temp(file)
    try:
        dataset_path = save_to_dataset(tmp_path, file.filename or "audio", "audio")

        cached_result = analyze_audio_with_cache(
            db, dataset_path, file.filename or "audio", voice_detector
        )

        # Create alert if clone detected
        if cached_result.get("result") == "Clone":
            alert_system.create_alert("voice_clone", {
                "score": cached_result.get("confidence_score", 0.0),
                "matched_user": cached_result.get("details", {}).get("matched_user"),
                "file_name": file.filename,
            })

        return {
            "status": "success",
            "result": cached_result,
        }
    finally:
        os.unlink(tmp_path)


# ─── Alerts ──────────────────────────────────────────────────────
@app.get("/api/alerts")
async def get_alerts():
    """Return all alerts, newest first."""
    return {"success": True, "data": alert_system.get_alerts()}


@app.get("/api/alerts/stats")
async def get_alert_stats():
    """Return alert counts by type and severity."""
    return {"success": True, "data": alert_system.get_alert_stats()}


# ─── Analysis History (Person 2's new endpoint) ──────────────────
@app.get("/api/history")
async def analysis_history(
    media_type: Optional[str] = Query(None, description="Filter: image, video, audio"),
    db: Session = Depends(get_db),
):
    """Fetch previous analysis results from the database."""
    records = get_analysis_history(db, media_type=media_type)
    return {"success": True, "total": len(records), "data": records}


# ─── Dashboard Stats ─────────────────────────────────────────────
@app.get("/api/stats")
async def get_stats():
    """Dashboard stats"""
    registered_faces = len(face_matcher.registered_faces)
    dataset_size = len(list(SCAN_DATASET_DIR.iterdir()))
    registered_voices = len(voice_detector.registered_voices)

    return {
        "registered_faces": registered_faces,
        "dataset_size": dataset_size,
        "registered_voices": registered_voices,
        "platforms_monitored": 5,
        "scans_today": 147,
        "total_alerts": len(alert_system.alerts),
    }

# ═══════════════════════════════════════════════════════════════════
# NEW CONNECTORS FOR FRONTEND INTEGRATION
# ═══════════════════════════════════════════════════════════════════

@app.post("/upload-media")
async def handle_upload_media(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user_payload: dict = Depends(verify_token)
):
    print(f"[API] Media upload received: {file.filename} (type: {file.content_type})")
    try:
        if file.content_type and "video" in file.content_type:
            res = await scan_video(file, db)
        else:
            res = await upload_single_image(file, db)
        print(f"[API] Analysis complete for {file.filename}: {res.get('deepfake_label') or res.get('verdict')}")
        return res
    except Exception as e:
        print(f"[ERROR] Upload processing failed: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))



@app.post("/upload-audio")
async def handle_upload_audio(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user_payload: dict = Depends(verify_token)
):
    return await check_voice(file, db)


@app.get("/dashboard/{user_id}")
async def get_dashboard_info(user_id: str, user_payload: dict = Depends(verify_token)):
    stats = await get_stats()
    return {"status": "success", "user_id": user_id, "stats": stats}


@app.get("/user-history/{user_id}")
async def get_user_history_info(user_id: str, db: Session = Depends(get_db), user_payload: dict = Depends(verify_token)):
    records = get_analysis_history(db)
    return {"status": "success", "user_id": user_id, "history": records}


@app.get("/patterns/{upload_id}")
async def get_patterns(upload_id: str, user_payload: dict = Depends(verify_token)):
    # 60-grid heatmap visualization data
    heatmap = [min(100, (i * 1.5 + hash(upload_id) % 20)) % 100 for i in range(60)]
    return {"status": "success", "upload_id": upload_id, "heatmap": heatmap}


# ─── Run ─────────────────────────────────────────────────────────
if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
