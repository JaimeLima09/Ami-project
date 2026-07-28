@echo off
echo ===================================================
echo   Iniciando A.M.I. Host Sidecar (Capa de Control)
echo ===================================================
cd host_sidecar
echo.
echo [1] Instalando dependencias requeridas...
call npm install
echo.
echo [2] Levantando el servidor local en el puerto 5000...
node index.js
pause
