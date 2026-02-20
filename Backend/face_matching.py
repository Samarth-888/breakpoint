"""
DeepGuard — Face Matching Module (No-GPU, No-Compile Version)
BACKEND PERSON 1's FILE

Uses OpenCV's built-in face detection (Haar Cascades) + 
histogram comparison for face matching.
No dlib, no TensorFlow, no compilation needed.

Works on any Windows laptop out of the box.
"""

import cv2
import numpy as np
import os
import json
from pathlib import Path


class FaceMatcher:
    def __init__(self, registered_dir: str):
        self.registered_dir = registered_dir
        self.registered_faces = {}  # {user_name: [face_data, ...]}
        self.data_file = os.path.join(registered_dir, "face_data.json")
        
        # Use OpenCV's built-in face detector (no installation needed)
        self.face_cascade = cv2.CascadeClassifier(
            cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
        )
        
        self._load_data()

    def _load_data(self):
        """Load previously saved face data"""
        if os.path.exists(self.data_file):
            try:
                with open(self.data_file, "r") as f:
                    data = json.load(f)
                self.registered_faces = data
                print(f"[OK] Loaded {len(self.registered_faces)} registered faces")
            except Exception as e:
                print(f"[WARN] Could not load face data: {e}")
                self.registered_faces = {}

    def _save_data(self):
        """Save face data to file"""
        # Save metadata (image paths), not actual embeddings
        with open(self.data_file, "w") as f:
            json.dump(self.registered_faces, f, indent=2)

    def _detect_face(self, image_path: str):
        """Detect a face in an image and return the cropped face region"""
        img = cv2.imread(image_path)
        if img is None:
            return None, None
        
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        faces = self.face_cascade.detectMultiScale(
            gray, scaleFactor=1.1, minNeighbors=5, minSize=(60, 60)
        )
        
        if len(faces) == 0:
            return None, img
        
        # Get the largest face
        largest = max(faces, key=lambda f: f[2] * f[3])
        x, y, w, h = largest
        face_crop = img[y:y+h, x:x+w]
        
        return face_crop, img

    def _compute_face_features(self, face_crop):
        """
        Compute a simple feature vector from a face crop.
        Uses color histogram + LBP-like texture features.
        Not as good as deep learning but works for demo!
        """
        if face_crop is None:
            return None
        
        # Resize to standard size
        face_resized = cv2.resize(face_crop, (128, 128))
        
        # HSV color histogram (captures skin tone, lighting)
        hsv = cv2.cvtColor(face_resized, cv2.COLOR_BGR2HSV)
        hist_h = cv2.calcHist([hsv], [0], None, [32], [0, 180])
        hist_s = cv2.calcHist([hsv], [1], None, [32], [0, 256])
        hist_v = cv2.calcHist([hsv], [2], None, [32], [0, 256])
        
        # Normalize
        cv2.normalize(hist_h, hist_h)
        cv2.normalize(hist_s, hist_s)
        cv2.normalize(hist_v, hist_v)
        
        # Gray histogram for texture
        gray = cv2.cvtColor(face_resized, cv2.COLOR_BGR2GRAY)
        hist_gray = cv2.calcHist([gray], [0], None, [64], [0, 256])
        cv2.normalize(hist_gray, hist_gray)
        
        # Combine into feature vector
        features = np.concatenate([
            hist_h.flatten(), 
            hist_s.flatten(), 
            hist_v.flatten(), 
            hist_gray.flatten()
        ])
        
        return features.tolist()

    def register_face(self, image_path: str, user_name: str) -> tuple:
        """
        Register a face for monitoring.
        """
        try:
            face_crop, img = self._detect_face(image_path)
            
            if face_crop is None:
                return False, "No face detected in the image. Please upload a clear photo of your face."
            
            # Compute features
            features = self._compute_face_features(face_crop)
            
            if features is None:
                return False, "Could not process face features."
            
            # Store
            if user_name not in self.registered_faces:
                self.registered_faces[user_name] = []
            
            self.registered_faces[user_name].append({
                "image_path": image_path,
                "features": features
            })
            
            self._save_data()
            return True, f"Face registered successfully for {user_name}"
            
        except Exception as e:
            return False, f"Error processing image: {str(e)}"

    def _compare_features(self, features1: list, features2: list) -> float:
        """Compare two feature vectors using correlation"""
        f1 = np.array(features1, dtype=np.float32)
        f2 = np.array(features2, dtype=np.float32)
        
        # Use correlation method (returns -1 to 1, 1 = perfect match)
        correlation = cv2.compareHist(
            f1.reshape(-1, 1), 
            f2.reshape(-1, 1), 
            cv2.HISTCMP_CORREL
        )
        
        # Convert to 0-1 confidence score
        confidence = max(0, (correlation + 1) / 2)
        return confidence

    def find_matches(self, image_paths: list, threshold: float = 0.75) -> list:
        """
        Scan a list of images and find any that contain registered faces.
        """
        if not self.registered_faces:
            return []
        
        matches = []
        
        for img_path in image_paths:
            try:
                face_crop, img = self._detect_face(img_path)
                
                if face_crop is None:
                    continue
                
                # Compute features for this face
                test_features = self._compute_face_features(face_crop)
                if test_features is None:
                    continue
                
                # Compare against all registered faces
                best_match = None
                best_confidence = 0
                
                for user_name, face_data_list in self.registered_faces.items():
                    for face_data in face_data_list:
                        confidence = self._compare_features(
                            test_features, 
                            face_data["features"]
                        )
                        
                        if confidence > best_confidence:
                            best_confidence = confidence
                            best_match = user_name
                
                if best_match and best_confidence > threshold:
                    matches.append({
                        "image_path": img_path,
                        "matched_user": best_match,
                        "confidence": float(best_confidence)
                    })
                    
            except Exception as e:
                print(f"[WARN] Error processing {img_path}: {e}")
                continue
        
        return matches

    def get_registered_users(self) -> list:
        """Get list of registered user names"""
        return list(self.registered_faces.keys())
