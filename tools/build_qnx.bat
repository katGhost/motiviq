@echo off
REM Build the QNX binaries from a Windows cmd window.   UNVERIFIED on a real SDP install: confirm with `qcc -V` first.
REM   1) run  C:\Users\Me\qnx800\qnxsdp-env.bat   (puts qcc on PATH)
REM   2) tools\build_qnx.bat [x86_64|aarch64le]
set ARCH=%1
if "%ARCH%"=="" set ARCH=x86_64
set OUT=build\%ARCH%
if not exist %OUT% mkdir %OUT%
set CF=-Vgcc_nto%ARCH% -Wall -Wextra -O2 -Iqnx\include -Icore\include
qcc %CF% -o %OUT%\sensord  qnx\src\sensord.c  -lm || goto :err
qcc %CF% -o %OUT%\monitord qnx\src\monitord.c core\src\dw_engine.c -lm || goto :err
qcc %CF% -o %OUT%\loadgen  qnx\src\loadgen.c  -lm || goto :err
echo Built into %OUT%
echo Deploy (OpenSSH ships with Windows 10):
echo   (uses the qnx-dw alias from your .ssh\config, which carries the cipher/MAC options)
echo   scp %OUT%\sensord %OUT%\monitord %OUT%\loadgen qnx\gateway\gateway.py qnx\scripts\run_demo.sh qnx\scripts\collect_evidence.sh qnx-dw:/data/motiviq/
echo   ssh qnx-dw "chmod +x /data/motiviq/*; /data/motiviq/run_demo.sh"
exit /b 0
:err
echo Build failed. Run  qcc -V  to list valid variants and adjust CF above.
exit /b 1
