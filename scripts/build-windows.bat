@echo off
call "C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvars64.bat"
cd /d "C:\Users\maste\.config\freebuff-desktop\local-projects\9ee60234-c672-4ae8-b9af-0b3da0be999c\frontend"
tauri build
