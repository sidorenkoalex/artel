"""Распознавание равного приоритета и исполнение повторов note.

Группа: долгоживущий
Красен до реализации: отсутствуют priority_change/priority_repeat_completion; команды коммитят повтор и оставляют канонические повторы удержанными.
"""
import json
import re

import pytest

from orchestrator import config, notes, store
from tests.sandbox import clone_artel_from_origin, count_git_launches, stand_git


@pytest.mark.parametrize("heading,header,row,value", [
    ("## Бэклог", "| Ключ | П | Состояние |", "|AKEY|  П 2   |alpha|", "2"),
    ("## Бэклог", "| Ключ | П | Состояние |", "|AKEY|  П 2   |alpha|", "П2"),
    ("## Копилка", "| П | Ключ | Состояние |", "|  П 2   |AKEY|alpha|", "2"),
    ("## Очередь Оператора", "| П | Ключ | Состояние |", "|  П 2   |AKEY|alpha|", "П2"),
    ("## Бэклог", "| Ключ | П | Состояние |", "|AKEY| 1 |alpha|", "П1"),
    ("## Бэклог", "| Ключ | П | Состояние |", "|AKEY| П 4 |alpha|", "4"),
])
def test_ac1_equal_priority_preserves_entire_document(heading, header, row, value):
    """Равенство определяется по шапке и нормализованному значению.

    Чужая строка и обрамляющий текст имеют намеренно необычные пробелы.
    Ловит мутацию: сырое сравнение либо пересборка равной строки меняет
    outcome или байты документа; фиксированная колонка ломает перестановку.
    """
    assert hasattr(notes, "priority_change"), "функции priority_change ещё нет"
    original = ("Вступление  \n\n" + heading + "\n\n" + header
                + "\n|---|---|---|\n" + row
                + "\n|  чужая   |  3   |  нетронутая  |\n\nХвост  \n")
    result = notes.priority_change(original, "AKEY", value)
    assert result["outcome"] == "already"
    assert result["text"] == original
    assert result["section"] == {"## Бэклог": "бэклог", "## Копилка": "копилка",
                                 "## Очередь Оператора": "очередь"}[heading]
    assert result["message"] == "приоритет уже установлен"


@pytest.mark.parametrize("first,key,outcome", [
    ("1", "AKEY", "change"),
    ("2", "AKEY", "already"),
    ("2", "BKEY", "already"),
])
def test_ac1_matching_neighbor_does_not_decide_for_selected_row(first, key, outcome):
    """Два точных ключа не делят решение о равенстве между собой.

    Ловит мутацию: поиск любого приоритета 2 пропускает смену AKEY=1,
    либо выбор первой строки вместо выбранного ключа портит BKEY.
    """
    assert hasattr(notes, "priority_change"), "функции priority_change ещё нет"
    original = ("## Бэклог\n\n| Ключ | П | Состояние |\n|---|---|---|\n"
                f"|AKEY| {first} |alpha|\n| BKEY | 2 |  beta  |\n")
    result = notes.priority_change(original, key, "2")
    assert result["outcome"] == outcome
    assert result["section"] == "бэклог"
    if outcome == "change":
        assert result["text"] == original.replace("|AKEY| 1 |alpha|", "| AKEY | 2 | alpha |")
        assert result["message"] == ""
    else:
        assert result["text"] == original
        assert result["message"] == "приоритет уже установлен"


@pytest.mark.parametrize("header,rows,key,value,reason", [
    ("| Ключ | П | Состояние |", "|AKEY|2|alpha|\n|BKEY|2|beta|", "KEY", "2",
     "ключ «KEY» найден в 2 строках — нужна ровно одна совпадающая строка, файл не изменён"),
    ("| Ключ | П | Состояние |", "|AKEY|2|alpha|", "MISSING", "2",
     "ключ «MISSING» найден в 0 строках — нужна ровно одна совпадающая строка, файл не изменён"),
    ("| Ключ | Число | Состояние |", "|AKEY|2|alpha|", "AKEY", "2",
     "раздел «бэклог» не несёт колонки «П» — приоритет менять негде"),
    ("| Ключ | П | Состояние |", "|AKEY|0|alpha|", "AKEY", "0",
     "приоритет «0» не распознан — ожидается "),
    ("| Ключ | П | Состояние |", "|AKEY|П5|alpha|", "AKEY", "П5",
     "приоритет «П5» не распознан — ожидается "),
    ("| Ключ | П | Состояние |", "|AKEY|высокий|alpha|", "AKEY", "высокий",
     "приоритет «высокий» не распознан — ожидается "),
])
def test_ac1_equal_looking_input_still_requires_validation(header, rows, key, value, reason):
    """Совпавшая ячейка не отменяет допустимость запроса и единственность цели.

    Ловит мутацию: ранний already принимает общий ключ KEY, неверный диапазон
    или число в чужой колонке вместо отказа с прежней причиной.
    """
    assert hasattr(notes, "priority_change"), "функции priority_change ещё нет"
    original = f"## Бэклог\n\n{header}\n|---|---|---|\n{rows}\n"
    result = notes.priority_change(original, key, value)
    assert result["outcome"] == "refused"
    assert result["text"] == original
    if value in ("0", "П5", "высокий"):
        reason += notes.PRIORITY_FORM_EXAMPLE + "; файл не изменён"
    assert result["message"] == reason
    assert isinstance(result["section"], str)


@pytest.mark.parametrize("origin_confirmed,batch_outcome,completed", [
    (False, "pending", False), (True, "pending", False),
    (False, "sent", True), (True, "sent", True),
    (False, "empty", False), (True, "empty", True),
    (False, "failed", False), (True, "failed", False),
])
def test_ac2_repeat_completion_requires_successful_batch(origin_confirmed, batch_outcome, completed):
    """Все восемь состояний различают опубликованный и зависимый повтор.

    Ловит мутацию: раннее завершение pending/failed теряет удержанный запрос;
    пропуск sent или подтверждённого empty оставляет исполненный повтор.
    """
    assert hasattr(notes, "priority_repeat_completion"), "функции priority_repeat_completion ещё нет"
    result = notes.priority_repeat_completion(origin_confirmed, batch_outcome)
    assert result["completed"] is completed
    message = result["message"]
    if completed:
        assert "приоритет уже установлен" in message
        assert "удержан" in message.lower() and "исполнен" in message.lower()
    else:
        assert message == ""
    assert "отправлен" not in message.lower()
    assert re.search(r"\b[0-9a-f]{7,40}\b", message) is None


@pytest.fixture
def priority_repo(real_git, monkeypatch):
    """Пустая БД, закрытое окно и отдельный локальный origin/клон команды."""
    monkeypatch.setenv(config.ARTEL_ROLE_ENV, "")
    origin = real_git.add_synced_origin()
    clone = clone_artel_from_origin(origin)
    return real_git, origin, clone


@pytest.mark.parametrize("row", ["| AKEY | 2 | alpha |", "|AKEY|  П 2   |alpha|"])
def test_ac3_direct_repeat_has_no_commit_or_hold(priority_repo, row, capsys):
    """Команда получает свежий origin и успешно сохраняет повтор без записи.

    Связка cmd_note — локальный git — файлы очереди — журнал БД.
    Ловит мутацию: обычный путь продолжает commit/push при already;
    канонический повтор удерживается, неканонический переформатируется.
    """
    box, origin, clone = priority_repo
    original = ("## Бэклог\n\n| Ключ | П | Состояние |\n|---|---|---|\n"
                + row + "\n| сосед | 4 |  untouched  |\n")
    path = box.root / notes.BACKLOG_REL
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(original, encoding="utf-8")
    stand_git(box.root, "add", notes.BACKLOG_REL)
    stand_git(box.root, "commit", "-qm", "исходный документ")
    stand_git(box.root, "push", "-q", "origin", config.MAIN_BRANCH)
    before = stand_git(origin, "rev-parse", config.MAIN_BRANCH).strip()
    journal_before = list(store.db().execute("SELECT * FROM steps ORDER BY id"))
    capsys.readouterr()
    with count_git_launches() as calls:
        try:
            notes.cmd_note(["--set-priority", "AKEY", "--text", "П2"])
        except SystemExit as exc:
            assert exc.code in (None, 0), f"повтор должен завершиться успешно: {exc}"
    out = capsys.readouterr().out
    assert hasattr(notes, "priority_change"), "функции priority_change ещё нет"
    decision = notes.priority_change(original, "AKEY", "П2")
    assert decision["outcome"] == "already"
    assert decision["message"] in out
    assert re.search(r"без изменений|нет изменений|изменений нет|изменения отсутствуют|не измен[её]н", out.lower())
    assert "отправлен" not in out.lower()
    assert not [argv for argv in calls if "commit" in argv or "push" in argv], calls
    assert any("fetch" in argv for argv in calls), calls
    assert stand_git(origin, "rev-parse", config.MAIN_BRANCH).strip() == before
    assert stand_git(origin, "show", f"{config.MAIN_BRANCH}:{notes.BACKLOG_REL}") == original
    assert (clone / notes.BACKLOG_REL).read_text(encoding="utf-8") == original
    assert stand_git(clone, "rev-parse", "HEAD").strip() == before
    assert not stand_git(clone, "status", "--porcelain", "--", notes.BACKLOG_REL)
    assert notes.pending_notes() == []
    assert list(store.db().execute("SELECT * FROM steps ORDER BY id")) == journal_before


def test_ac4_flush_completes_repeats_and_only_commits_real_change(priority_repo, capsys):
    """Два повтора, дописка CKEY и неоднозначная запись проходят одним пакетом.

    Связка cmd_note --flush — локальный git — адресное снятие очереди — БД.
    Ловит мутацию: старый пакет оставляет повторы с ошибкой пустого коммита;
    массовая очистка теряет KEY, ложный учёт повтора добавляет SHA в журнал.
    """
    box, origin, clone = priority_repo
    original = ("## Бэклог\n\n| Ключ | П | Состояние |\n|---|---|---|\n"
                "|AKEY|  П 2   |alpha|\n| BKEY | 2 |  beta  |\n| CKEY | 1 | gamma |\n")
    path = box.root / notes.BACKLOG_REL
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(original, encoding="utf-8")
    stand_git(box.root, "add", notes.BACKLOG_REL)
    stand_git(box.root, "commit", "-qm", "исходный документ очереди")
    stand_git(box.root, "push", "-q", "origin", config.MAIN_BRANCH)
    before = stand_git(origin, "rev-parse", config.MAIN_BRANCH).strip()
    pending = box.root / ".artel" / "notes-pending"
    pending.mkdir(parents=True, exist_ok=True)
    requests = [
        {"kind": "set-priority", "key": "AKEY", "text": "2"},
        {"kind": "set-priority", "key": "BKEY", "text": "2"},
        {"kind": "append", "key": "CKEY", "text": "independent-change"},
        {"kind": "set-priority", "key": "KEY", "text": "2"},
    ]
    paths = []
    for number, request in enumerate(requests):
        # Фиксированное имя задаёт порядок удержания без ожидания времени.
        held_path = pending / f"190000000000{number}-abcdef00.json"
        held_path.write_text(json.dumps(request, ensure_ascii=False), encoding="utf-8")
        paths.append(held_path)
    refused_before = paths[-1].read_bytes()
    store.journal(store.db(), None, "operator", "сторонняя запись", "sentinel")
    journal_before = list(store.db().execute("SELECT * FROM steps ORDER BY id"))
    capsys.readouterr()
    with count_git_launches() as calls:
        notes.cmd_note(["--flush"])
    out = capsys.readouterr().out
    assert hasattr(notes, "priority_change"), "функции priority_change ещё нет"
    assert hasattr(notes, "priority_repeat_completion"), "функции priority_repeat_completion ещё нет"
    completion = notes.priority_repeat_completion(True, "sent")
    assert completion["completed"] is True
    assert out.count(completion["message"]) == 2, out
    for key in ("AKEY", "BKEY"):
        decision = notes.priority_change(original, key, "2")
        assert decision["outcome"] == "already"
        assert decision["message"] in out
    refusal = notes.priority_change(original, "KEY", "2")
    assert refusal["outcome"] == "refused"
    assert refusal["message"] in out
    assert all(not item.exists() for item in paths[:3])
    assert paths[-1].read_bytes() == refused_before
    assert len(notes.pending_notes()) == 1
    assert notes.pending_notes()[0]["key"] == "KEY"
    assert len([argv for argv in calls if "commit" in argv]) == 1, calls
    assert len([argv for argv in calls if "push" in argv]) == 1, calls
    history = stand_git(origin, "log", "--format=%H", f"{before}..{config.MAIN_BRANCH}").splitlines()
    assert len(history) == 1, history
    after = stand_git(origin, "show", f"{config.MAIN_BRANCH}:{notes.BACKLOG_REL}")
    # Дописка меняет только CKEY; дату штатного оформления не фиксируем.
    before_lines, after_lines = original.splitlines(), after.splitlines()
    assert len(after_lines) == len(before_lines)
    for old, new in zip(before_lines, after_lines):
        if "CKEY" in old:
            assert new.startswith("| CKEY | 1 | gamma") and "independent-change" in new
        else:
            assert new == old
    assert (clone / notes.BACKLOG_REL).read_text(encoding="utf-8") == after
    assert stand_git(clone, "rev-parse", "HEAD").strip() == history[0]
    sent = notes.sent_line(requests[2], "бэклог", history[0])
    assert sent in out and out.count(f"отправлена в origin/{config.MAIN_BRANCH}:") == 1
    repeat_lines = [line for line in out.splitlines() if "приоритет уже установлен" in line]
    assert len(repeat_lines) == 2
    assert all("отправлен" not in line and not re.search(r"\b[0-9a-f]{7,40}\b", line)
               for line in repeat_lines)
    journal_after = list(store.db().execute("SELECT * FROM steps ORDER BY id"))
    assert journal_after[:len(journal_before)] == journal_before
    actions = [row["action"] for row in journal_after[len(journal_before):]
               if row["action"].startswith("заметка:")]
    assert actions == [f"заметка: бэклог {history[0]}"]
