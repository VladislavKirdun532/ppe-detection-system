@echo off
chcp 65001
title Система контроля СИЗ - Запуск

echo Запуск системы контроля средств индивидуальной защиты...
echo.

if not exist "venv\Scripts\activate.bat" (
    echo ОШИБКА: Виртуальное окружение не найдено!
    echo Выполните: python -m venv venv
    pause
    exit
)

call venv\Scripts\Activate

if not exist "db.sqlite3" (
    echo Создание базы данных...
    python manage.py migrate
)

echo.
echo ================================
echo Сервер доступен по адресу:
echo http://127.0.0.1:8000
echo ================================
echo.

python manage.py runserver
pause