"""
vision.py — Computer Vision, OCR, and Emotion Detection for Gilli AI
=====================================================================
Provides three capabilities in one module:

  1. OBJECT DETECTION  — "What do you see?" → YOLOv8 nano scans the webcam
                         and describes everything visible in plain English.

  2. OCR (Text Reading) — "Read my screen" or "Read this PDF" → Tesseract
                          extracts all text from screenshots or PDF files.

  3. EMOTION DETECTION — "How am I feeling?" → DeepFace reads your facial
                         expression from the webcam and tells you your mood.

All imports are LAZY — nothing loads until the feature is first used,
so startup time stays fast even if some packages aren't installed.

Setup (all done automatically by install_ai_deps.bat):
  pip install ultralytics pytesseract pdf2image mss deepface
  winget install UB-Mannheim.TesseractOCR
"""

from __future__ import annotations

import os
import time
import tempfile
from typing import Optional

from config.settings import ENABLE_VISION, ENABLE_EMOTION, TESSERACT_PATH

# ── Lazy globals ──────────────────────────────────────────────────────────────
_yolo_model = None   # YOLOv8 nano (loaded on first vision call)


def _get_yolo():
    """
    Load YOLOv8 nano on first use.
    The model file (yolov8n.pt, ~6 MB) is auto-downloaded if not cached.
    """
    global _yolo_model
    if _yolo_model is None:
        try:
            from ultralytics import YOLO
            # 'yolov8n.pt' = nano variant — fastest, runs great on CPU
            _yolo_model = YOLO("yolov8n.pt")
            print("[Vision] YOLOv8 nano model loaded.")
        except ImportError:
            print("[Vision] ultralytics not installed. Run install_ai_deps.bat")
        except Exception as e:
            print(f"[Vision] YOLO load error: {e}")
    return _yolo_model


def _configure_tesseract() -> None:
    """
    Tell pytesseract where the Tesseract binary lives on Windows.
    Only needed if Tesseract wasn't added to PATH during installation.
    """
    if TESSERACT_PATH and os.path.isfile(TESSERACT_PATH):
        try:
            import pytesseract
            pytesseract.pytesseract.tesseract_cmd = TESSERACT_PATH
        except ImportError:
            pass


# ─────────────────────────────────────────────────────────────────────────────
# 1. SCREEN CAPTURE
# ─────────────────────────────────────────────────────────────────────────────

def capture_screenshot(save_path: Optional[str] = None) -> Optional[str]:
    """
    Take a screenshot of the entire screen using mss (much faster than pyautogui).

    Args:
        save_path: Where to save the PNG. If None, uses a temp file.

    Returns:
        Absolute path to the saved PNG, or None on failure.
    """
    try:
        import mss
        import mss.tools

        if save_path is None:
            save_path = os.path.join(tempfile.gettempdir(), f"gilli_screen_{int(time.time() * 1000)}.png")

        with mss.mss() as sct:
            # monitors[0] = bounding box of ALL monitors combined
            monitor    = sct.monitors[0]
            screenshot = sct.grab(monitor)
            mss.tools.to_png(screenshot.rgb, screenshot.size, output=save_path)

        return save_path

    except ImportError:
        # mss not installed — fall back to pyautogui
        try:
            import pyautogui
            if save_path is None:
                save_path = os.path.join(tempfile.gettempdir(), f"gilli_screen_{int(time.time() * 1000)}.png")
            img = pyautogui.screenshot()
            img.save(save_path)
            return save_path
        except Exception as e:
            print(f"[Vision] Screenshot fallback error: {e}")
            return None
    except Exception as e:
        print(f"[Vision] Screenshot error: {e}")
        return None


def capture_webcam_frame(save_path: Optional[str] = None) -> Optional[str]:
    """
    Capture one frame from the default webcam (camera index 0).

    Args:
        save_path: Where to save the JPG frame.

    Returns:
        Absolute path to the saved frame, or None if webcam unavailable.
    """
    try:
        import cv2

        if save_path is None:
            save_path = os.path.join(tempfile.gettempdir(), f"gilli_cam_{int(time.time() * 1000)}.jpg")

        cap = cv2.VideoCapture(0)
        if not cap.isOpened():
            print("[Vision] No webcam found at index 0.")
            return None

        # Read 3 frames to let the camera auto-adjust exposure
        for _ in range(3):
            cap.read()

        ret, frame = cap.read()
        cap.release()

        if not ret or frame is None:
            return None

        cv2.imwrite(save_path, frame)
        return save_path

    except ImportError:
        print("[Vision] OpenCV not available. Run install_ai_deps.bat")
        return None
    except Exception as e:
        print(f"[Vision] Webcam error: {e}")
        return None


# ─────────────────────────────────────────────────────────────────────────────
# 2. OBJECT DETECTION
# ─────────────────────────────────────────────────────────────────────────────

def detect_objects_in_image(image_path: str, confidence: float = 0.40) -> list[dict]:
    """
    Run YOLOv8 object detection on any image file.

    Args:
        image_path: Path to a PNG/JPG image.
        confidence: Minimum detection threshold (0–1). Default 0.40 = 40%.

    Returns:
        List of dicts sorted by confidence:
        [{'label': 'person', 'confidence': 0.92, 'count': 2}, ...]
        Multiple detections of the same class are aggregated (count > 1).
    """
    model = _get_yolo()
    if model is None:
        return []

    try:
        # verbose=False silences the ultralytics progress output
        results = model(image_path, conf=confidence, verbose=False)

        # Aggregate detections by class label
        label_data: dict[str, dict] = {}
        for result in results:
            for box in result.boxes:
                label = result.names[int(box.cls)]
                conf  = float(box.conf)
                if label not in label_data:
                    label_data[label] = {"label": label, "confidence": conf, "count": 1}
                else:
                    label_data[label]["count"] += 1
                    # Keep the highest confidence seen for this label
                    label_data[label]["confidence"] = max(label_data[label]["confidence"], conf)

        return sorted(label_data.values(), key=lambda x: x["confidence"], reverse=True)

    except Exception as e:
        print(f"[Vision] Detection error: {e}")
        return []


def describe_webcam() -> str:
    """
    Capture a webcam frame, detect objects, return a natural-language description.
    Triggered by: "Gilli, what do you see?" or [SEECAM] tag.

    Returns:
        Human-friendly string like "I can see a person, a laptop, and a coffee cup."
    """
    if not ENABLE_VISION:
        return "Vision is disabled. Set ENABLE_VISION=true in your .env file."

    frame_path = capture_webcam_frame()
    if frame_path is None:
        return "I couldn't access your webcam. Make sure it's connected and not in use by another app."

    try:
        objects = detect_objects_in_image(frame_path)

        if not objects:
            return "I can see through the webcam, but couldn't identify any specific objects. The scene might be too dark or too close."

        # Build a natural sentence from detected objects (cap at 7 for speech brevity)
        parts = []
        for obj in objects[:7]:
            count = obj["count"]
            label = obj["label"]
            parts.append(f"{count} {label}{'s' if count > 1 else ''}" if count > 1 else f"a {label}")

        if len(parts) == 1:
            return f"I can see {parts[0]}."
        elif len(parts) == 2:
            return f"I can see {parts[0]} and {parts[1]}."
        else:
            return f"I can see {', '.join(parts[:-1])}, and {parts[-1]}."

    except Exception as e:
        return f"Something went wrong with the camera: {e}"
    finally:
        _cleanup(frame_path)


def analyze_screenshot() -> str:
    """
    Screenshot the screen, detect visible elements, return a description.
    Triggered by: "Gilli, what's on my screen?" (visual, not text-based).
    """
    screen_path = capture_screenshot()
    if screen_path is None:
        return "I couldn't take a screenshot."

    try:
        objects = detect_objects_in_image(screen_path)
        if not objects:
            return "I took a screenshot but couldn't identify specific visual elements. Try asking me to read the text on screen instead."

        parts = [
            f"{o['label']}×{o['count']}" if o["count"] > 1 else o["label"]
            for o in objects[:6]
        ]
        return f"I can see on your screen: {', '.join(parts)}."
    except Exception as e:
        return f"Screen analysis failed: {e}"
    finally:
        _cleanup(screen_path)


# ─────────────────────────────────────────────────────────────────────────────
# 3. OCR (TEXT EXTRACTION)
# ─────────────────────────────────────────────────────────────────────────────

def _run_tesseract(image_path: str) -> str:
    """
    Run Tesseract OCR on a single image file.
    --psm 6 = Assume uniform block of text (best for screenshots).
    """
    try:
        import pytesseract
        from PIL import Image
        _configure_tesseract()
        img  = Image.open(image_path)
        text = pytesseract.image_to_string(img, config="--psm 6")
        return text.strip()
    except ImportError:
        return "OCR requires pytesseract and Tesseract. Run install_ai_deps.bat."
    except Exception as e:
        return f"OCR failed: {e}"


def ocr_screenshot() -> str:
    """
    Take a screenshot and extract all visible text using Tesseract OCR.
    Triggered by: "Gilli, read my screen" or [OCR:screenshot] tag.

    Returns:
        The extracted text as a string, or an error message.
    """
    screen_path = capture_screenshot()
    if screen_path is None:
        return "Couldn't capture the screen for OCR."

    try:
        text = _run_tesseract(screen_path)
        return text if text else "I took a screenshot but couldn't find readable text on it."
    finally:
        _cleanup(screen_path)


def ocr_image(image_path: str) -> str:
    """
    Extract text from any image file (PNG, JPG, BMP, etc.).

    Args:
        image_path: Full path to the image file.

    Returns:
        Extracted text or error message.
    """
    if not os.path.isfile(image_path):
        return f"Image not found: {image_path}"
    return _run_tesseract(image_path)


def ocr_pdf(pdf_path: str, max_pages: int = 5) -> str:
    """
    Extract text from a PDF by converting each page to an image first,
    then running Tesseract OCR on each page.

    Args:
        pdf_path:  Full path to the PDF file.
        max_pages: How many pages to read (default 5, to keep it fast).

    Returns:
        Extracted text from all pages, or error message.
    """
    if not os.path.isfile(pdf_path):
        return f"PDF not found: {pdf_path}"

    try:
        from pdf2image import convert_from_path
        import pytesseract
        _configure_tesseract()

        # Convert PDF pages to PIL images (dpi=200 = good quality + speed balance)
        pages    = convert_from_path(pdf_path, first_page=1, last_page=max_pages, dpi=200)
        all_text = []

        for i, page in enumerate(pages, 1):
            text = pytesseract.image_to_string(page, config="--psm 6").strip()
            if text:
                all_text.append(f"[Page {i}]\n{text}")

        if not all_text:
            return "No readable text found in the PDF. It may be scanned images without OCR."

        return "\n\n".join(all_text)

    except ImportError:
        return "PDF reading requires pdf2image. Run install_ai_deps.bat."
    except Exception as e:
        return f"PDF reading failed: {e}"


# ─────────────────────────────────────────────────────────────────────────────
# 4. EMOTION DETECTION
# ─────────────────────────────────────────────────────────────────────────────

def detect_emotion() -> str:
    """
    Capture a webcam frame and detect the user's facial emotion using DeepFace.
    Triggered by: "Gilli, how am I feeling?" or [EMOTION] tag.

    DeepFace analyzes the face and returns probabilities for 7 emotions:
    happy, sad, angry, fear, surprise, disgust, neutral.

    Returns:
        Natural-language description of detected emotion.
    """
    if not ENABLE_EMOTION:
        return "Emotion detection is disabled. Set ENABLE_EMOTION=true in .env."

    if not ENABLE_VISION:
        return "Vision features are disabled. Set ENABLE_VISION=true in .env."

    frame_path = capture_webcam_frame()
    if frame_path is None:
        return "I couldn't access the webcam to read your expression."

    try:
        from deepface import DeepFace

        # enforce_detection=False means it won't crash if no face is detected
        # silent=True suppresses DeepFace's progress output
        result = DeepFace.analyze(
            img_path         = frame_path,
            actions          = ["emotion"],
            enforce_detection = False,
            silent           = True
        )

        # DeepFace returns a list when multiple faces are found
        if isinstance(result, list):
            result = result[0]

        dominant_emotion = result.get("dominant_emotion", "neutral")
        emotion_scores   = result.get("emotion", {})

        # Map detected emotion to a warm, conversational response
        emotion_responses = {
            "happy":    "You look happy! That's great to see.",
            "sad":      "You seem a little sad. Is everything alright?",
            "angry":    "You look a bit frustrated right now. Want to talk about it?",
            "fear":     "You look a little anxious. Take a deep breath.",
            "surprise": "You look surprised! What happened?",
            "disgust":  "You look a bit uncomfortable. What's wrong?",
            "neutral":  "You look calm and composed right now.",
        }

        response = emotion_responses.get(dominant_emotion, f"Your expression looks {dominant_emotion}.")

        # Mention secondary emotion if it has >20% presence
        if emotion_scores:
            sorted_emotions = sorted(emotion_scores.items(), key=lambda x: x[1], reverse=True)
            if len(sorted_emotions) > 1:
                second_emotion, second_value = sorted_emotions[1]
                if second_value > 20 and second_emotion != dominant_emotion:
                    response += f" There's also a hint of {second_emotion} there."

        return response

    except ImportError:
        return "Emotion detection needs DeepFace. Run install_ai_deps.bat to install it."
    except Exception as e:
        return f"Couldn't analyze your expression: {e}"
    finally:
        _cleanup(frame_path)


# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────

def _cleanup(path: Optional[str]) -> None:
    """Delete a temporary file silently."""
    try:
        if path and os.path.exists(path):
            os.remove(path)
    except Exception:
        pass


# ── Quick self-test ───────────────────────────────────────────────────────────
if __name__ == "__main__":
    print("=== Vision Module Self-Test ===\n")

    print("1. Capturing screenshot...")
    path = capture_screenshot()
    if path:
        print(f"   Saved to: {path}")

        print("\n2. Running OCR on screenshot...")
        text = ocr_screenshot()
        preview = text[:300].replace("\n", " ")
        print(f"   OCR result: {preview}{'...' if len(text) > 300 else ''}")

        print("\n3. Running object detection on screenshot...")
        objects = detect_objects_in_image(path)
        if objects:
            for obj in objects[:5]:
                print(f"   {obj['label']:20s} x{obj['count']}  ({obj['confidence']:.0%})")
        else:
            print("   No objects detected.")
    else:
        print("   Screenshot failed.")

    print("\n4. Testing webcam...")
    cam_path = capture_webcam_frame()
    if cam_path:
        print(f"   Webcam frame saved: {cam_path}")
        objs = detect_objects_in_image(cam_path)
        print(f"   Detected: {[o['label'] for o in objs]}")
        _cleanup(cam_path)
    else:
        print("   No webcam available.")
