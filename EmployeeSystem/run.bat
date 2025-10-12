@echo off
chcp 65001 > nul
title نظام إدارة الموظفين - Employee Management System

echo.
echo ========================================
echo      نظام إدارة الموظفين - Employee Management System
echo ========================================
echo.

REM التحقق من وجود Python
python --version > nul 2>&1
if errorlevel 1 (
    echo ❌ Python غير مثبت على جهازك!
    echo.
    echo 📥 يرجى تثبيت Python 3.8 أو أعلى من:
    echo https://www.python.org/downloads/
    echo.
    echo ✔ تأكد من اختيار "Add Python to PATH" أثناء التثبيت
    echo.
    echo ⏳ جاري فتح متصفح لتحميل Python...
    start https://www.python.org/downloads/
    pause
    exit /b 1
)

echo ✅ Python مثبت على النظام
echo ⏳ جاري التحقق من المكتبات المطلوبة...

REM التحقق من وجود المكتبات
python -c "import flask, sqlalchemy, werkzeug" > nul 2>&1
if errorlevel 1 (
    echo ⏳ جاري تثبيت المكتبات المطلوبة...
    pip install flask flask-sqlalchemy werkzeug
    
    REM التحقق مرة أخرى بعد التثبيت
    python -c "import flask, sqlalchemy, werkzeug" > nul 2>&1
    if errorlevel 1 (
        echo ❌ فشل في تثبيت المكتبات المطلوبة
        echo ⚠️  يرجى التأكد من اتصال الإنترنت
        pause
        exit /b 1
    )
)

echo ✅ جميع المكتبات مثبتة
echo.
echo 🚀 جاري تشغيل النظام...
echo.
echo 📍 يمكنك فتح النظام في المتصفح على: http://localhost:5000
echo.
echo 👤 بيانات الدخول الافتراضية:
echo    اسم المستخدم: admin
echo    كلمة المرور: 123
echo.
echo ⏹️  لوقف الخادم، اضغط Ctrl+C في هذه النافذة
echo.

REM فتح المتصفح تلقائياً بعد 3 ثواني
echo ⏳ جاري فتح المتصفح تلقائياً خلال 3 ثواني...
timeout /t 3 /nobreak > nul
start http://localhost:5000

REM تشغيل التطبيق
python app.py

REM إذا وصلنا إلى هنا، значит التطبيق أغلق
echo.
echo ❌ التطبيق توقف عن العمل
echo 📋 أسباب محتملة:
echo    - البورت 5000 مستخدم من قبل تطبيق آخر
echo    - هناك خطأ في التطبيق
echo.
echo 🔄 جاري إعادة التشغيل تلقائياً خلال 5 ثواني...
timeout /t 5 /nobreak > nul

REM إعادة التشغيل
echo.
echo 🔄 إعادة تشغيل النظام...
echo.
call "%~f0"

pause