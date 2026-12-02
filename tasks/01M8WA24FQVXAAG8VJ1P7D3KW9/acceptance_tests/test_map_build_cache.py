"""Кэш сборки карты по HEAD главной копии на время процесса: AC-7.

Группа: разовый
Красен до реализации: в базе нет `brief.reset_map_build_cache` и `codebase_map.build_text` — первые строки тестов `assert hasattr(...)` падают провалом проверки.

Песочница `TmpRootTest` без настоящего git: заглушка `gitcmd.git` отвечает
на `diff` путём расхождения (карта стухла), на `rev-parse` — sha из
изменяемого словаря (смена HEAD между вызовами). `codebase_map.build_text`
подменён счётчиком: текст несёт sha и по содержимому отличается от
закоммиченной карты, поэтому бриф получает именно построенный текст.

Валидировано временным стабом реализации: тесты зелёные, стаб удалён.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from _brief_map import (STALE_NOTE, STALE_PATH, TASK, recording_git,  # noqa: E402
                        seed_unit_pult)
from orchestrator import brief, gitcmd, store  # noqa: E402
from scripts import codebase_map  # noqa: E402
from tests.sandbox import disk_backed_ls_tree_files, disk_backed_show  # noqa: E402

SHA_ONE = "1111111111111111111111111111111111111111"
SHA_TWO = "2222222222222222222222222222222222222222"


def built_for(sha: str) -> str:
    return f"---\nbuilt_at_sha: {sha}\n---\n\n# Карта, построенная при {sha}\n"


@pytest.fixture
def pult(tmp_root, monkeypatch):
    """Главная копия пульта песочницы со стухшей по git картой."""
    seed_unit_pult(tmp_root.root)
    monkeypatch.setattr(gitcmd, "show", disk_backed_show)
    monkeypatch.setattr(gitcmd, "ls_tree_files", disk_backed_ls_tree_files)
    return tmp_root


def test_ac7_same_head_builds_once_new_head_builds_again(pult, monkeypatch):
    """Два вызова при одном HEAD строят карту один раз, после смены HEAD — второй раз.

    Сценарий: после `brief.reset_map_build_cache()` два вызова
    `brief.fresh_map_text` при HEAD `SHA_ONE` — сборка звана один раз, оба
    раза бриф получает текст этой сборки; HEAD сменился на `SHA_TWO` —
    третий вызов строит заново и отдаёт текст нового HEAD.

    Ловит мутацию: кэша нет (или он сбрасывается на каждой сборке) —
    после двух вызовов при одном HEAD сборок две; ключ кэша без HEAD —
    при новом HEAD отдан старый текст и новой сборки нет.
    """
    assert hasattr(brief, "reset_map_build_cache"), "функции brief.reset_map_build_cache ещё нет"
    assert hasattr(codebase_map, "build_text"), "функции codebase_map.build_text ещё нет"
    brief.reset_map_build_cache()
    builds: list = []

    def build(root, sha):
        builds.append(sha)
        return built_for(sha)

    responses = {"diff": (0, STALE_PATH + "\n", ""),
                 "rev-parse": (0, SHA_ONE + "\n", "")}
    monkeypatch.setattr(codebase_map, "build_text", build)
    monkeypatch.setattr(gitcmd, "git", recording_git(responses, []))
    conn = store.db()

    first = brief.fresh_map_text(conn, TASK)
    second = brief.fresh_map_text(conn, TASK)
    assert builds == [SHA_ONE], f"при одном HEAD сборки: {builds}"
    assert first == second == built_for(SHA_ONE)

    responses["rev-parse"] = (0, SHA_TWO + "\n", "")
    third = brief.fresh_map_text(conn, TASK)
    assert builds == [SHA_ONE, SHA_TWO], f"после смены HEAD сборки: {builds}"
    assert third == built_for(SHA_TWO)


def test_ac7_failed_build_is_not_cached(pult, monkeypatch):
    """Сбой сборки не кэшируется: следующий вызов при том же HEAD строит снова.

    Сценарий: после `brief.reset_map_build_cache()` первая сборка при HEAD
    `SHA_ONE` бросает исключение — бриф получает пометку «КАРТА
    НЕАКТУАЛЬНА»; второй вызов при том же HEAD строит карту заново и
    отдаёт её текст без пометки.

    Ловит мутацию: сбой положен в кэш — второй вызов не строит (сборка
    одна) и снова отдаёт пометку.
    """
    assert hasattr(brief, "reset_map_build_cache"), "функции brief.reset_map_build_cache ещё нет"
    assert hasattr(codebase_map, "build_text"), "функции codebase_map.build_text ещё нет"
    brief.reset_map_build_cache()
    builds: list = []

    def build(root, sha):
        builds.append(sha)
        if len(builds) == 1:
            raise RuntimeError("стенд: первая сборка упала")
        return built_for(sha)

    monkeypatch.setattr(codebase_map, "build_text", build)
    monkeypatch.setattr(gitcmd, "git", recording_git(
        {"diff": (0, STALE_PATH + "\n", ""),
         "rev-parse": (0, SHA_ONE + "\n", "")}, []))
    conn = store.db()

    failed = brief.fresh_map_text(conn, TASK)
    assert STALE_NOTE in failed
    again = brief.fresh_map_text(conn, TASK)

    assert builds == [SHA_ONE, SHA_ONE], f"сборки: {builds}"
    assert again == built_for(SHA_ONE)
