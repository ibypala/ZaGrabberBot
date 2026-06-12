import os
from dotenv import load_dotenv
from collections import deque
from datetime import datetime
from typing import List, Optional

load_dotenv()

# ==================== НАСТРОЙКИ БОТА ====================
BOT_TOKEN = os.getenv("BOT_TOKEN", "YOUR_BOT_TOKEN_HERE")
DOWNLOAD_PATH = os.getenv("DOWNLOAD_PATH", "./downloads")
MAX_FILE_SIZE_MB = int(os.getenv("MAX_FILE_SIZE_MB", 1000))

# ==================== ОЧЕРЕДЬ ЗАГРУЗОК ====================
QUEUE_MAX_SIZE = int(os.getenv("QUEUE_MAX_SIZE", 10))
QUEUE_CONCURRENT_LIMIT = int(os.getenv("QUEUE_CONCURRENT_LIMIT", 3))
ENABLE_QUEUE_MONITORING = os.getenv("ENABLE_QUEUE_MONITORING", "true").lower() == "true"

# ==================== ПЛАТФОРМЫ ====================
ALLOWED_PLATFORMS = os.getenv("ALLOWED_PLATFORMS", "").split(",") or ["*"]
DEFAULT_VIDEO_QUALITY = os.getenv("DEFAULT_VIDEO_QUALITY", "best[height<=720]")

# ==================== ЛОГИРОВАНИЕ ====================
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
TELEGRAM_LOG_CHAT_ID = os.getenv("TELEGRAM_LOG_CHAT_ID", "").strip()
ENABLE_TELEGRAM_LOGGING = bool(TELEGRAM_LOG_CHAT_ID) and \
    os.getenv("ENABLE_TELEGRAM_LOGGING", "false").lower() == "true"

# ==================== ФОРМАТЫ КАЧЕСТВА ====================
CUSTOM_FORMAT_OPTIONS = os.getenv("CUSTOM_FORMAT_OPTIONS", "true")
DEFAULT_VIDEO_RESOLUTIONS = [
    "best[height<=720]",   # 720p (по умолчанию)
    "best[height<=480]",   # 480p
    "best[height<=360]",   # 360p
    "bestaudio",           # только аудио
    "best"                 # максимальное качество (может быть большим файлом!)
]

# ==================== СОЗДАНИЕ ДИРЕКТОРИЙ ====================
os.makedirs(DOWNLOAD_PATH, exist_ok=True)
os.makedirs("./logs", exist_ok=True)
os.makedirs("./queue", exist_ok=True)

# ==================== ГЛОБАЛЬНАЯ ОЧЕРЕДЬ (deque для отслеживания) ====================
from asyncio import Queue as AsyncQueue

GLOBAL_DOWNLOAD_QUEUE: Optional[AsyncQueue] = None  # Для async-задач
QUEUE_MONITORING_LOCK = __import__('threading').Lock()
