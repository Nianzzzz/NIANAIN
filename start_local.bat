@echo off
chcp 65001
cls
echo ==========================================
echo    NIANAIN RAG 系统启动脚本
echo ==========================================
echo.

REM 检查 Python
python --version >nul 2>&1
if errorlevel 1 (
    echo [错误] 未找到 Python，请确保 Python 已安装并添加到 PATH
    exit /b 1
)

REM 检查并安装依赖
echo [1/3] 检查依赖...
pip show fastapi >nul 2>&1
if errorlevel 1 (
    echo 正在安装依赖...
    pip install -r requirements.txt
)

REM 检查 .env 文件
if not exist .env (
    echo [警告] 未找到 .env 文件，使用 .env.example
    copy .env.example .env
)

REM 启动后端
echo [2/3] 启动后端服务...
echo.
start "NIANAIN Backend" cmd /k "python main.py"

REM 等待后端启动
timeout /t 3 /nobreak >nul

REM 检查后端是否启动成功
curl -s http://localhost:8001/api/v1/health >nul 2>&1
if errorlevel 1 (
    echo [警告] 后端启动中，请稍后访问 http://localhost:8001
) else (
    echo [3/3] 后端服务已启动！
    echo.
    echo 访问地址：
    echo   - API 文档: http://localhost:8001/docs
    echo   - 健康检查: http://localhost:8001/api/v1/health
)

echo.
echo ==========================================
echo 按任意键启动前端...
echo ==========================================
pause >nul

REM 启动前端
cd frontend
if exist package.json (
    start "NIANAIN Frontend" cmd /k "npm run dev"
    echo 前端服务启动中...
    echo 访问地址: http://localhost:5174
) else (
    echo [警告] 未找到前端项目
)

cd ..
echo.
echo 所有服务已启动！
pause
