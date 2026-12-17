# Builds the desktop app into <project>\dist\Robot Arm and puts a shortcut on the Windows desktop.
#   .\arm\software\app\build_app.ps1               build and add the shortcut
#   .\arm\software\app\build_app.ps1 -NoShortcut   build only
# Run it again after a change to the dimensions, masses or program: the app carries its own copy of them.
param([switch]$NoShortcut)
$ErrorActionPreference = "Stop"
$root = (Resolve-Path "$PSScriptRoot\..\..\..").Path
$py = "$root\.venv\Scripts\python.exe"
if (-not (Test-Path $py)) { $py = "python" }
& $py "$PSScriptRoot\make_icon.py"
if ($LASTEXITCODE) { throw "The icon could not be made." }
$ErrorActionPreference = "Continue"          # PyInstaller logs to stderr, which PowerShell 5.1 can take for an error
& $py -m PyInstaller --noconfirm --log-level WARN --distpath "$root\dist" --workpath "$root\build" "$PSScriptRoot\robot_arm.spec"
$code = $LASTEXITCODE; $ErrorActionPreference = "Stop"
if ($code) { throw "The build failed. Is PyInstaller installed (pip install pyinstaller), and is the app closed?" }
$exe = "$root\dist\Robot Arm\Robot Arm.exe"
Write-Output "Built $exe"
if (-not $NoShortcut) {
    $lnk = Join-Path ([Environment]::GetFolderPath("Desktop")) "Robot Arm.lnk"
    $s = (New-Object -ComObject WScript.Shell).CreateShortcut($lnk)
    $s.TargetPath = $exe; $s.WorkingDirectory = Split-Path $exe; $s.IconLocation = "$exe,0"; $s.Description = "Robot arm control program (simulation)"
    $s.Save()
    Write-Output "Shortcut: $lnk"
}
