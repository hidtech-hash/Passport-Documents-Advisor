# Creates "PSK Intake" on the Desktop and a copy inside this folder. Run again if you ever move the folder.
$target = Join-Path $PSScriptRoot "start.bat"
$ws = New-Object -ComObject WScript.Shell
$places = @([Environment]::GetFolderPath("Desktop"), $PSScriptRoot)
foreach ($dir in $places) {
    $lnk = $ws.CreateShortcut((Join-Path $dir "PSK Intake.lnk"))
    $lnk.TargetPath = $target
    $lnk.WorkingDirectory = $PSScriptRoot
    $lnk.WindowStyle = 1
    $lnk.Description = "Passport intake desk (localhost:2910)"
    $lnk.Save()
    Write-Host "Shortcut created: $dir\PSK Intake.lnk"
}
Write-Host "Target: $target"
