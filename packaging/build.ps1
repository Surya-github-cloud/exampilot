# Run from the project root in PowerShell on Windows 10/11 with Python 3.12 installed.
param([string]$TesseractDir = "C:\Program Files\Tesseract-OCR")
$ErrorActionPreference = "Stop"

function Check { if ($LASTEXITCODE -ne 0) { throw "Step failed with exit code $LASTEXITCODE" } }

if (-not (Test-Path .venv-win)) { py -3.12 -m venv .venv-win; Check }
$python = ".\.venv-win\Scripts\python.exe"
& $python -m pip install -r requirements-dev.txt; Check
& $python -m pytest -q; Check

if (Test-Path (Join-Path $TesseractDir "tesseract.exe")) {
    $env:TESSERACT_DIR = $TesseractDir
    Write-Host "Bundling Tesseract from $TesseractDir"
} else {
    Remove-Item Env:TESSERACT_DIR -ErrorAction SilentlyContinue
    Write-Warning "Tesseract not found; the build will need it installed on the target PC."
}
& $python -m PyInstaller packaging\exampilot.spec --noconfirm; Check

$smoke = Start-Process .\dist\ExamPilot\ExamPilot.exe -ArgumentList "--smoke-test" -Wait -PassThru
if ($smoke.ExitCode -ne 0) { throw "Smoke test failed. See %APPDATA%\ExamPilot\exampilot.log" }
Write-Host "Built dist\ExamPilot\ExamPilot.exe (smoke test passed)"
