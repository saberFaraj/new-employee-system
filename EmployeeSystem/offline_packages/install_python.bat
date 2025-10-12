@echo off
chcp 65001 > nul
title تثبيت Python بدون انترنت

echo.
echo ========================================
echo        تثبيت Python بدون اتصال بالإنترنت
echo ========================================
echo.

if exist "python\python.exe" (
    echo ✅ Python المضمن موجود بالفعل
    echo 🔄 جاري إضافة Python إلى PATH...
    setx PATH "%cd%\python;%PATH%"
    echo ✅ تم إعداد Python بنجاح
    pause
    exit /b 0
)

if exist "python_installer.exe" (
    echo 🐍 جاري تثبيت Python...
    echo ⏳ هذه العملية قد تستغرق بضع دقائق...
    
    start /wait python_installer.exe /quiet InstallAllUsers=1 PrependPath=1 Include_test=0
    
    echo ✅ تم تثبيت Python بنجاح
    echo 🔄 يرجى إعادة فتح النافذة لتطبيق الإعدادات
    pause
    exit /b 0
)

echo ❌ لم يتم العثور على مثبت Python
echo 📥 يرجى التأكد من وجود ملف python_installer.exe
pause