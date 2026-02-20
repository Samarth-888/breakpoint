"""
DeepGuard — Deepfake Detection Module
Uses HuggingFace Inference API for real AI-powered deepfake detection.

If the API token is missing or the API fails, falls back to demo mode
with random (but realistic) scores for testing.
"""

import random
import os
from pathlib import Path
from dotenv import load_dotenv

# Explicitly point to .env file next to this script
env_path = Path(__file__).parent / ".env"
load_dotenv(dotenv_path=env_path)


class DeepfakeDetector:
    def __init__(self):
        self.api_token = os.getenv("HF_API_TOKEN", "")
        
        # NEW HuggingFace Router API (the old api-inference endpoint is dead)
        self.model_id = "umm-maybe/AI-image-detector"
        self.api_url = f"https://router.huggingface.co/hf-inference/models/{self.model_id}"
        
        # Fallback: try the old endpoint too
        self.old_api_url = f"https://api-inference.huggingface.co/models/{self.model_id}"

        if self.api_token:
            print(f"[OK] Deepfake detector initialized with HuggingFace API")
            print(f"     Token: {self.api_token[:8]}...")
        else:
            print("[WARN] No HF_API_TOKEN found. Running in DEMO mode (random scores).")
            print("   Set HF_API_TOKEN in .env file for real detection.")

    def analyze_image(self, image_path: str) -> dict:
        """
        Analyze an image for deepfake detection.
        Returns: {"score": float 0-1, "label": "Real"/"Fake", "details": {...}}
        """
        if self.api_token:
            result = self._real_detection(image_path)
            # Only use real result if it actually came from the API
            if result.get("details", {}).get("source") != "demo_mode":
                return result
        
        return self._demo_detection(image_path)

    def _real_detection(self, image_path: str) -> dict:
        """Real detection using HuggingFace Inference API"""
        try:
            import requests

            headers = {
                "Authorization": f"Bearer {self.api_token}",
                "Content-Type": "application/octet-stream"
            }

            with open(image_path, "rb") as f:
                image_data = f.read()

            # Try the NEW Router API first
            response = None
            used_url = self.api_url
            
            try:
                response = requests.post(
                    self.api_url,
                    headers=headers,
                    data=image_data,
                    timeout=30
                )
                print(f"[API] Router API response: {response.status_code}")
            except Exception as e:
                print(f"[WARN] Router API failed: {e}")
            
            # If Router API fails, try the old endpoint
            if response is None or response.status_code in [403, 410, 404, 500]:
                if response:
                    print(f"[WARN] Router API returned {response.status_code}, trying old endpoint...")
                try:
                    response = requests.post(
                        self.old_api_url,
                        headers=headers,
                        data=image_data,
                        timeout=30
                    )
                    used_url = self.old_api_url
                    print(f"[API] Old API response: {response.status_code}")
                except Exception as e:
                    print(f"[WARN] Old API also failed: {e}")
                    return self._demo_detection(image_path)

            if response is None:
                print("[WARN] Both API endpoints failed (no response). Falling back to demo mode.")
                return self._demo_detection(image_path)

            if response.status_code == 200:
                results = response.json()
                print(f"[API] Raw result for {Path(image_path).name}: {results}")
                
                fake_score = 0.0
                real_score = 0.0
                label = "Real"
                
                # Robust parsing of HF classification output
                if isinstance(results, list):
                    items = results[0] if len(results) > 0 and isinstance(results[0], list) else results
                    
                    found_score = False
                    for item in items:
                        lbl = str(item.get("label", "")).lower()
                        score = float(item.get("score", 0.0))
                        
                        # AI / Fake labels
                        if any(x in lbl for x in ["artificial", "fake", "synthetic", "generated", "ai", "machine"]):
                            fake_score = max(fake_score, score)
                            found_score = True
                        # Human / Real labels
                        elif any(x in lbl for x in ["human", "real", "authentic", "natural", "original", "person", "real-life"]):
                            real_score = max(real_score, score)
                            if not found_score: 
                                fake_score = 1.0 - real_score
                                found_score = True

                    # Final heuristic: if we have both, and fake_score wasn't explicitly set by a 'fake' label
                    if real_score > 0 and fake_score == (1.0 - real_score):
                        # This is fine
                        pass
                    elif real_score > fake_score and found_score:
                        fake_score = 1.0 - real_score

                    if not found_score and len(items) > 0:
                        # Fallback: Use the score of the first item if it's the only one
                        lbl = str(items[0].get("label", "")).lower()
                        fake_score = items[0].get("score", 0.5)
                        print(f"[API] Fallback used label: {lbl}")

                # Thresholds: 
                # > 0.7: Fake
                # 0.3 - 0.7: Suspicious
                # < 0.3: Real
                if fake_score >= 0.7:
                    label = "Fake"
                elif fake_score >= 0.3:
                    label = "Suspicious"
                else:
                    label = "Real"

                return {
                    "score": round(fake_score, 4),
                    "label": label,
                    "details": {"source": "huggingface_api", "model": self.model_id, "url": used_url, "raw_labels": results}
                }
            
            elif response.status_code == 503:
                return {
                    "score": 0.5,
                    "label": "Loading",
                    "details": {"source": "huggingface_api", "error": "Model is loading, try again in 20 seconds"}
                }
            
            elif response.status_code == 403:
                print(f"[ERROR] 403 Forbidden - Token needs 'Make calls to Inference Providers' permission")
                print(f"        Go to huggingface.co/settings/tokens and enable that permission")
                return self._demo_detection(image_path)
            
            elif response.status_code == 410:
                print(f"[ERROR] 410 Gone - Model endpoint has been deprecated")
                return self._demo_detection(image_path)
            
            else:
                print(f"[WARN] Unexpected status {response.status_code}: {response.text[:200]}")
                return self._demo_detection(image_path)

        except Exception as e:
            print(f"[WARN] API call failed: {e}")
            return self._demo_detection(image_path)

    def _demo_detection(self, image_path: str) -> dict:
        """Demo mode — returns plausible random scores for testing"""
        score = random.choice([
            random.uniform(0.05, 0.25),  # 60% chance: clearly real
            random.uniform(0.05, 0.25),
            random.uniform(0.05, 0.25),
            random.uniform(0.40, 0.65),  # 20% chance: suspicious
            random.uniform(0.75, 0.95),  # 20% chance: likely fake
        ])

        label = "Fake" if score > 0.6 else ("Suspicious" if score > 0.4 else "Real")

        return {
            "score": round(score, 4),
            "label": label,
            "details": {"source": "demo_mode", "note": "API unavailable - using demo scores"}
        }
