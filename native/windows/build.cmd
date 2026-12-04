@echo off
setlocal
cd /d "%~dp0..\.."

where cl.exe >nul 2>&1
if errorlevel 1 (
    echo Run this script in an x64 Visual Studio Developer Command Prompt. 1>&2
    exit /b 1
)

cargo build --release --locked --offline
if errorlevel 1 exit /b 1

if not exist target\native-windows mkdir target\native-windows
rc.exe /nologo /fo target\native-windows\NepaliTip.res native\windows\NepaliTip.rc
if errorlevel 1 exit /b 1
cl.exe /nologo /std:c++17 /utf-8 /EHsc /O2 /LD /DUNICODE /D_UNICODE /D_WIN32_WINNT=0x0A00 ^
    /Fo:target\native-windows\NepaliTip.obj native\windows\NepaliTip.cpp ^
    target\native-windows\NepaliTip.res target\release\nepali_input.lib ^
    /link /DEF:native\windows\NepaliTip.def /OUT:target\native-windows\NepaliPhonetic.dll ^
    advapi32.lib bcrypt.lib dbghelp.lib gdi32.lib kernel32.lib ntdll.lib ole32.lib oleaut32.lib ^
    shell32.lib synchronization.lib user32.lib userenv.lib uuid.lib ws2_32.lib
if errorlevel 1 exit /b 1

python -c "import ctypes; from pathlib import Path; tip = ctypes.WinDLL(str(Path('target/native-windows/NepaliPhonetic.dll').resolve())); assert tip.DllCanUnloadNow() == 0; icon = ctypes.windll.user32.LoadIconW; icon.argtypes = (ctypes.c_void_p, ctypes.c_void_p); icon.restype = ctypes.c_void_p; assert icon(tip._handle, 101), 'Missing input-method icon'"
if errorlevel 1 exit /b 1
