@echo off
title Personal AI OS
cd /d "%~dp0"
echo Starting Personal AI OS...
echo Open http://localhost:8501 in your browser
streamlit run app.py --server.port 8501
pause
