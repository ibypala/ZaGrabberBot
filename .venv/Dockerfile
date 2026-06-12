# Использование Python 3.12 slim (лёгкий образ)
FROM python:3.12-slim

# Установка ffmpeg и зависимостей для компиляции
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
        libffi-dev \
        build-essential \
        ca-certificates \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

# Установка Python-пакетов
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Создание директорий для скачивания файлов и логов
RUN mkdir -p /app/downloads /app/logs

# Копирование кода проекта
COPY . .

# Настройка прав на файлы конфигурации
RUN chmod 644 config.py && \
    chmod 755 main.py download.py queue_manager.py

# Экспорт переменных окружения из .env (если есть)
ENV DOWNLOAD_PATH=/app/downloads
ENV LOG_LEVEL=INFO
ENV ENABLE_TELEGRAM_LOGGING=false

# Установка aiogram для асинхронного общения
RUN pip install --no-cache-dir -U aiogram

# Запуск бота
CMD ["python", "main.py"]
