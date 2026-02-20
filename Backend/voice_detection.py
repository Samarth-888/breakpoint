"""
DeepGuard — Voice Clone Detection Module
BACKEND PERSON 1's FILE (You)

Uses Resemblyzer to:
1. Register a user's voice (create voice embedding/fingerprint)
2. Compare a suspicious audio clip against registered voices
3. Detect potential voice cloning
"""

import numpy as np
import os
import json
from pathlib import Path


class VoiceDetector:
    def __init__(self):
        self.registered_voices = {}  # {user_name: embedding_as_list}
        self.encoder = None
        self._init_encoder()

    def _init_encoder(self):
        """Initialize the Resemblyzer voice encoder (lazy load)"""
        try:
            from resemblyzer import VoiceEncoder
            self.encoder = VoiceEncoder()
            print("[OK] Voice encoder initialized")
        except ImportError:
            print("[WARN] Resemblyzer not installed. Voice detection disabled.")
            print("   Install with: pip install resemblyzer")
        except Exception as e:
            print(f"[WARN] Voice encoder init failed: {e}")

    def register_voice(self, audio_path: str, user_name: str) -> tuple:
        """
        Register a user's voice for monitoring.
        
        Args:
            audio_path: Path to .wav audio file (10-30 seconds of speech)
            user_name: Name of the person
            
        Returns:
            (success: bool, message: str)
        """
        if self.encoder is None:
            return False, "Voice encoder not available. Install resemblyzer."

        try:
            from resemblyzer import preprocess_wav

            # Load and preprocess audio
            wav = preprocess_wav(audio_path)

            if len(wav) < 16000:  # Less than 1 second of audio
                return False, "Audio too short. Please provide at least 3 seconds of speech."

            # Create voice embedding (fingerprint)
            embedding = self.encoder.embed_utterance(wav)

            # Store as list for JSON serialization
            self.registered_voices[user_name] = embedding.tolist()

            return True, f"Voice registered for {user_name}"

        except Exception as e:
            return False, f"Error processing audio: {str(e)}"

    def compare_voice(self, audio_path: str) -> dict:
        """
        Compare an audio clip against all registered voices.
        
        Args:
            audio_path: Path to suspicious audio file
            
        Returns:
            dict with match results
        """
        if self.encoder is None:
            return {
                "error": "Voice encoder not available",
                "matches": []
            }

        if not self.registered_voices:
            return {
                "message": "No voices registered yet. Register a voice first.",
                "matches": []
            }

        try:
            from resemblyzer import preprocess_wav

            # Process the suspicious audio
            wav = preprocess_wav(audio_path)
            test_embedding = self.encoder.embed_utterance(wav)

            # Compare against all registered voices
            matches = []
            for user_name, stored_embedding_list in self.registered_voices.items():
                stored_embedding = np.array(stored_embedding_list)

                # Cosine similarity
                similarity = float(np.dot(test_embedding, stored_embedding) / (
                    np.linalg.norm(test_embedding) * np.linalg.norm(stored_embedding)
                ))

                is_clone = similarity > 0.75  # Threshold for suspicious similarity

                matches.append({
                    "matched_user": user_name,
                    "similarity": round(similarity, 4),
                    "is_clone": is_clone,
                    "verdict": "⚠️ POTENTIAL VOICE CLONE" if is_clone else "✅ Different voice"
                })

            # Sort by similarity (highest first)
            matches.sort(key=lambda x: x["similarity"], reverse=True)

            best_match = matches[0] if matches else None

            return {
                "status": "success",
                "best_match": best_match,
                "all_matches": matches,
                "is_suspicious": any(m["is_clone"] for m in matches)
            }

        except Exception as e:
            return {
                "error": f"Error analyzing audio: {str(e)}",
                "matches": []
            }
