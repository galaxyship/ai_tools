$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ProjectRoot

python -m pip install -r requirements.txt
python -m pip install -r requirements-build.txt

python -m PyInstaller `
    --noconfirm `
    --clean `
    --windowed `
    --name PDFDrawingEditor `
    --exclude-module pandas `
    --exclude-module numpy `
    --exclude-module PIL `
    --exclude-module openpyxl `
    --exclude-module lxml `
    main.py

Write-Host ""
Write-Host "Build complete: dist\PDFDrawingEditor\PDFDrawingEditor.exe"
