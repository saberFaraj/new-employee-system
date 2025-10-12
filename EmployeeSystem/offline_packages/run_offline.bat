@echo off
chcp 65001 > nul
title نظام إدارة الموظفين - بدون انترنت

echo.
echo ========================================
echo      نظام إدارة الموظفين - التشغيل بدون انترنت
echo ========================================
echo.

REM التحقق من وجود Python
python --version > nul 2>&1
if errorlevel 1 (
    echo ❌ Python غير مثبت على جهازك!
    echo.
    echo 📦 جاري تثبيت Python المضمن...
    
    if exist "python\python.exe" (
        echo ✅ Python المضمن موجود
    ) else (
        echo ❌ Python المضمن غير موجود
        echo 📥 يرجى تثبيت Python يدوياً من المجلد المرفق
        echo.
        if exist "python_installer.exe" (
            echo ⏳ جاري تثبيت Python...
            start /wait python_installer.exe /quiet InstallAllUsers=1 PrependPath=1
            echo ✅ تم تثبيت Python
        ) else (
            echo ❌ لم يتم العثور على مثبت Python
            pause
            exit /b 1
        )
    )
)

echo ✅ Python مثبت على النظام
echo ⏳ جاري التحقق من المكتبات المطلوبة...

REM التحقق من وجود المكتبات الأساسية
python -c "import flask" > nul 2>&1
if errorlevel 1 (
    echo ⚠️  المكتبات غير مثبتة
    echo 📦 جاري التثبيت من الحزمة المحلية...
    
    if exist "offline_packages" (
        echo ⏳ جاري تثبيت المكتبات بدون انترنت...
        pip install --no-index --find-links=offline_packages flask flask-sqlalchemy werkzeug
        
        REM التحقق مرة أخرى بعد التثبيت
        python -c "import flask" > nul 2>&1
        if errorlevel 1 (
            echo ❌ فشل في تثبيت المكتبات
            echo ⚠️  هناك مشكلة في الحزمة المحلية
            pause
            exit /b 1
        )
        echo ✅ تم تثبيت المكتبات بنجاح
    ) else (
        echo ❌ لم يتم العثور على مجلد المكتبات المحلية
        echo 📁 يرجى التأكد من وجود مجلد offline_packages
        pause
        exit /b 1
    )
)

echo ✅ جميع المكتبات مثبتة وجاهزة
echo.
echo 🚀 جاري تشغيل النظام...
echo.
echo 📍 النظام يعمل على: http://localhost:5000
echo.
echo 👤 بيانات الدخول الافتراضية:
echo    اسم المستخدم: admin
echo    كلمة المرور: 123
echo.
echo ⏹️  لوقف الخادم، اضغط Ctrl+C
echo.

REM فتح المتصفح بعد ثواني
timeout /t 2 /nobreak > nul
start http://localhost:5000 2>nul

REM تشغيل التطبيق الرئيسي
python app.py

echo.
echo 🔄 إعادة تشغيل النظام...
timeout /t 3 /nobreak > nul
call "%~f0"

pause