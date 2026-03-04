@echo off
echo === 대학입찰 크롤러 빌드 ===
echo.

pip install -r requirements.txt
echo.

pyinstaller --noconfirm --onefile --windowed ^
    --name "BidCrawler" ^
    --add-data "crawler;crawler" ^
    main.py

echo.
echo === 빌드 완료 ===
echo 실행파일: dist\BidCrawler.exe
pause
