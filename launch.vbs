' Starts Odojo without a console window. Output goes to %TEMP%\odojo-launch.log.
Set sh = CreateObject("WScript.Shell")
dir = CreateObject("Scripting.FileSystemObject").GetParentFolderName(WScript.ScriptFullName)
sh.Run "cmd /c ""powershell -NoProfile -ExecutionPolicy Bypass -File """ & dir & "\start.ps1"" > ""%TEMP%\odojo-launch.log"" 2>&1""", 0, False
