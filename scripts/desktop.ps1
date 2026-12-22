$ErrorActionPreference = 'Stop'
$base = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
$python = (Resolve-Path -LiteralPath (Join-Path $base '.venv\Scripts\pythonw.exe')).Path
$launcher = (Resolve-Path -LiteralPath (Join-Path $base 'launcher.py')).Path
$desktop = [Environment]::GetFolderPath('DesktopDirectory')
$linkPath = Join-Path $desktop '职镜 CareerLens.lnk'
$shell = New-Object -ComObject WScript.Shell
$link = $shell.CreateShortcut($linkPath)
if ((Test-Path -LiteralPath $linkPath) -and $link.Arguments -notlike '*launcher.py*') {
    throw '存在同名的其他快捷方式，请先重命名。'
}
$link.TargetPath = $python
$link.Arguments = '"' + $launcher + '"'
$link.WorkingDirectory = $base
$link.Description = '打开职镜招聘大数据分析与智能求职平台'
$link.IconLocation = "$env:SystemRoot\System32\shell32.dll,22"
$link.Save()
$shell.CreateShortcut($linkPath) | Select-Object FullName,TargetPath,Arguments,WorkingDirectory
