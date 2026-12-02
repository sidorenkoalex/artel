"""Планка AC-1–AC-4, AC-6: отказ серверной проверки при отправке ссылки документов (`orchestrator/artifact_branch.py`).

Группа: разовый
Красен до реализации: публичных имён `classify_push_failure`, `hook_refusal_text`, `journal_push_outcome`, `repeated_hook_refusal` и константы `PUSH_REASON_HOOK` в базе нет — первая проверка каждого теста «имя есть» падает провалом утверждения.

Тесты перенесены из долгоживущего `tests/test_artifact_branch.py` в разовую
планку решением Оператора (ANSWER-3, вариант 2): долгоживущему файлу
импорт `orchestrator.artifact_branch`/`orchestrator.gitcmd` запрещён
признаком «git-модуль». Все входы — фиксированные литералы: классификатор и
разбор текста — чистые функции; запись журнала проверяется на заглушках
`store` без БД и без git.
"""
import pytest

from orchestrator import artifact_branch, gitcmd, store

# Образец отказа хука из SPEC (`HOOK`): адрес origin — путь, не сеть.
HOOK = ("remote: === COMMIT REJECTED ===        \n"
        "remote: Error: commit author does not match the pushing account        \n"
        "To ../origin.git\n"
        " ! [remote rejected]     refs/artifacts/x -> refs/artifacts/x "
        "(pre-receive hook declined)\n"
        "error: failed to push some refs to '../origin.git'")

FAILED_ACTION = "push артефактной ветки FAILED"
OK_ACTION = "push артефактной ветки"
TASK = "01TESTHOOKREFUSAL000000000"


@pytest.fixture
def journal_calls(monkeypatch):
    """Записывающие заглушки `store.db`/`store.journal`: журнал — список (action, detail)."""
    calls = []
    monkeypatch.setattr(store, "db", lambda *a, **k: object())

    def journal(conn, task_id, actor, action, detail="", **kwargs):
        calls.append((action, detail))

    monkeypatch.setattr(store, "journal", journal)
    return calls


@pytest.mark.parametrize("stderr, expected", [
    (HOOK, "PUSH_REASON_HOOK"),
    (" ! [remote rejected] a -> a (hook declined)", "PUSH_REASON_HOOK"),
    (" ! [remote rejected] a -> a (protected branch hook declined)",
     "PUSH_REASON_HOOK"),
    (" ! [remote rejected] main -> main (Pre-Receive Hook Declined)",
     "PUSH_REASON_HOOK"),
    (" ! [rejected]        a -> a (fetch first)\n"
     "error: failed to push some refs", "PUSH_REASON_NON_FAST_FORWARD"),
    ("non-fast-forward updates", "PUSH_REASON_NON_FAST_FORWARD"),
    (" ! [rejected] a -> a (fetch first)\n"
     " ! [remote rejected] b -> b (pre-receive hook declined)",
     "PUSH_REASON_NON_FAST_FORWARD"),
    (" ! [remote rejected] a -> a (failed to update ref)",
     "PUSH_REASON_NON_FAST_FORWARD"),
    (" ! [remote rejected] a -> a (missing necessary objects)",
     "PUSH_REASON_NON_FAST_FORWARD"),
    ("remote: hook declined the push\n"
     " ! [remote rejected] a -> a (failed to update ref)",
     "PUSH_REASON_NON_FAST_FORWARD"),
    ("remote: Internal Server Error\n"
     " ! [remote rejected] a -> a (Internal Server Error)", "PUSH_REASON_SERVER"),
    (" ! [remote rejected] a -> a (failed)", "PUSH_REASON_SERVER"),
    ("remote: Internal Server Error\n"
     " ! [remote rejected] a -> a (pre-receive hook declined)",
     "PUSH_REASON_SERVER"),
    ("fatal: unable to access '../origin.git': could not resolve host",
     "PUSH_REASON_NETWORK"),
])
def test_ac1_classify_push_failure_hook_sign_bounds_and_order(stderr, expected):
    """Классификатор отличает отказ хука от прочих причин на переборе образцов.

    Отказ хука (`[remote rejected] … (… hook declined)` в любом регистре) —
    «отказ серверной проверки»; локальный отказ git и признаки 5xx
    проверяются раньше признака хука; слова `hook declined` вне скобок строки
    `[remote rejected]` и иной текст в скобках признаком не считаются.

    Ловит мутацию: признак хука проверяется раньше локального отказа git
    (строка `[rejected] … (fetch first)` рядом с отказом хука даёт «отказ
    серверной проверки» вместо non-fast-forward) или раньше признаков 5xx
    (`Internal Server Error` с отказом хука — не «сервер»); признак ищется
    подстрокой `hook` в любом месте текста (`remote: hook declined the push`
    с `(failed to update ref)` — не non-fast-forward); ветка хука убрана
    (образец `HOOK` снова non-fast-forward); признак сверяется с
    неприведённым текстом (`Pre-Receive Hook Declined` — non-fast-forward).
    """
    assert hasattr(artifact_branch, "classify_push_failure"), \
        "публичного classify_push_failure ещё нет"
    assert hasattr(artifact_branch, "PUSH_REASON_HOOK"), \
        "константы PUSH_REASON_HOOK ещё нет"
    assert artifact_branch.PUSH_REASON_HOOK == "отказ серверной проверки"
    want = getattr(artifact_branch, expected)
    got = artifact_branch.classify_push_failure(stderr)
    assert got == want, f"{stderr!r}: {got!r} вместо {want!r}"


@pytest.mark.parametrize("stderr, expected", [
    (HOOK, "=== COMMIT REJECTED ===; Error: commit author does not match "
           "the pushing account; pre-receive hook declined"),
    (" ! [remote rejected] a -> a (pre-receive hook declined)\n"
     " ! [remote rejected] b -> b (hook declined)",
     "pre-receive hook declined; hook declined"),
    ("remote: a\nremote: \nremote: b", "a; b"),
])
def test_ac2_hook_refusal_text_exact(stderr, expected):
    """Текст сервера собирается из строк `remote:` и скобок `[remote rejected]`.

    Строки `remote:` берутся без префикса и краевых пробелов, пустые
    пропускаются; затем — текст в скобках каждой строки отказа по порядку;
    всё соединено через `; `.

    Ловит мутацию: префикс `remote:` или хвостовые пробелы остаются в итоге
    образца `HOOK`; текст в скобках не добавлен или берётся только из первой
    строки отказа (итог без `hook declined`); пустая строка `remote:` даёт
    пустой элемент или при отсутствии строки `[remote rejected]`
    добавляется пустая часть — итог не равен `a; b`.
    """
    assert hasattr(artifact_branch, "hook_refusal_text"), \
        "hook_refusal_text ещё нет"
    assert artifact_branch.hook_refusal_text(stderr) == expected


def test_ac2_hook_refusal_text_truncated_to_500():
    """Длинный текст сервера (40 строк `remote:` по 30 знаков) обрезается ровно до 500 знаков.

    Ловит мутацию: обрезки нет — итог длиной 1278 знаков; обрезка
    применена до соединения элементов или иным пределом — длина не 500.
    """
    assert hasattr(artifact_branch, "hook_refusal_text"), \
        "hook_refusal_text ещё нет"
    stderr = "\n".join("remote: " + "x" * 30 for _ in range(40))
    assert len(artifact_branch.hook_refusal_text(stderr)) == 500


def test_ac3_hook_refusal_journal_has_server_text_and_no_git(monkeypatch,
                                                            journal_calls,
                                                            tmp_path):
    """Запись отказа хука — одна строка с текстом сервера и советом, без процесса git.

    `store` заглушен записью в список; запуск процессов модуля `gitcmd`
    (`gitcmd.subprocess.run` — тот же модуль `subprocess`, что увидел бы и
    собственный вызов `artifact_branch`) — заглушка-провал, отмечающая
    каждый вызов.

    Ловит мутацию: отказ хука журналируется веткой non-fast-forward —
    зовутся `gitcmd.branch_head_sha`/`remote_branch_sha` (заглушка процесса
    отмечает вызов git) и в тексте появляются «origin sha» и «свести
    merge-коммитом»; текст сервера не попадает в запись (вместо
    `hook_refusal_text(HOOK)` — сырой stderr или ничего).
    """
    assert hasattr(artifact_branch, "journal_push_outcome"), \
        "публичного journal_push_outcome ещё нет"
    assert hasattr(artifact_branch, "hook_refusal_text"), \
        "hook_refusal_text ещё нет"
    assert hasattr(artifact_branch, "PUSH_HOOK_ADVICE"), \
        "PUSH_HOOK_ADVICE ещё нет"
    spawned = []

    def no_process(*args, **kwargs):
        spawned.append(args)
        raise AssertionError(f"запись отказа хука запустила процесс: {args!r}")

    with monkeypatch.context() as patched:
        patched.setattr(gitcmd.subprocess, "run", no_process)
        artifact_branch.journal_push_outcome(
            TASK, artifact_branch.branch_name(TASK), False,
            artifact_branch.PUSH_REASON_HOOK, HOOK, tmp_path / "repo")

    assert spawned == []
    assert len(journal_calls) == 1, journal_calls
    action, detail = journal_calls[0]
    assert action == FAILED_ACTION
    expected = (f"{artifact_branch.PUSH_REASON_HOOK}: "
                f"{artifact_branch.hook_refusal_text(HOOK)} — "
                f"{artifact_branch.PUSH_HOOK_ADVICE}")
    assert detail == expected
    for word in ("свести", "merge", "origin sha"):
        assert word not in detail.lower(), f"в записи есть «{word}»: {detail}"
    for word in ("свести", "merge", "force"):
        assert word not in artifact_branch.PUSH_HOOK_ADVICE.lower(), \
            f"в совете есть «{word}»"


@pytest.mark.parametrize("codes, since, hit", [
    ("H X H", 2, True),
    ("H H", 1, True),
    ("H H", 2, False),
    ("H OK H", 0, False),
    ("H N H", 0, False),
    ("H", 0, False),
    ("", 0, False),
])
def test_ac4_repeated_hook_refusal_over_journal_rows(codes, since, hit):
    """Повтор отказа хука признаётся по двум последним исходам отправки.

    `H` — отказ «отказ серверной проверки: …» (тексты сервера у каждого `H`
    свои), `OK` — успех отправки, `N` — отказ non-fast-forward, `X` —
    посторонняя запись журнала. Ожидается `detail` последнего `H` либо
    `None`.

    Ловит мутацию: `since` не учитывается (`[H, H]`, `since=2` даёт отказ);
    успех или другой отказ между двумя отказами хука не сбрасывает счёт
    (`[H, OK, H]`/`[H, N, H]` дают отказ); хватает одного отказа (`[H]`
    даёт отказ); посторонняя запись разрывает пару (`[H, X, H]` — `None`).
    """
    assert hasattr(artifact_branch, "repeated_hook_refusal"), \
        "repeated_hook_refusal ещё нет"
    assert hasattr(artifact_branch, "PUSH_REASON_HOOK"), \
        "PUSH_REASON_HOOK ещё нет"
    rows = []
    for number, code in enumerate(codes.split()):
        if code == "H":
            rows.append({"action": FAILED_ACTION,
                         "detail": f"{artifact_branch.PUSH_REASON_HOOK}: "
                                   f"сервер, ответ №{number}"})
        elif code == "OK":
            rows.append({"action": OK_ACTION,
                         "detail": "push артефактной ветки x — успех"})
        elif code == "N":
            rows.append({"action": FAILED_ACTION,
                         "detail": "non-fast-forward: ! [rejected] (fetch first)"})
        else:
            rows.append({"action": "agent run finished", "detail": "rc=0"})
    got = artifact_branch.repeated_hook_refusal(rows, since)
    expected = rows[-1]["detail"] if hit else None
    assert got == expected, f"{codes!r}, since={since}: {got!r}"


def test_ac6_non_fast_forward_journal_unchanged(monkeypatch, journal_calls,
                                                 tmp_path):
    """Отказ `fetch first` по-прежнему журналируется с парой sha и советом свести историю.

    Ловит мутацию: ветка хука поглотила non-fast-forward — запись несёт
    совет хука или выходит без «локальный sha aaa, origin sha bbb»; совет
    «свести merge-коммитом» пропал из записи non-fast-forward.
    """
    assert hasattr(artifact_branch, "journal_push_outcome"), \
        "публичного journal_push_outcome ещё нет"
    monkeypatch.setattr(gitcmd, "branch_head_sha", lambda *a, **k: "aaa")
    monkeypatch.setattr(gitcmd, "remote_branch_sha", lambda *a, **k: "bbb")
    stderr = (" ! [rejected]        a -> a (fetch first)\n"
              "error: failed to push some refs")
    artifact_branch.journal_push_outcome(
        TASK, artifact_branch.branch_name(TASK), False,
        artifact_branch.PUSH_REASON_NON_FAST_FORWARD, stderr, tmp_path / "repo")

    assert len(journal_calls) == 1, journal_calls
    action, detail = journal_calls[0]
    assert action == FAILED_ACTION
    assert detail.startswith(artifact_branch.PUSH_REASON_NON_FAST_FORWARD)
    assert "локальный sha aaa, origin sha bbb" in detail
    assert detail.endswith("— свести merge-коммитом")
