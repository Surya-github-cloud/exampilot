# ExamPilot AI

Windows 10/11 desktop assistant for placement prep, coding practice, MCQs and mock tests, and
assessments where AI help is allowed. Do not use it where rules forbid AI assistance.

Python 3.12, PySide6, Google Gemini, Tesseract OCR, OpenCV, Pillow, SQLite, PyInstaller.

## Run from source (Windows)
1. Install Python 3.12 and Tesseract OCR (https://github.com/UB-Mannheim/tesseract/wiki).
2. In PowerShell from this folder:
   ```
   py -3.12 -m venv .venv
   .venv\Scripts\python -m pip install -r requirements.txt
   .venv\Scripts\python main.py
   ```
3. Menu > Settings > Gemini: paste your API key (stored in Windows Credential Manager, never in
   files). The key can also come from the `GEMINI_API_KEY` environment variable.
   Default model: `gemini-3.8-flash` (changeable in Settings).

## Use
Open, paste (Win+Shift+S, then Paste screenshot) or drag in an image; edit the extracted text;
press Ask Gemini (Ctrl+Enter). Practice mode shows a hint first. Shortcuts, history and the
global show-window hotkey (Ctrl+Alt+E) are configurable in Settings.

## Test
```
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python -m pytest -q
```

## Build the .exe
```
powershell -ExecutionPolicy Bypass -File packaging\build.ps1
```
Output: `dist\ExamPilot\ExamPilot.exe` and `ExamPilotCaptureLab.exe`. Tesseract is bundled if
found in `C:\Program Files\Tesseract-OCR`. A GitHub Actions workflow does the same build.

## Capture Compatibility Lab
Separate program (`python -m capture_lab`); see `docs/CAPTURE_LAB.md`. The assistant itself never
changes its display affinity.

## Data
Settings, history and logs are in `%APPDATA%\ExamPilot`. Question text goes to Gemini only when
you ask; images are read locally.
