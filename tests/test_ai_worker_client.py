"""worker บนเครื่อง AI: เน็ตสะดุดตอนส่งคำตอบต้องส่งซ้ำ"""

import importlib.util
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location("tchi_ai_worker", Path(__file__).parent.parent / "worker/tchi_ai_worker.py")
W = importlib.util.module_from_spec(spec)
spec.loader.exec_module(W)


@pytest.fixture
def worker(monkeypatch):
    monkeypatch.setattr(W.time, "sleep", lambda s: None)
    return W.Worker(W.Config())


def script(worker, monkeypatch, steps):
    calls = []

    def post(path, body):
        calls.append(path)
        step = steps[len(calls) - 1]
        if isinstance(step, Exception):
            raise step
        return step, {}

    monkeypatch.setattr(worker, "post", post)
    return calls


def test_result_is_resent_after_network_error(worker, monkeypatch):
    calls = script(worker, monkeypatch, [TimeoutError(), 502, 200])
    assert worker.deliver(7, {}) == 200
    assert calls == ["/jobs/7/result"] * 3


def test_rejected_result_is_not_resent(worker, monkeypatch):
    calls = script(worker, monkeypatch, [409])
    assert worker.deliver(7, {}) == 409 and len(calls) == 1


def test_gives_up_eventually(worker, monkeypatch):
    script(worker, monkeypatch, [TimeoutError()] * W.RESULT_TRIES)
    with pytest.raises(TimeoutError):
        worker.deliver(7, {})
