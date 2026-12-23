"""IM 聊天记录保留策略：后台定时清理超过保留天数的消息。"""
import logging
import threading
import time

logger = logging.getLogger(__name__)

_scheduler_thread = None
_scheduler_lock = threading.Lock()
_running = False

CLEANUP_INTERVAL_SECONDS = 3600


def start_im_cleanup_scheduler(app):
    global _scheduler_thread, _running
    with _scheduler_lock:
        if _scheduler_thread and _scheduler_thread.is_alive():
            return
        _running = True
        _scheduler_thread = threading.Thread(
            target=_scheduler_loop,
            args=(app,),
            daemon=True,
            name='im-cleanup-scheduler',
        )
        _scheduler_thread.start()
        logger.info('IM 聊天记录清理调度器已启动')


def stop_im_cleanup_scheduler():
    global _running
    _running = False


def _scheduler_loop(app):
    while _running:
        try:
            with app.app_context():
                from app import db
                from app.services.im_service import ImService
                removed = ImService.cleanup_expired_messages()
                if removed:
                    logger.info('IM 聊天记录保留清理完成，共删除 %s 条消息', removed)
        except Exception as exc:  # noqa: BLE001
            logger.error('IM 聊天记录清理异常: %s', exc, exc_info=True)
        time.sleep(CLEANUP_INTERVAL_SECONDS)
