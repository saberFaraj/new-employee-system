@echo off
chcp 65001 > nul
title تجهيز النظام للعمل بدون انترنت

echo.
echo ========================================
echo    تجهيز حزمة المكتبات للعمل بدون انترنت
echo ========================================
echo.

echo 📦 جاري تحميل جميع المكتبات المطلوبة...
mkdir offline_packages 2>nul

pip download -d offline_packages flask flask-sqlalchemy werkzeug blinker greenlet typing-extensions zipp importlib-metadata sqlalchemy jinja2 markupsafe itsdangerous click colorama

echo ✅ تم تحميل جميع المكتبات في مجلد offline_packages
echo.
echo 📁 يمكنك الآن نسخ مجلد offline_packages مع باقي الملفات
echo.
pause