"""Windows 토스트 알림 모듈"""

try:
    from winotify import Notification, audio
    HAS_WINOTIFY = True
except ImportError:
    HAS_WINOTIFY = False


def notify(title, message, url=None):
    """새 공고 감지 시 Windows 토스트 알림."""
    if not HAS_WINOTIFY:
        return
    try:
        toast = Notification(
            app_id='대학입찰 크롤러',
            title=title,
            msg=message,
            duration='short',
        )
        toast.set_audio(audio.Default, loop=False)
        if url:
            toast.add_actions(label='열기', launch=url)
        toast.show()
    except Exception:
        pass
