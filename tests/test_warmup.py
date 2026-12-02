"""Start-up warm-up: runs only in live mode on the real index, and never raises."""
from api import main


def _spy(monkeypatch):
    seen = []
    monkeypatch.setattr(main, "classify", lambda text, *a, **k: seen.append(text) or {})
    return seen


def test_warmup_skipped_in_mock_mode(monkeypatch):
    seen = _spy(monkeypatch)
    monkeypatch.setattr(main.search, "ensure_index", lambda: "sqlite")
    monkeypatch.setenv("TARIFFPROOF_MODE", "mock")
    main._start_up()
    assert seen == []


def test_warmup_skipped_without_real_index(monkeypatch):
    seen = _spy(monkeypatch)
    monkeypatch.setattr(main.search, "ensure_index", lambda: "mock")
    monkeypatch.setenv("TARIFFPROOF_MODE", "live")
    main._start_up()
    assert seen == []


def test_warmup_can_be_switched_off(monkeypatch):
    seen = _spy(monkeypatch)
    monkeypatch.setattr(main.search, "ensure_index", lambda: "sqlite")
    monkeypatch.setenv("TARIFFPROOF_MODE", "live")
    monkeypatch.setenv("WARMUP", "0")
    main._start_up()
    assert seen == []


def test_warmup_covers_examples_and_sample_catalogue(monkeypatch):
    seen = _spy(monkeypatch)
    monkeypatch.setattr(main.search, "ensure_index", lambda: "sqlite")
    monkeypatch.setenv("TARIFFPROOF_MODE", "live")
    monkeypatch.delenv("WARMUP", raising=False)
    main._start_up()
    assert set(main.WARM_EXAMPLES) <= set(seen)
    assert "Gift set" in seen and 20 <= len(seen) <= 30


def test_warmup_survives_failures(monkeypatch):
    def boom(*_a, **_k):
        raise RuntimeError("backend down")
    monkeypatch.setattr(main, "classify", boom)
    monkeypatch.setattr(main.search, "ensure_index", lambda: "sqlite")
    monkeypatch.setenv("TARIFFPROOF_MODE", "live")
    main._start_up()   # must not raise


def test_warmup_stops_making_calls_once_the_server_is_shutting_down(monkeypatch):
    seen = _spy(monkeypatch)
    monkeypatch.setattr(main.search, "ensure_index", lambda: "sqlite")
    monkeypatch.setenv("TARIFFPROOF_MODE", "live")
    main._stopping.set()
    try:
        main._start_up()
    finally:
        main._stopping.clear()
    assert seen == []


def test_warmup_survives_index_failure(monkeypatch):
    def boom():
        raise OSError("disk")
    monkeypatch.setattr(main.search, "ensure_index", boom)
    main._start_up()   # must not raise
