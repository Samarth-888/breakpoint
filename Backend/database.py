"""
DeepGuard Database Module
SQLAlchemy ORM setup with SQLite for persistent analysis storage.
Designed to be easily swappable to PostgreSQL in production.
"""

import os
import json
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import create_engine, Column, Integer, String, Float, DateTime, Text
from sqlalchemy.orm import declarative_base, sessionmaker
from dotenv import load_dotenv

# Load .env from backend directory
env_path = Path(__file__).parent / ".env"
load_dotenv(dotenv_path=env_path)

# ------------------------------------------------------------------
# Database configuration
# ------------------------------------------------------------------
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./deepguard.db")

# Render/Heroku provide URLs starting with postgres:// which SQLAlchemy deprecated
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)

engine = create_engine(
    DATABASE_URL,
    # SQLite needs this, Postgres doesn't
    connect_args={"check_same_thread": False} if "sqlite" in DATABASE_URL else {},
    # Pool configuration for production
    pool_pre_ping=True,
    echo=False,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()


# ------------------------------------------------------------------
# ORM Model
# ------------------------------------------------------------------
class User(Base):
    """Stores user accounts for authentication."""
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    email = Column(String(255), unique=True, index=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    name = Column(String(255), nullable=False)
    profile_image = Column(String(500), nullable=True) # Path to registered face
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "email": self.email,
            "name": self.name,
            "profile_image": self.profile_image,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class MediaAnalysis(Base):
    """Stores results of every media analysis (images, videos, audio)."""

    __tablename__ = "media_analysis"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    file_name = Column(String(255), nullable=False)
    file_hash = Column(String(64), nullable=False, unique=True, index=True)
    media_type = Column(String(20), nullable=False)          # image, video, audio
    result = Column(String(20), nullable=False)               # Fake, Real, Unknown, Clone, etc.
    confidence_score = Column(Float, nullable=False, default=0.0)
    details_json = Column(Text, nullable=True)                # full result as JSON string
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    def to_dict(self) -> dict:
        """Serialize the record to a plain dictionary."""
        return {
            "id": self.id,
            "file_name": self.file_name,
            "file_hash": self.file_hash,
            "media_type": self.media_type,
            "result": self.result,
            "confidence_score": self.confidence_score,
            "details": json.loads(self.details_json) if self.details_json else {},
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


# ------------------------------------------------------------------
# Helper: DB session dependency (for FastAPI)
# ------------------------------------------------------------------
def get_db():
    """Yield a database session; close it when done."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ------------------------------------------------------------------
# Create tables on import
# ------------------------------------------------------------------
def init_db():
    """Create all tables if they don't exist."""
    Base.metadata.create_all(bind=engine)


# Auto-create on first import
init_db()
print("[OK] Database initialized (SQLite)")
