$ErrorActionPreference = 'Stop'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root
$ModelDir = Join-Path $Root 'app\models'; New-Item -ItemType Directory -Force -Path $ModelDir | Out-Null
$Model = Join-Path $ModelDir 'qwen2.5-1.5b-instruct-q4_k_m.gguf'
if (!(Test-Path $Model) -or (Get-Item $Model).Length -lt 1000000000) {
  Invoke-WebRequest -Uri 'https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/resolve/main/qwen2.5-1.5b-instruct-q4_k_m.gguf' -OutFile $Model
}
if (!(Test-Path $Model) -or (Get-Item $Model).Length -lt 1000000000) { throw 'Model GGUF absent sau incomplet.' }
if (!(Get-Command py -ErrorAction SilentlyContinue)) { throw 'Python Launcher nu este disponibil în runner.' }
py -3.11 -m venv .venv
$Python = Join-Path $Root '.venv\Scripts\python.exe'
& $Python -m pip install --upgrade pip
& $Python -m pip install -r requirements-build.txt
& $Python -m PyInstaller --noconfirm --clean --onedir --noconsole --name DocChat_CNL_Pro --collect-all llama_cpp --collect-binaries llama_cpp --collect-all cryptography --add-data 'database;database' --add-data 'app\models;app\models' app\main.py
if ($LASTEXITCODE -ne 0) { throw 'PyInstaller a raportat o eroare.' }
$Dist = Join-Path $Root 'dist\DocChat_CNL_Pro'
$Zip = Join-Path $Root 'DocChat_CNL_Pro_Windows_Portable.zip'
if (!(Test-Path (Join-Path $Dist '_internal\base_library.zip'))) { throw 'Lipsește _internal\base_library.zip.' }
if (!(Test-Path (Join-Path $Dist '_internal\app\models\qwen2.5-1.5b-instruct-q4_k_m.gguf'))) { throw 'Modelul Qwen nu a fost inclus în pachet.' }
if (!(Test-Path (Join-Path $Dist '_internal\database\Medicina_V5.15_Pach-5.md'))) { throw 'Baza Medicina V5.15 nu a fost inclusă.' }
$ZipTest = & $Python -c "import zipfile,sys; z=zipfile.ZipFile(r'$($Dist)\_internal\base_library.zip'); n=z.namelist(); sys.exit(0 if any(x in n for x in ('encodings/__init__.py','encodings/__init__.pyc')) else 2)"
if ($LASTEXITCODE -ne 0) { throw 'base_library.zip nu conține encodings.' }
if (Test-Path $Zip) { Remove-Item $Zip -Force }
Compress-Archive -Path (Join-Path $Dist '*') -DestinationPath $Zip -CompressionLevel Optimal
Write-Host "Build verificat: $Zip"
