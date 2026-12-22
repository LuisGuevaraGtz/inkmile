@echo off
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0" || exit /b 1
set "UV_NO_CONFIG=1"
set "UV_PYTHON_INSTALL_DIR=%LOCALAPPDATA%\InkMileRuntime\python"
set "VENV=%LOCALAPPDATA%\InkMileRuntime\ENVKEY"
rem Keep the lock beside the venv. Only the open handle denotes ownership.
powershell.exe -NoProfile -NonInteractive -Command ^
  "$ErrorActionPreference = 'Stop';" ^
  "$v = $env:VENV; [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($v));" ^
  "$deadline = [DateTime]::UtcNow.AddMinutes(15);" ^
  "while ($true) {" ^
  "  try { $lock = [IO.File]::Open($v + '.lock', 'OpenOrCreate', 'ReadWrite', [IO.FileShare]::None); break }" ^
  "  catch [IO.IOException] {" ^
  "    if (($_.Exception.GetBaseException().HResult -band 65535) -ne 32 -or [DateTime]::UtcNow -ge $deadline) { throw };" ^
  "    Start-Sleep -Milliseconds 500" ^
  "  }" ^
  "}; try {" ^
  "  $ready = Join-Path $v '.ready'; $py = Join-Path $v 'Scripts\python.exe'; $gui = Join-Path $v 'Scripts\pythonw.exe';" ^
  "  if (![IO.File]::Exists($ready) -or ![IO.File]::Exists($py) -or ![IO.File]::Exists($gui)) {" ^
  "    if ([IO.File]::Exists($ready)) { Remove-Item -LiteralPath $ready -Force };" ^
  "    Write-Host 'InkMile - Downloading Python and audio tools from GitHub and PyPI (~400 MB).';" ^
  "    Write-Host 'Descargando componentes. No cierres esta ventana.';" ^
  "    .\uv.exe venv --allow-existing --managed-python --python 3.11.16 $v;" ^
  "    if ($LASTEXITCODE -ne 0) { throw 'venv failed' };" ^
  "    .\uv.exe pip sync --python $py --only-binary=:all: --require-hashes .\online.lock;" ^
  "    if ($LASTEXITCODE -ne 0) { throw 'sync failed' };" ^
  "    if (![IO.File]::Exists($py) -or ![IO.File]::Exists($gui)) { throw 'Missing Python executable' };" ^
  "    [IO.File]::WriteAllText($ready, '')" ^
  "  }" ^
  "} finally { $lock.Dispose() }"
if errorlevel 1 goto failed
if not exist "%~dp0start.py" goto failed
if "%~1"=="--smoke" goto smoke
start "" "%VENV%\Scripts\pythonw.exe" -IB "%~dp0start.py" || goto failed
exit /b 0
:smoke
"%VENV%\Scripts\python.exe" -IB "%~dp0start.py" --smoke
exit /b %errorlevel%
:failed
echo Setup or launch failed. Please try again. / No se pudo iniciar. Intenta otra vez.
if not "%~1"=="--smoke" pause
exit /b 1
