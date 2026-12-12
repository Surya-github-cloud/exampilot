# PyInstaller spec: builds the assistant and the separate capture lab into dist/ExamPilot.
# Set TESSERACT_DIR to a Tesseract install folder to bundle OCR with the app.
import os
from pathlib import Path

from PyInstaller.utils.hooks import copy_metadata

root = Path(SPECPATH).parent
datas = copy_metadata("keyring")
tesseract = os.environ.get("TESSERACT_DIR")
if tesseract:
    if not (Path(tesseract) / "tesseract.exe").is_file():
        raise SystemExit(f"TESSERACT_DIR has no tesseract.exe: {tesseract}")
    # Only what OCR needs at run time; the installer also ships training tools and docs.
    folder = Path(tesseract)
    datas.append((str(folder / "tesseract.exe"), "tesseract"))
    datas += [(str(dll), "tesseract") for dll in folder.glob("*.dll")]
    data = folder / "tessdata"
    datas += [(str(f), "tesseract/tessdata") for f in data.glob("*.traineddata")]
    datas += [(str(data / "configs"), "tesseract/tessdata/configs"),
              (str(data / "tessconfigs"), "tesseract/tessdata/tessconfigs")]
    datas += [(str(f), "tesseract") for f in (folder / "doc").glob("LICENSE*")]

excludes = ["tkinter", "pytest", "PySide6.QtWebEngineCore", "PySide6.QtQml", "PySide6.QtQuick"]


def build(script, name, extra_data, hidden):
    analysis = Analysis([str(root / script)], pathex=[str(root)], datas=extra_data,
                        hiddenimports=hidden, excludes=excludes)
    exe = EXE(PYZ(analysis.pure), analysis.scripts, [], exclude_binaries=True, name=name,
              console=False, upx=False)
    return exe, analysis


app_exe, app = build("main.py", "ExamPilot", datas, ["keyring.backends.Windows"])
lab_exe, lab = build("capture_lab/__main__.py", "ExamPilotCaptureLab", [], [])
COLLECT(app_exe, app.binaries, app.datas, lab_exe, lab.binaries, lab.datas,
        name="ExamPilot", upx=False)
