@echo off
rem Mistery from source on Windows: builds the engine in MSYS2 (once) and starts the app.
rem Needs MSYS2 (https://www.msys2.org) in C:\msys64 and Python 3 for Windows with tkinter (python.org).
rem See INSTALL.txt.
cd /d "%~dp0"
if not exist build-win\mistral-cv\mistral-cv.exe (
  C:\msys64\usr\bin\bash.exe -lc "pacman -S --needed --noconfirm mingw-w64-ucrt-x86_64-gcc mingw-w64-ucrt-x86_64-cmake mingw-w64-ucrt-x86_64-ninja mingw-w64-ucrt-x86_64-xz mingw-w64-ucrt-x86_64-python"
  C:\msys64\usr\bin\env.exe MSYSTEM=UCRT64 CHERE_INVOKING=1 C:\msys64\usr\bin\bash.exe -lc "cmake -G Ninja -S . -B build-win -DCMAKE_BUILD_TYPE=Release && ninja -C build-win"
)
if not exist build-win\mistral-cv\mistral-cv.exe (
  echo Engine build failed, see the messages above.
  pause
  exit /b 1
)
rem mistral-cv.exe needs the MSYS2 UCRT64 runtime DLLs
set PATH=C:\msys64\ucrt64\bin;%PATH%
start "" pyw -3 "%~dp0rbf2src\gui.py"
