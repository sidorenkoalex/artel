"""Окно мержа `operator-commit` против окна тишины `note`
(SPEC 01M90APXCSQYXW90SMAVX93FK9, требование 5): общий код окон не сужает
окно тишины и не расширяет окно мержа.

Отдельный файл, а не `tests/test_notes_module.py`: общий файл модуля несёт
долгоживущие функции задачи, и дописывать в него функции вне их перечня
нельзя (гейт кода вне тестовых функций).
"""

from orchestrator import canary, config, notes, store


def test_merge_window_ignores_canary_and_in_dev_while_silence_window_keeps_them(
        tmp_root, monkeypatch):
    """Окно мержа уже окна тишины: канарейка и `in_dev` его не открывают.

    Песочница `tmp_root` со схемой БД: задача артели в `in_dev`, признак
    канарейки подменён живым прогоном. `merge_window_reason()` — `None`; окно
    тишины на том же состоянии называет канарейку, а без неё — задачу в
    `in_dev` (общий код окон не сузил окно тишины).

    Ловит мутацию: общий код окон всегда сверяет канарейку (признак
    `with_canary` не передан) — окно мержа называет канарейку; окно тишины
    получило состояния окна мержа — без канарейки оно `None` вместо задачи
    в `in_dev`."""
    store.create_schema(store.db())
    store.insert_task(store.db(), "T-WIN", "окно тишины", "in_dev",
                      "task/T-WIN", config.DEFAULT_TARGET, 10.0)
    monkeypatch.setattr(canary, "live_run_note",
                        lambda *args, **kwargs: "идёт канарейка R9 на 0000000")
    assert notes.merge_window_reason() is None
    assert notes._silence_window_reason() == "идёт канарейка R9 на 0000000"
    monkeypatch.setattr(canary, "live_run_note", lambda *args, **kwargs: None)
    assert notes._silence_window_reason() == "задача T-WIN в состоянии in_dev"
