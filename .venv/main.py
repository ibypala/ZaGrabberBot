import asyncio
from aiogram import Bot, Dispatcher, types
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from config import (BOT_TOKEN, DOWNLOAD_PATH, ALLOWED_PLATFORMS, DEFAULT_VIDEO_QUALITY,
                    QUEUE_CONCURRENT_LIMIT, QUEUE_MAX_SIZE, MAX_FILE_SIZE_MB)
from download import DownloadEngine, extract_audio
from queue_manager import GlobalDownloadQueue

# Инициализация движков
engine = DownloadEngine(DOWNLOAD_PATH, max_file_size_mb=MAX_FILE_SIZE_MB)
global_queue = GlobalDownloadQueue(max_size=QUEUE_MAX_SIZE, concurrent_limit=QUEUE_CONCURRENT_LIMIT)

dp = Dispatcher()
bot = Bot(token=BOT_TOKEN)


# ==================== УТИЛИТА ЛОГИРОВАНИЯ ====================
class Logger:
    def __init__(self):
        self.bot = bot

    async def log_to_telegram(self, chat_id: int, message: str, parse_mode="Markdown"):
        if ALLOWED_PLATFORMS.count("*") > 0 or len(ALLOWED_PLATFORMS) <= 1:
            return
        try:
            await self.bot.send_message(chat_id=chat_id, text=message, parse_mode=parse_mode)
        except Exception as e:
            print(f"Ошибка отправки лога в Telegram: {e}")

    async def send(self, message: str, *args, **kwargs):
        await self.bot.send_message(*args, text=message, **kwargs)


logger = Logger()


# ==================== ГЛОБАЛЬНАЯ КНОПКА ОЧЕРЕДИ (InlineButton) ====================
def get_queue_status_button():
    """Возвращает кнопки статуса очереди."""

    queue_size = global_queue.get_queue_size()
    active_downloads = global_queue.active_downloads if hasattr(global_queue, 'active_downloads') else 0

    keyboard = InlineKeyboardMarkup(
        [[InlineKeyboardButton(f"📊 Статус: {queue_size}/10", callback_data=f"queue_status")]])
    return keyboard


# ==================== ОБРАБОТЧИКИ КОМАНД ====================

@dp.message(Command("start"), allow_command=True)
async def start(update: types.Message, context):
    """Обработчик команды /start"""

    platforms = ", ".join(ALLOWED_PLATFORMS) if ALLOWED_PLATFORMS != ["*"] else "любые платформы"

    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("📥 Скачать видео", callback_data="download_video")],
        [InlineKeyboardButton("🎵 Скачать аудио (MP3)", callback_data="download_audio")],
        [InlineKeyboardButton(f"📊 Очередь: {global_queue.get_queue_size()}/10", callback_data=f"queue_status")],
        [InlineKeyboardButton("❓ Помощь", callback_data="help")]
    ])

    await update.answer(
        f"👋 Привет! Я скачиватель медиафайлов из YouTube, TikTok и SoundCloud.\n\n"
        f"⚙️ Доступные платформы:\n{platforms}\n\n"
        f"Для использования введите:\n"
        f"/download <ссылка> — Скачать видео\n"
        f"/audio <ссылка> — Скачать MP3 (только звук)",
        reply_markup=keyboard,
        parse_mode='Markdown'
    )


@dp.callback_query(lambda c: True)
async def handle_callback(update: types.CallbackQuery, context):
    """Обработчик кнопок InlineKeyboard"""

    query = update

    if 'download_confirm_' in query.data:
        url = query.data.split('_')[3]

        # Проверка платформы
        try:
            allowed, platform = await engine.is_platform_allowed(url)
            if not allowed:
                await query.answer("❌ Доступна только платформа: YouTube, TikTok, SoundCloud", show_alert=True)
                return
        except ValueError as e:
            await query.answer(f"❌ {e}", show_alert=True)
            return

        # Добавление в очередь (если есть место)
        try:
            if not await global_queue.is_full():
                filepath, data = await engine.download_media(url, DEFAULT_VIDEO_QUALITY)

                with open(filepath, 'rb') as media_file:
                    thumb = data.get('thumbnail') if isinstance(data, dict) else None

                    if isinstance(data, dict):
                        await context.bot.send_document(
                            chat_id=query.message.chat_id,
                            document=media_file,
                            caption=data.get('caption', ''),
                            thumbnail=thumb,
                            disable_notification=True
                        )
                os.remove(filepath)

            await query.answer("✅ Загрузка завершена!", show_alert=False)
        except Exception as e:
            error_msg = str(e)[:500]
            await query.answer(f"❌ Ошибка:\n{error_msg}", show_alert=True)

    elif 'audio_confirm_' in query.data:
        url = query.data.split('_')[3]

        try:
            if not await global_queue.is_full():
                filepath, message = await extract_audio(url, DOWNLOAD_PATH)

                with open(filepath, 'rb') as media_file:
                    await context.bot.send_audio(
                        chat_id=query.message.chat_id,
                        audio=media_file,
                        caption=message if isinstance(message, str) else '',
                        disable_notification=True
                    )

            await query.answer("✅ Аудио скачано!", show_alert=False)
        except Exception as e:
            error_msg = str(e)[:500]
            await query.answer(f"❌ Ошибка:\n{error_msg}", show_alert=True)

    elif 'queue_status' in query.data:
        queue_size = global_queue.get_queue_size()

        keyboard = InlineKeyboardMarkup([
            [InlineKeyboardButton("📊 Статус", callback_data="queue_status")],
            [InlineKeyboardButton("⏳ В очереди...", callback_data=f"wait_{query.message.chat_id}")]
        ])

        await query.edit_message_text(
            f"📦 **Статус очереди:**\n\n"
            f"*Всего запросов:* `{global_queue.get_queue_size()}`/`{QUEUE_MAX_SIZE}`\n\n"
            f"*Осталось мест:* `{QUEUE_MAX_SIZE - global_queue.get_queue_size()}`",
            parse_mode='Markdown',
            reply_markup=keyboard
        )

    elif 'help' in query.data:
        keyboard = InlineKeyboardMarkup([
            [InlineKeyboardButton("📥 Скачать видео", callback_data="download_video")],
            [InlineKeyboardButton("🎵 Скачать аудио (MP3)", callback_data="download_audio")]
        ])

        await query.edit_message_text(
            "🔧 **Справка по использованию:**\n\n"
            "/start — Показать меню\n"
            "/download <ссылка> — Скачать видео\n"
            "/audio <ссылка> — Скачать MP3 (только звук)\n"
            "\n⚠️ Файлы сохраняются на сервере, затем отправляются вам и удаляются.\n"
            "⚙️ Доступные платформы: YouTube, TikTok, SoundCloud",
            parse_mode='Markdown',
            reply_markup=keyboard
        )

    elif 'download_video' in query.data or 'download_audio' in query.data:
        keyboard = InlineKeyboardMarkup([
            [InlineKeyboardButton("✅ Скачать", callback_data="download_confirm_youtube")],
            [InlineKeyboardButton("❌ Отмена", callback_data="cancel_download")]
        ])

        await query.edit_message_text(
            "📥 **Готово к скачиванию!**\n\n"
            "Нажмите кнопку для подтверждения скачивания.",
            parse_mode='Markdown',
            reply_markup=keyboard
        )


# ==================== ОБРАБОТЧИКИ ОШИБОК ====================
@dp.errors()
async def error_handler(event, error):
    """Обработчик ошибок."""
    logger.log_to_telegram(
        chat_id=event.chat.id if hasattr(event, 'chat') else 0,
        message=f"⚠️ Произошла ошибка:\n`{str(error)[:500]}`",
        parse_mode="Markdown"
    )


# ==================== ЗАПУСК БОТА ====================
async def main():
    """Запуск бота."""

    # Проверка токена
    try:
        me = await bot.get_me()
        print(f"✅ Бот запущен: @{me.username}")
    except Exception as e:
        print(f"❌ Не удалось подключиться к Telegram API: {e}")
        raise

    # Регистрация обработчиков команд
    dp.message_handler(Command("start"), start)
    dp.callback_query_handler(lambda c: True)(handle_callback)

    # Запуск полинга с проверкой ошибок
    await dp.start_polling(bot, skip_updates=True)


if __name__ == "__main__":
    asyncio.run(main())
