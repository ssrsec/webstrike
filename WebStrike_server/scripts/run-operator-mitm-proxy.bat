@echo off
REM 在仓库根目录执行 python -m operator_mitm_proxy
cd /d "%~dp0.."
python -m operator_mitm_proxy %*
