"""Выбор текста карты для брифа при сверке свежести: AC-1–AC-4.

Группа: разовый
Красен до реализации: в базе нет `codebase_map.build_text` и `brief.reset_map_build_cache` — первая строка каждого теста `assert hasattr(...)` падает провалом проверки.

Критерии AC-1–AC-4 SPEC описывают новое поведение, долгоживущим сторожем
которого по мандату Оператора (ANSWER-1) становятся правленые функции
`tests/test_brief.py::FreshMapTextTest`; их правит разработчик (ADR-0033,
А7а), а этот файл покрывает критерии разовыми тестами того же поведения
на песочнице `TmpRootTest` без настоящего git: `gitcmd.git` подменён
заглушкой, отвечающей на `diff` путями расхождения и на `rev-parse`
фиксированным sha.

Валидировано временным стабом реализации (сборка в памяти, сверка
содержимым, кэш по (корень, sha)): все тесты зелёные, стаб удалён.
"""
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _brief_map import (COMMITTED_MAP, MAP_REL, STALE_NOTE, STALE_PATH,  # noqa: E402
                        TASK, map_alerts, recording_git, seed_unit_pult)
from orchestrator import brief, config, gitcmd, store  # noqa: E402
from scripts import codebase_map  # noqa: E402
from tests.sandbox import disk_backed_ls_tree_files, disk_backed_show  # noqa: E402

HEAD_SHA = "1234567890abcdef1234567890abcdef12345678"


@pytest.fixture
def pult(tmp_root, monkeypatch):
    """Главная копия пульта песочницы со стухшей по git картой."""
    seed_unit_pult(tmp_root.root)
    monkeypatch.setattr(gitcmd, "show", disk_backed_show)
    monkeypatch.setattr(gitcmd, "ls_tree_files", disk_backed_ls_tree_files)
    return tmp_root


def stale_responses(sha_answer=(0, HEAD_SHA + "\n", "")) -> dict:
    return {"diff": (0, STALE_PATH + "\n", ""), "rev-parse": sha_answer}


def test_ac1_stale_map_is_built_in_memory_without_write_or_checkout(pult, monkeypatch):
    """Стухшая карта: бриф получает построенный в памяти текст, файл и git не тронуты.

    Сценарий: сверка по git находит расхождение, `rev-parse HEAD` отвечает
    фиксированным sha, содержимое построенной карты отличается от
    закоммиченной. `brief.fresh_map_text` возвращает текст
    `codebase_map.build_text(config.ROOT, sha)` без пометки; байты
    `docs/codebase-map.md` в корне песочницы до и после равны; среди
    вызовов git нет `checkout`; шпион `subprocess.run` не зван.

    Ловит мутацию: сборка снова идёт генератором дочерним процессом
    (`subprocess.run` зван, текст — закоммиченный с пометкой) или файл
    карты пишется и откатывается `git checkout --` (вызов `checkout` в
    журнале заглушки).
    """
    assert hasattr(codebase_map, "build_text"), "функции codebase_map.build_text ещё нет"
    assert hasattr(codebase_map, "content_without_sha"), \
        "функции codebase_map.content_without_sha ещё нет"
    assert hasattr(brief, "reset_map_build_cache"), "функции brief.reset_map_build_cache ещё нет"
    brief.reset_map_build_cache()
    calls: list = []
    runs: list = []

    def run_spy(cmd, *args, **kwargs):
        runs.append(cmd)
        return subprocess.CompletedProcess(cmd, 1, "", "шпион subprocess.run")

    monkeypatch.setattr(gitcmd, "git", recording_git(stale_responses(), calls))
    monkeypatch.setattr(subprocess, "run", run_spy)
    map_path = config.ROOT / MAP_REL
    before = map_path.read_bytes()

    text = brief.fresh_map_text(store.db(), TASK)

    expected = codebase_map.build_text(config.ROOT, HEAD_SHA)
    assert (codebase_map.content_without_sha(expected)
            != codebase_map.content_without_sha(COMMITTED_MAP)), \
        "песочница: построенная карта совпала с закоммиченной по содержимому"
    assert text == expected
    assert STALE_NOTE not in text
    assert map_path.read_bytes() == before
    assert [c for c in calls if c and c[0] == "checkout"] == []
    assert runs == []


def test_ac2_text_is_chosen_by_content_without_sha(pult, monkeypatch):
    """Стухшая карта: отличие содержимого — построенный текст, отличие только в sha — закоммиченный.

    Сценарий: `codebase_map.build_text` подменён фиксированным текстом.
    Первый случай — текст с другим содержимым: бриф получает его. Второй
    случай после `brief.reset_map_build_cache()` — текст отличается от
    закоммиченного только строкой `built_at_sha`: бриф получает
    закоммиченный текст байт в байт.

    Ловит мутацию: сверки содержимым нет — во втором случае бриф получает
    построенный текст с новым `built_at_sha`; сравнение учитывает строку
    `built_at_sha` — тот же исход; сверка инвертирована — в первом случае
    бриф получает закоммиченный текст.
    """
    assert hasattr(codebase_map, "build_text"), "функции codebase_map.build_text ещё нет"
    assert hasattr(brief, "reset_map_build_cache"), "функции brief.reset_map_build_cache ещё нет"
    built = {"text": ""}
    monkeypatch.setattr(codebase_map, "build_text", lambda root, sha: built["text"])
    monkeypatch.setattr(gitcmd, "git", recording_git(stale_responses(), []))

    brief.reset_map_build_cache()
    built["text"] = COMMITTED_MAP.replace("закоммиченная карта песочницы",
                                          "построенная карта с новым модулем")
    first = brief.fresh_map_text(store.db(), TASK)

    brief.reset_map_build_cache()
    built["text"] = COMMITTED_MAP.replace(
        COMMITTED_MAP.split("\n")[1], f"built_at_sha: {HEAD_SHA}")
    assert built["text"] != COMMITTED_MAP, "песочница: строка built_at_sha не заменена"
    second = brief.fresh_map_text(store.db(), TASK)

    assert first == COMMITTED_MAP.replace("закоммиченная карта песочницы",
                                          "построенная карта с новым модулем")
    assert second == COMMITTED_MAP


@pytest.mark.parametrize("case", ["build_raises", "rev_parse_fails",
                                  "rev_parse_empty"])
def test_ac3_failure_gives_committed_map_with_note_and_alert(pult, monkeypatch, case):
    """Ветка сбоя: закоммиченная карта с пометкой «КАРТА НЕАКТУАЛЬНА» и алерт `brief.codebase_map`.

    Сценарий: карта стухла по git. `build_raises` — `build_text` бросает
    исключение с фиксированным текстом: бриф получает закоммиченную карту,
    пометку с путём расхождения, алерт несёт текст исключения.
    `rev_parse_fails` / `rev_parse_empty` — `rev-parse HEAD` отвечает
    ненулевым кодом либо нулевым с пустым выводом: бриф получает
    закоммиченную карту байт в байт после пометки, алерт заведён, шпион
    `build_text` не зван.

    Ловит мутацию: исключение сборки проглочено и карта отдана без пометки
    и алерта; исключение уронило сборку брифа; отказ или пустой вывод
    `rev-parse HEAD` проигнорирован — карта строится (шпион зван) от
    пустого sha без пометки и алерта.
    """
    assert hasattr(codebase_map, "build_text"), "функции codebase_map.build_text ещё нет"
    assert hasattr(brief, "reset_map_build_cache"), "функции brief.reset_map_build_cache ещё нет"
    brief.reset_map_build_cache()
    failure = "стенд: сборка карты упала 7341"
    builds: list = []

    def build(root, sha):
        builds.append((root, sha))
        if case == "build_raises":
            raise RuntimeError(failure)
        return "---\nbuilt_at_sha: x\n---\n\nкарта шпиона\n"

    sha_answer = {"build_raises": (0, HEAD_SHA + "\n", ""),
                  "rev_parse_fails": (128, "", "fatal: стенд: HEAD не прочитан"),
                  "rev_parse_empty": (0, "", "")}[case]
    monkeypatch.setattr(codebase_map, "build_text", build)
    monkeypatch.setattr(gitcmd, "git", recording_git(stale_responses(sha_answer), []))
    conn = store.db()

    text = brief.fresh_map_text(conn, TASK)

    assert text.endswith(COMMITTED_MAP), f"{case}: не закоммиченная карта:\n{text}"
    note = text[:-len(COMMITTED_MAP)]
    assert STALE_NOTE in note, f"{case}: нет пометки:\n{text}"
    alerts_found = map_alerts(conn)
    assert alerts_found, f"{case}: алерта brief.codebase_map нет"
    if case == "build_raises":
        assert STALE_PATH in note, f"нет пути расхождения в пометке:\n{note}"
        assert any(failure in message for _source, message in alerts_found), alerts_found
    else:
        assert builds == [], f"{case}: сборка карты звана: {builds}"


def test_ac4_fresh_map_is_not_built(pult, monkeypatch):
    """Расхождения по git нет: `codebase_map.build_text` не зван, бриф получает файл как есть.

    Сценарий: заглушка git отвечает на `diff --name-only` пустым выводом
    (расхождения нет), на `rev-parse` — фиксированным sha; шпион
    `build_text` записывает вызовы.

    Ловит мутацию: карта строится на каждой сборке брифа (развилка по
    свежести стоит после сборки) — шпион зван.
    """
    assert hasattr(codebase_map, "build_text"), "функции codebase_map.build_text ещё нет"
    assert hasattr(brief, "reset_map_build_cache"), "функции brief.reset_map_build_cache ещё нет"
    brief.reset_map_build_cache()
    builds: list = []

    def build(root, sha):
        builds.append((root, sha))
        return "---\nbuilt_at_sha: x\n---\n\nкарта шпиона\n"

    monkeypatch.setattr(codebase_map, "build_text", build)
    monkeypatch.setattr(gitcmd, "git", recording_git(
        {"diff": (0, "", ""), "rev-parse": (0, HEAD_SHA + "\n", "")}, []))

    text = brief.fresh_map_text(store.db(), TASK)

    assert builds == []
    assert text == COMMITTED_MAP
