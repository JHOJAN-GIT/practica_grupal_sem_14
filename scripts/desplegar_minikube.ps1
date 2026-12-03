$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")
python scripts/desplegar_minikube.py @args
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
