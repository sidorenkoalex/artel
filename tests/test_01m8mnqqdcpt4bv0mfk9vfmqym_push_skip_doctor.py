"""Строка `project-artifacts-push-<проект>` у записи под белым списком отправок: `skip` без пробной отправки и без оповещения; в процессе роли — прежний пропуск роли.

Группа: долгоживущий
Красен до реализации: у записи `merge_gate: target-human` строка запускает `git push --dry-run` через `gitcmd`, единая точка отправки отказывает флагу `--dry-run` и заводит оповещение `branch_push_whitelist`, строка — `fail` «пробный push … отказан» (с клоном) либо `fail` «клона нет» (без клона), а функции `artifacts_push_skip_reason` нет; тест процесса роли (AC-3) зелёный с рождения — пропуск роли уже стоит раньше отправки, тест держит его.

Связка, которую держит файл: «запись проекта в `targets.yaml` песочницы —
`project_checks.project_entry_checks` — `gitcmd.git` (единая точка
отправки) — оповещения БД песочницы». Песочница — `initialized_tmp_root`
(пути `config` во временном каталоге, своя БД, связка ключей —
`tests.sandbox.fake_keychain_token`); внешние процессы, кроме локальных
(`git` без сети, интерпретатор), получают отказ запуска. Шпион стоит на
уровне вызова git пульта: обёртка `gitcmd.git` записывает каждый вызов и
передаёт его настоящей функции (так единая точка отправки работает
по-настоящему и её оповещение видно в БД песочницы); второй шпион —
подмена `subprocess.run`/`Popen` — записывает запуски `git` с подкомандой
отправки мимо `gitcmd`. Признак процесса роли задаёт тест подменой
`runner.in_role_environment`. Клон проекта — локальный репозиторий git
(`tests.sandbox.make_project_repo`) либо его отсутствие.

Имена проектов, базовые ветки и ветки отправки порождаются модулем
`random` при каждом запуске; зерно печатается и входит в текст провала.
"""
import os
import random
import subprocess
import sys
from pathlib import Path

import pytest

from orchestrator import config, doctor, repo_context, runner, store, targets
from tests.sandbox import artel_target_entry, make_project_repo

pytestmark = pytest.mark.size("medium")

LETTERS = "abcdefghijkmnopqrstuvwxyz"
NETWORK_GIT = {"clone", "fetch", "push", "pull", "ls-remote", "send-pack"}
PUSH_WORDS = {"push", "send-pack"}
WHITELIST_SOURCE = "branch_push_whitelist"
ROLE_SKIP_TEXT = "пропуск: только в сессии Оператора (процесс роли)"


def word(rng: random.Random, prefix: str, size: int = 7) -> str:
    return prefix + "".join(rng.choice(LETTERS) for _ in range(size))


def git_words(argv) -> list | None:
    """Слова запуска `git` (без имени программы) либо `None` — запуск не git."""
    if not isinstance(argv, (list, tuple)) or not argv:
        return None
    words = [os.fsdecode(a) for a in argv]
    return words[1:] if Path(words[0]).name == "git" else None


@pytest.fixture
def seed():
    value = random.randrange(1 << 30)
    print(f"зерно: {value}")
    return value


class Spies:
    """Записи шпионов: вызовы `gitcmd.git` и запуски git-процессов с отправкой."""

    def __init__(self):
        self.gitcmd_calls: list = []
        self.process_pushes: list = []

    def pushes(self) -> list:
        return ([c for c in self.gitcmd_calls if PUSH_WORDS & set(c)]
                + self.process_pushes)


@pytest.fixture
def spies(initialized_tmp_root, monkeypatch):
    """Шпионы git; внешние процессы не запускаются; процесс — Оператора."""
    found = Spies()
    real_run, real_popen = subprocess.run, subprocess.Popen
    real_git = doctor.gitcmd.git

    def local(argv) -> bool:
        words = git_words(argv)
        if words is not None:
            if PUSH_WORDS & set(words):
                found.process_pushes.append(words)
            return not NETWORK_GIT & set(words)
        if not isinstance(argv, (list, tuple)) or not argv:
            return False
        first = os.fsdecode(argv[0])
        return Path(first).name == "ps" or Path(first).name.startswith("python") \
            or first == sys.executable

    def run(argv, *args, **kwargs):
        if local(argv):
            return real_run(argv, *args, **kwargs)
        empty = b"" if not (kwargs.get("text") or kwargs.get("encoding")
                            or kwargs.get("universal_newlines")) else ""
        return subprocess.CompletedProcess(argv, 127, empty, empty)

    def popen(argv, *args, **kwargs):
        if local(argv):
            return real_popen(argv, *args, **kwargs)
        raise FileNotFoundError(f"песочница: внешний процесс {argv!r} не запускается")

    def git(*args, **kwargs):
        found.gitcmd_calls.append([str(a) for a in args])
        return real_git(*args, **kwargs)

    monkeypatch.setattr(subprocess, "run", run)
    monkeypatch.setattr(subprocess, "Popen", popen)
    monkeypatch.setattr(doctor.gitcmd, "git", git)
    monkeypatch.setattr(runner, "in_role_environment", lambda env=None: False)
    return found


class Scene:
    """Запись внешнего проекта с `merge_gate: target-human` в `targets.yaml` песочницы."""

    def __init__(self, seed: int, clone: bool):
        self.seed = seed
        self.rng = random.Random(seed)
        self.name = word(self.rng, "p")
        self.base = word(self.rng, "base-", 5)
        lines = [f"  {self.name}:", "    forge: github",
                 f"    url: https://localhost/team/{self.name}",
                 f"    base: {self.base}", f"    token_slot: {self.name}-token",
                 "    no_paths: [.github/workflows/]", "    project_skills: []",
                 "    merge_gate: target-human"]
        text = "targets:\n" + artel_target_entry()
        config.TARGETS.write_text(text.rstrip("\n") + "\n" + "\n".join(lines) + "\n",
                                  encoding="utf-8")
        self.clone = (make_project_repo(self.name, origin=False) if clone
                      else repo_context.clone_path(self.name))
        self.entry = dict(targets.target(self.name))

    def push_line(self):
        checks = doctor.project_checks.project_entry_checks(self.name, self.entry)
        by_name = {c.name: c for c in checks}
        return by_name.get(f"project-artifacts-push-{self.name}"), checks


def whitelist_alerts() -> list:
    return [dict(row) for row in store.open_alerts(store.db())
            if row["source"] == WHITELIST_SOURCE]


@pytest.mark.parametrize("clone", [True, False], ids=["клон есть", "клона нет"])
def test_ac2_whitelisted_project_skips_push_probe(spies, seed, clone):
    """Процесс Оператора, запись `target-human`: строка пробной отправки — `skip` с причиной правила, без отправки и без оповещения.

    Сценарий: в `targets.yaml` песочницы — запись внешнего проекта со
    случайным именем и `merge_gate: target-human`; (а) клон проекта —
    локальный репозиторий git, (б) каталога клона нет. Признак процесса
    роли снят. Строки получены `project_checks.project_entry_checks(name,
    entry)`. Строка `project-artifacts-push-<проект>` — статус `skip`,
    текст равен `project_checks.artifacts_push_skip_reason(entry)` на той
    же записи; шпион `gitcmd.git` и шпион процессов не видели ни одного
    вызова git с подкомандой `push`; в БД песочницы нет оповещения
    источника `branch_push_whitelist`.

    Ловит мутацию: проверка по-прежнему запускает пробную отправку (шпион
    `gitcmd.git` видит `push`, единая точка отправки отказывает `--dry-run`
    и заводит оповещение `branch_push_whitelist`); строка остаётся `fail`;
    проверка наличия клона стоит раньше решения о пропуске (случай «клона
    нет» даёт `fail` «клона нет»); текст строки расходится с выводом
    `artifacts_push_skip_reason`.
    """
    sc = Scene(seed, clone)
    line, checks = sc.push_line()
    shown = "\n".join(f"[{c.status}] {c.name}: {c.detail}" for c in checks)
    note = (f"зерно: {seed}; проект {sc.name}; клон {clone}; отправки "
            f"{spies.pushes()}; оповещения {whitelist_alerts()}\n{shown}")
    assert line is not None, note
    assert line.status == "skip", note
    assert line.detail == doctor.project_checks.artifacts_push_skip_reason(sc.entry), note
    assert spies.pushes() == [], note
    assert whitelist_alerts() == [], note


@pytest.mark.parametrize("clone", [True, False], ids=["клон есть", "клона нет"])
def test_ac3_role_process_keeps_role_skip(spies, monkeypatch, seed, clone):
    """Процесс роли, запись `target-human`: строка пробной отправки — прежний пропуск роли, отправки нет.

    Сценарий: та же запись внешнего проекта с `merge_gate: target-human`
    (клон есть / клона нет); `runner.in_role_environment` истинно. Строка
    `project-artifacts-push-<проект>` из `project_entry_checks` — статус
    `skip`, текст ровно «пропуск: только в сессии Оператора (процесс
    роли)»; шпион `gitcmd.git` и шпион процессов не видели вызова git с
    подкомандой `push`.

    Ловит мутацию: новый пропуск белого списка проверяется раньше признака
    роли и подменил пропуск роли (текст строки — причина белого списка, а
    не `ROLE_SKIP`); в процессе роли запускается пробная отправка (шпион
    видит `push`).
    """
    sc = Scene(seed, clone)
    monkeypatch.setattr(runner, "in_role_environment", lambda env=None: True)
    line, checks = sc.push_line()
    shown = "\n".join(f"[{c.status}] {c.name}: {c.detail}" for c in checks)
    note = (f"зерно: {seed}; проект {sc.name}; клон {clone}; отправки "
            f"{spies.pushes()}\n{shown}")
    assert line is not None, note
    assert line.status == "skip", note
    assert line.detail == ROLE_SKIP_TEXT, note
    assert spies.pushes() == [], note
