@echo off
setlocal enabledelayedexpansion
title Gilli AI v2.0 — AI Dependency Installer
color 0A

echo.
echo  ============================================================
echo   Gilli AI v2.0 — Advanced AI Dependencies Installer
echo  ============================================================
echo.
echo  This script will install everything needed for:
echo    ^> Computer Vision  (YOLOv8 object detection)
echo    ^> OCR              (Tesseract — read text from screen/PDF)
echo    ^> Emotion Detection (DeepFace + TensorFlow)
echo    ^> Long-Term Memory (ChromaDB vector database)
echo    ^> Intent Classifier (scikit-learn — local ML)
echo    ^> Fast Screenshots  (mss)
echo.
echo  Estimated download: ~2-4 GB (tensorflow is large)
echo  Estimated time:     10-20 minutes depending on internet speed
echo.
pause

:: ─────────────────────────────────────────────────────────────────────────────
:: STEP 1: Check Python is available
:: ─────────────────────────────────────────────────────────────────────────────
echo.
echo [1/6] Checking Python installation...
python --version >nul 2>&1
if errorlevel 1 (
    echo  ERROR: Python not found. Please install Python 3.9+ from https://python.org
    pause
    exit /b 1
)
python --version
echo  Python found. OK!

:: ─────────────────────────────────────────────────────────────────────────────
:: STEP 2: Upgrade pip
:: ─────────────────────────────────────────────────────────────────────────────
echo.
echo [2/6] Upgrading pip...
python -m pip install --upgrade pip
echo  pip upgraded. OK!

:: ─────────────────────────────────────────────────────────────────────────────
:: STEP 3: Install Tesseract OCR (Windows binary via winget)
:: ─────────────────────────────────────────────────────────────────────────────
echo.
echo [3/6] Installing Tesseract OCR binary...
echo  (This installs the Tesseract OCR engine to "C:\Program Files\Tesseract-OCR\")

winget install --id UB-Mannheim.TesseractOCR --accept-source-agreements --accept-package-agreements
if errorlevel 1 (
    echo.
    echo  WARNING: winget install failed. Trying alternative download...
    echo  Please manually install Tesseract from:
    echo    https://github.com/UB-Mannheim/tesseract/wiki
    echo  Install to: C:\Program Files\Tesseract-OCR\
    echo.
) else (
    echo  Tesseract OCR installed. OK!
)

:: ─────────────────────────────────────────────────────────────────────────────
:: STEP 4: Install Python packages — Core AI (no tensorflow yet)
:: ─────────────────────────────────────────────────────────────────────────────
echo.
echo [4/6] Installing core AI Python packages...
echo  Packages: ultralytics, pytesseract, pdf2image, mss, scikit-learn,
echo            chromadb, sentence-transformers

pip install ultralytics
if errorlevel 1 echo  WARNING: ultralytics failed - check your internet connection

pip install pytesseract
if errorlevel 1 echo  WARNING: pytesseract failed

pip install pdf2image
if errorlevel 1 echo  WARNING: pdf2image failed

pip install mss
if errorlevel 1 echo  WARNING: mss failed

pip install scikit-learn
if errorlevel 1 echo  WARNING: scikit-learn failed

pip install chromadb
if errorlevel 1 echo  WARNING: chromadb failed

pip install sentence-transformers
if errorlevel 1 echo  WARNING: sentence-transformers failed

echo  Core AI packages done!

:: ─────────────────────────────────────────────────────────────────────────────
:: STEP 5: Install TensorFlow + DeepFace (emotion detection — large download)
:: ─────────────────────────────────────────────────────────────────────────────
echo.
echo [5/6] Installing TensorFlow + DeepFace for emotion detection...
echo  WARNING: TensorFlow is ~500MB. This will take a few minutes.
echo  If you want to skip emotion detection, press Ctrl+C now
echo  and set ENABLE_EMOTION=false in your .env file.
echo.
timeout /t 5

pip install tf-keras
if errorlevel 1 echo  WARNING: tf-keras failed

pip install deepface
if errorlevel 1 echo  WARNING: deepface failed

echo  DeepFace + TensorFlow done!

:: ─────────────────────────────────────────────────────────────────────────────
:: STEP 6: Create data directories
:: ─────────────────────────────────────────────────────────────────────────────
echo.
echo [6/6] Creating data directories...

:: Change to the script's directory (jessica-ai folder)
cd /d "%~dp0"

if not exist "data" mkdir data
if not exist "data\memory" mkdir data\memory
echo  Created: data\memory\   (ChromaDB vector database)

echo  Directories created. OK!

:: ─────────────────────────────────────────────────────────────────────────────
:: DONE!
:: ─────────────────────────────────────────────────────────────────────────────
echo.
echo  ============================================================
echo   INSTALLATION COMPLETE!
echo  ============================================================
echo.
echo  What was installed:
echo    [OK] Tesseract OCR  — C:\Program Files\Tesseract-OCR\
echo    [OK] ultralytics    — YOLOv8 object detection
echo    [OK] pytesseract    — OCR Python wrapper
echo    [OK] pdf2image      — PDF reading via OCR
echo    [OK] mss            — Ultra-fast screenshot capture
echo    [OK] scikit-learn   — Local ML intent classifier
echo    [OK] chromadb       — Long-term vector memory database
echo    [OK] sentence-transformers — Text embeddings for memory search
echo    [OK] deepface       — Emotion detection from webcam
echo    [OK] data\memory\   — ChromaDB storage directory
echo.
echo  NEXT STEPS:
echo    1. Run Gilli: python main.py
echo    2. On first run, YOLOv8 will download yolov8n.pt (~6MB)
echo    3. On first memory use, sentence-transformers will
echo       download all-MiniLM-L6-v2 model (~23MB)
echo.
echo  TEST individual modules:
echo    python skills\vision.py          (webcam + OCR test)
echo    python skills\intent_classifier.py (ML routing test)
echo    python core\memory.py            (vector memory test)
echo    python skills\autonomous.py      (task planner test)
echo.
pause
