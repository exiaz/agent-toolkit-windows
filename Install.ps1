# Pass-through wrapper: .\Install.ps1 --dry-run  |  .\Install.ps1 --project D:\path --skills hallmark
$ErrorActionPreference = 'Stop'
$python = Get-Command python -ErrorAction Stop
& $python.Source -c 'import sys; assert sys.version_info >= (3, 12), "Python 3.12+ required"'
if ($LASTEXITCODE -ne 0) { throw 'Install Python 3.12+ first.' }
& $python.Source (Join-Path $PSScriptRoot 'install.py') @args
exit $LASTEXITCODE
