from asyncio import Queue, sleep
from datetime import datetime
from typing import Optional, Callable
import logging

logger = logging.getLogger(__name__)


class GlobalDownloadQueue:
    """Единая очередь для всех пользователей."""

    def __init__(self, max_size: int = None, concurrent_limit: int = None):
        self.queue: Queue = Queue(maxsize=max_size or QUEUE_MAX_SIZE)
        self.concurrent_limit = concurrent_limit or QUEUE_CONCURRENT_LIMIT
        self.active_downloads = 0
        self.max_active = concurrent_limit or QUEUE_CONCURRENT_LIMIT
        self.lock = __import__('asyncio').Lock()

    async def is_full(self) -> bool:
        """Проверка, заполнена ли очередь."""
        return self.queue.full()

    async def is_ready(self) -> bool:
        """Проверка, готова ли очеред к приёму новых задач (конкурент-лимит)."""
        if self.active_downloads >= self.max_active:
            await sleep(0.5)  # Небольшая пауза перед проверкой
            return False
        return True

    async def add_to_queue(self, task_func, *args, **kwargs):
        """Добавить задачу в очередь."""
        try:
            await self.queue.put_nowait((task_func, args, kwargs))
            logger.info(f"📦 Задача добавлена в очередь ({self.queue.qsize()}/{self.queue.maxsize})")
            return True
        except asyncio.QueueFull:
            logger.warning(f"❌ Очередь полная! Ожидание других пользователей...")
            return False

    async def process_queue(self):
        """Обработка очереди на фоне."""
        while not self.queue.empty():
            try:
                task, args, kwargs = await asyncio.wait_for(
                    self.queue.get(), timeout=1.0  # Неблокирующий wait
                )

                async with self.lock:
                    self.active_downloads += 1

                try:
                    logger.info(f"⏳ Запуск задачи в очереди...")
                    result = await task(*args, **kwargs)

                    # Успешное завершение
                    await self._complete_task(task, result, "✅", None)

                except Exception as e:
                    logger.error(f"❌ Ошибка при выполнении задачи: {e}")
                    await self._complete_task(task, str(e), "❌", str(e))

            except asyncio.TimeoutError:
                continue
            finally:
                async with self.lock:
                    self.active_downloads -= 1

    async def _complete_task(self, task_func, result, status: str, error: Optional[str] = None):
        """Завершение задачи и очистка очереди."""
        try:
            if error is not None:
                logger.error(f"Ошибка в задаче: {task_func.__name__}")
            else:
                logger.info(f"Задача завершена успешно")

        except Exception as e:
            logger.error(f"Ошибка при завершении задачи: {e}")

        finally:
            try:
                self.queue.task_done()
            except:
                pass

    def get_queue_size(self) -> int:
        """Текущий размер очереди."""
        return self.queue.qsize()
