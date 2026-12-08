import asyncio
import threading

from ai_runtime_state import AIRuntimeState, write_status_file


def test_runtime_state_owns_independent_async_and_native_locks():
    state = AIRuntimeState()
    assert isinstance(state.request_lock, asyncio.Lock)
    assert isinstance(state.local_model_lock, type(threading.Lock()))
    assert not state.request_lock.locked()
    assert state.local_model_lock.acquire(blocking=False)
    state.local_model_lock.release()


def test_quota_notice_is_emitted_once_per_chat_and_state_is_isolated():
    first = AIRuntimeState()
    second = AIRuntimeState()
    assert first.mark_daily_quota_notice(-1001) is True
    assert first.mark_daily_quota_notice(-1001) is False
    assert first.mark_daily_quota_notice(1002) is True
    assert second.mark_daily_quota_notice(-1001) is True


def test_status_writer_is_disabled_without_path(tmp_path):
    assert write_status_file("ready", status_path="") is False
    assert list(tmp_path.iterdir()) == []


def test_status_writer_trims_message_and_adds_one_newline(tmp_path):
    target = tmp_path / "status.txt"
    assert write_status_file("  Сказ готов  \n", status_path=str(target)) is True
    assert target.read_text(encoding="utf-8") == "Сказ готов\n"


def test_status_writer_reports_os_error_without_raising(monkeypatch):
    import ai_runtime_state
    errors = []

    class BrokenPath:
        def write_text(self, *args, **kwargs):
            raise OSError("read-only")

    class Logger:
        def exception(self, message):
            errors.append(message)

    monkeypatch.setattr(ai_runtime_state, "Path", lambda value: BrokenPath())
    assert write_status_file("offline", status_path="blocked", logger=Logger()) is False
    assert errors == ["Cannot write Android runtime status"]
