import os
import asyncio
import yt_dlp
from datetime import datetime
from pathlib import Path
from typing import Tuple, Optional

from config import DOWNLOAD_PATH, DEFAULT_VIDEO_QUALITY, ALLOWED_PLATFORMS


class DownloadEngine:
    """Движок для скачивания видео/аудио через yt-dlp."""

    def __init__(self, download_path: str, max_file_size_mb: int = None):
        self.download_path = download_path
        self.max_file_size_mb = max_file_size_mb or MAX_FILE_SIZE_MB

        # Проверка доступных платформ
        self.supported_domains = []
        for domain in ALLOWED_PLATFORMS:
            if domain == "*":
                continue
            if "youtube" in domain.lower():
                self.supported_domains.append(("YouTube", domain))
            elif "tiktok" in domain.lower():
                self.supported_domains.append(("TikTok", domain))
            elif "soundcloud" in domain.lower():
                self.supported_domains.append(("SoundCloud", domain))
            elif "vk" in domain.lower():
                self.supported_domains.append(("VK", domain))

    def extract_domain_from_url(self, url: str) -> Optional[str]:
        """Извлечь домен из URL."""
        try:
            from urllib.parse import urlparse
            parsed = urlparse(url)
            return parsed.netloc.lower()
        except Exception as e:
            return None

    async def is_platform_allowed(self, url: str) -> Tuple[bool, Optional[str]]:
        """Проверка разрешённости платформы по white-list."""

        domain = self.extract_domain_from_url(url)

        if not domain:
            return False, "Не удалось определить платформу!"

        # Проверка по белому списку
        for platform_name, allowed_domain in self.supported_domains:
            if domain == "*" or domain.lower() in allowed_domain.lower():
                return True, platform_name

        # Если разрешены все платформы ("*")
        if "*" in [p.lower().strip() for p in ALLOWED_PLATFORMS]:
            return True, "Разрешено"

        # Если конкретный список платформ
        for platform_name, allowed_domain in self.supported_domains:
            if domain == "*" or any(domain.lower().startswith(allowed)
                                    for allowed in ["http://", "https://"] + [p.lower() for p in ALLOWED_PLATFORMS]):
                return True, platform_name

        # Проверка по части домена (например, youtube.com)
        for platform_name, allowed_domain in self.supported_domains:
            if domain and any(allowed.lower() in domain or domain.lower().startswith(allowed.lower())
                              for allowed in [domain.replace("www.", "")]):
                return True, platform_name

        # Если только YouTube/TikTok/SoundCloud разрешены явно
        restricted_platforms = ["youtube", "tiktok", "soundcloud"]
        for plat in restricted_platforms:
            if any(plat in domain for plat in restricted_platforms):
                return True, platform_name.capitalize()

        raise ValueError(f"Недоступная платформа для скачивания! Разрешено только: YouTube, TikTok, SoundCloud")

    async def download_media(self, url: str, resolution: str = "best[height<=720]") -> Tuple[str, str]:
        """Скачивает видео с выбранным качеством."""

        ydl_opts = {
            'format': resolution,
            'outtmpl': f'{self.download_path}/%(title)s.%(ext)s',
            'quiet': False,
            'noplaylist': True,
            # Опционально: добавление субтитров
            # 'writesubtitles': True,
            # 'writeautomaticsub': True,
        }

        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)

            if not info or 'title' not in info:
                raise Exception("Не удалось получить информацию о видео!")

            title = info.get('title', 'download')[:100]
            ext = info.get('ext', 'mp4')
            thumbnail = info.get('thumbnail')  # Для красивого обложки в Telegram

            filepath = f"{self.download_path}/{title}.{ext}"

            try:
                result = ydl.download([url])
                print(f"✅ Скачано: {filepath}")

                if os.path.exists(filepath):
                    filesize_mb = os.path.getsize(filepath) / (1024 * 1024)

                    # Создание обложки для отправки в Telegram
                    caption = f"{title}\n\nРазмер: ~{filesize_mb:.1f} MB"
                    if thumbnail:
                        caption += "\n\n⬇️ Скачивание завершено!"

                    return filepath, {
                        'caption': caption,
                        'document': filepath,
                        'thumbnail': thumbnail,
                        'filesize': filesize_mb
                    }
                else:
                    raise FileNotFoundError("Файл не был сохранён.")

            except Exception as e:
                print(f"❌ Ошибка скачивания: {e}")
                raise Exception(f"Ошибка при скачивании видео: {str(e)[:500]}")


async def extract_audio(url: str, download_path: str) -> Tuple[str, str]:
    """Извлекает аудио (MP3) из видео."""

    ydl_opts = {
        'format': 'bestaudio/best',
        'postprocessors': [{
            'key': 'FFmpegExtractAudio',
            'preferredcodec': 'mp3',
            'preferredquality': '192'
        }],
        'outtmpl': f'{download_path}/%(title)s.%(ext)s',
        'quiet': True,
    }

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        try:
            result = ydl.download([url])

            audio_files = [f for f in os.listdir(download_path) if f.endswith('.mp3')]
            if audio_files:
                filepath = f"{download_path}/{audio_files[0]}"
                return filepath, "Аудиофайл MP3 успешно скачан."

            raise FileNotFoundError("Аудиофайл не найден.")

        except Exception as e:
            raise Exception(f"Ошибка при извлечении аудио: {str(e)[:500]}")
