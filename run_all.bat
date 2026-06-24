@echo off
echo ============================================================
echo   MADE-IN-CHINA.COM CRAWLER + EDA PIPELINE
echo ============================================================
echo.

echo [1/4] Installing requirements...
python -m pip install -r requirements.txt
if %ERRORLEVEL% NEQ 0 (
    echo Failed to install requirements.
    exit /b %ERRORLEVEL%
)
echo.

echo [2/4] Crawling Made-in-China.com (900+ records, ~3 min)...
python -m mic_crawler.main --keywords-per-category 5 --delay 2.0 --output data/processed/products.csv
if %ERRORLEVEL% NEQ 0 (
    echo Crawler failed.
    exit /b %ERRORLEVEL%
)
echo.

echo [3/4] Running EDA pipeline (12 charts + insights.json)...
python -X utf8 -m eda.eda_pipeline
if %ERRORLEVEL% NEQ 0 (
    echo EDA pipeline failed.
    exit /b %ERRORLEVEL%
)
echo.

echo [4/4] Generating PDF report (19 pages)...
python -X utf8 -m report.generate_report
if %ERRORLEVEL% NEQ 0 (
    echo Report generation failed.
    exit /b %ERRORLEVEL%
)
echo.

echo ============================================================
echo   PIPELINE COMPLETE
echo ============================================================
echo   Dataset:  data\processed\products.csv
echo   Charts:   eda\charts\ (12 PNGs)
echo   Insights: eda\eda_insights.json
echo   Report:   report\MadeInChina_EDA_Report.pdf
echo ============================================================
pause
