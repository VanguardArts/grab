# Build a Windows .exe with PyInstaller. Run from PowerShell on Windows.
$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)

python -m pip install --upgrade pip pyinstaller pyside6
pyinstaller --noconfirm --onefile --windowed --name grab app.py

if (Test-Path "dist\grab.exe") {
    Write-Host "Built dist\grab.exe"
} else {
    throw "Build failed: dist\grab.exe not produced"
}
