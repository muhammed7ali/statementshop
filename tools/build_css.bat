@echo off
REM Rebuilds static\css\app.css. Download tailwindcss-windows-x64.exe from
REM https://github.com/tailwindlabs/tailwindcss/releases/tag/v3.4.17 and save as tools\tailwindcss.exe
cd /d "%~dp0\.."
tools\tailwindcss.exe -c tailwind.config.js -i static\src\input.css -o static\css\app.css --minify
