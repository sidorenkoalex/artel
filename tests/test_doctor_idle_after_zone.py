"""Диагностика отсутствия продолжения после ожидания зоны.

Группа: долгоживущий
Красен до реализации: модуль idle_after_zone отсутствует; AC-1–AC-6 падают на assert наличия поверхности.
Матрица H01–H59: чистое правило и две интеграции настоящей команды doctor.
"""
import builtins
import copy
import importlib.util
import io
import os
import sqlite3
import subprocess
import sys
from contextlib import contextmanager, redirect_stdout
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest import mock

import pytest

from orchestrator import auto, config, doctor, lease, liveness, store, zone_lock
from orchestrator.doctor import cli

A = "01K00000000000000000000000A"
B = "01K00000000000000000000000B"
STAMP = "2026-01-15 12:00:00Z"
STOP = "in_dev: потолок ожидания зоны исчерпан"
NORMAL = "in_dev: штатная остановка — команда stop"

@pytest.mark.parametrize('case, row', [('H01', {'target': 'artel', 'state': 'in_dev', 'paused': 0, 'history': 'stop', 'count': 1}),
 ('H02', {'target': None, 'state': 'in_dev', 'paused': 0, 'history': 'stop', 'count': 1}),
 ('H03', {'target': 'external', 'state': 'in_dev', 'paused': 0, 'history': 'stop', 'count': 0}),
 ('H04', {'target': 'artel', 'state': 'in_dev', 'paused': 1, 'history': 'stop', 'count': 0}),
 ('H05', {'target': 'artel', 'state': 'spec_writing', 'paused': 0, 'history': 'stop', 'count': 0}),
 ('H06', {'target': 'artel', 'state': 'spec_audit', 'paused': 0, 'history': 'stop', 'count': 0}),
 ('H07', {'target': 'artel', 'state': 'spec_gate', 'paused': 0, 'history': 'stop', 'count': 0}),
 ('H08', {'target': 'artel', 'state': 'tests_writing', 'paused': 0, 'history': 'stop', 'count': 0}),
 ('H09', {'target': 'artel', 'state': 'review', 'paused': 0, 'history': 'stop', 'count': 0}),
 ('H10', {'target': 'artel', 'state': 'verifying', 'paused': 0, 'history': 'stop', 'count': 0}),
 ('H11', {'target': 'artel', 'state': 'acceptance', 'paused': 0, 'history': 'stop', 'count': 0}),
 ('H12', {'target': 'artel', 'state': 'merge_gate', 'paused': 0, 'history': 'stop', 'count': 0}),
 ('H13',
  {'target': 'artel', 'state': 'awaiting_human', 'paused': 0, 'history': 'stop', 'count': 0}),
 ('H14', {'target': 'artel', 'state': 'escalated', 'paused': 0, 'history': 'stop', 'count': 0}),
 ('H15', {'target': 'artel', 'state': 'done', 'paused': 0, 'history': 'stop', 'count': 0}),
 ('H16', {'target': 'artel', 'state': 'killed', 'paused': 0, 'history': 'stop', 'count': 0}),
 ('H17', {'target': 'artel', 'state': 'in_dev', 'paused': 0, 'history': 'empty', 'count': 0}),
 ('H18', {'target': 'artel', 'state': 'in_dev', 'paused': 0, 'history': 'waiting', 'count': 0}),
 ('H19', {'target': 'artel', 'state': 'in_dev', 'paused': 0, 'history': 'interrupted', 'count': 0}),
 ('H20',
  {'target': 'artel', 'state': 'in_dev', 'paused': 0, 'history': 'other_reason', 'count': 0}),
 ('H21', {'target': 'artel', 'state': 'in_dev', 'paused': 0, 'history': 'twice', 'count': 1}),
 ('H55',
  {'target': 'artel',
   'state': 'in_dev',
   'paused': 0,
   'history': 'stop',
   'count': 1,
   'actor': 'operator'}),
 ('exact-action',
  {'target': 'artel', 'state': 'in_dev', 'paused': 0, 'history': 'note_stop', 'count': 0})])
def test_ac1_selection_and_exact_stop(case, row):
    """Каждый фильтр H01–H21 и штатный actor H55 проверяются независимо.

    Ловит мутацию: пропуск фильтра проекта, состояния, паузы или точной пары
    даёт лишнюю находку; отсечение NULL/operator теряет её, повтор STOP дублирует.
    Изменение входного словаря отличается от снимка до вызова.
    """
    assert importlib.util.find_spec("orchestrator.doctor.idle_after_zone") is not None, "модуля ещё нет"
    from orchestrator.doctor import idle_after_zone
    assert hasattr(idle_after_zone, "warnings"), "функции ещё нет"
    tasks = [dict(id=A, target=row["target"], state=row["state"], paused=row["paused"])]
    histories = {
        "stop": [(10, "auto остановлен", STOP)],
        "empty": [],
        "waiting": [(10, zone_lock.wait_enter_action("src/example.py", B, "in_dev"), "")],
        "interrupted": [(10, zone_lock.wait_interrupted_action("потолок ожидания зоны исчерпан", 15, B), "")],
        "other_reason": [(10, "auto остановлен", NORMAL)],
        "twice": [(20, "auto остановлен", STOP), (10, "auto остановлен", STOP)],
        "note_stop": [(10, "заметка", STOP)],
    }
    steps = [dict(id=n, task_id=A, actor=row.get("actor", "auto"), action=action,
                  detail=detail, ts=STAMP) for n, action, detail in histories[row["history"]]]
    live = []
    before = copy.deepcopy((tasks, steps, live))
    result = idle_after_zone.warnings(tasks, steps, live)
    assert isinstance(result, list), case
    assert [item["task_id"] for item in result] == [A] * row["count"], case
    assert all(item["status"] == "warn" for item in result), case
    assert all(item["detail"].count(A) == 1 for item in result), case
    assert (tasks, steps, live) == before, case


@pytest.mark.parametrize("stamp", ["2026-01-15 12:00:00Z", "9999-12-31 23:59:59Z"])
def test_ac1_stop_has_no_age_threshold(stamp):
    """Точная остановка достаточна без минимального возраста записи.

    Ловит мутацию: добавленный срок ожидания перед WARN скрывает остановку
    с будущей меткой; фиксированное далёкое будущее различает такой порог
    независимо от календаря прогона. Время не является условием правила AC-1.
    """
    assert importlib.util.find_spec("orchestrator.doctor.idle_after_zone") is not None, "модуля ещё нет"
    from orchestrator.doctor import idle_after_zone
    assert hasattr(idle_after_zone, "warnings"), "функции ещё нет"
    tasks = [dict(id=A, target="artel", state="in_dev", paused=0)]
    steps = [dict(id=10, task_id=A, actor="auto", action="auto остановлен", detail=STOP, ts=stamp)]
    result = idle_after_zone.warnings(tasks, steps, [])
    assert isinstance(result, list)
    assert [item["task_id"] for item in result] == [A]
    assert result[0]["status"] == "warn"


@pytest.mark.parametrize('case, actions, actor, expected', [('H22',
  [[10, 'auto остановлен', 'in_dev: потолок ожидания зоны исчерпан'],
   [11, 'auto остановлен', 'in_dev: штатная остановка — команда stop']],
  'auto',
  0),
 ('H23',
  [[11, 'auto остановлен', 'in_dev: потолок ожидания зоны исчерпан'],
   [10, 'auto остановлен', 'in_dev: штатная остановка — команда stop']],
  'auto',
  1),
 ('H24',
  [[10, 'auto остановлен', 'in_dev: потолок ожидания зоны исчерпан'], [11, 'auto старт', '']],
  'auto',
  0),
 ('H25',
  [[11, 'auto остановлен', 'in_dev: потолок ожидания зоны исчерпан'], [10, 'auto старт', '']],
  'auto',
  1),
 ('H26',
  [[10, 'auto остановлен', 'in_dev: потолок ожидания зоны исчерпан'], [11, 'цикл оборван', '']],
  'auto',
  0),
 ('H27',
  [[11, 'auto остановлен', 'in_dev: потолок ожидания зоны исчерпан'], [10, 'цикл оборван', '']],
  'auto',
  1),
 ('H28',
  [[10, 'auto остановлен', 'in_dev: потолок ожидания зоны исчерпан'], [11, 'state -> review', '']],
  'auto',
  0),
 ('H29',
  [[11, 'auto остановлен', 'in_dev: потолок ожидания зоны исчерпан'], [10, 'state -> review', '']],
  'auto',
  1),
 ('H30',
  [[10, 'auto остановлен', 'in_dev: потолок ожидания зоны исчерпан'],
   [11, 'state -> review', ''],
   [12, 'state -> in_dev', '']],
  'auto',
  0),
 ('H31',
  [[10, 'auto остановлен', 'in_dev: потолок ожидания зоны исчерпан'],
   [11, 'agent run started', ''],
   [12, 'agent run finished', '']],
  'auto',
  0),
 ('H32',
  [[10, 'agent run started', ''],
   [11, 'agent run finished', ''],
   [12, 'auto остановлен', 'in_dev: потолок ожидания зоны исчерпан']],
  'auto',
  1),
 ('H33',
  [[10, 'agent run started', ''],
   [11, 'auto остановлен', 'in_dev: потолок ожидания зоны исчерпан']],
  'auto',
  0),
 ('H34',
  [[10, 'auto остановлен', 'in_dev: потолок ожидания зоны исчерпан'],
   [11, 'заметка', 'состояние не менялось']],
  'auto',
  1),
 ('H56',
  [[10, 'auto остановлен', 'in_dev: потолок ожидания зоны исчерпан'],
   [11, 'auto старт', ''],
   [12, 'auto остановлен', 'in_dev: потолок ожидания зоны исчерпан']],
  'auto',
  1),
 ('H56-repeat',
  [[10, 'auto остановлен', 'in_dev: потолок ожидания зоны исчерпан'],
   [11, 'auto старт', ''],
   [12, 'auto остановлен', 'in_dev: потолок ожидания зоны исчерпан'],
   [13, 'auto остановлен', 'in_dev: потолок ожидания зоны исчерпан']],
  'auto',
  1),
 ('H22-operator',
  [[10, 'auto остановлен', 'in_dev: потолок ожидания зоны исчерпан'],
   [11, 'auto остановлен', 'in_dev: штатная остановка — команда stop']],
  'operator',
  0),
 ('H23-operator',
  [[11, 'auto остановлен', 'in_dev: потолок ожидания зоны исчерпан'],
   [10, 'auto остановлен', 'in_dev: штатная остановка — команда stop']],
  'operator',
  1),
 ('H24-operator',
  [[10, 'auto остановлен', 'in_dev: потолок ожидания зоны исчерпан'],
   [11, 'auto старт', 'состояние in_dev, лимит 30 шагов, pid 123']],
  'operator',
  0),
 ('H25-operator',
  [[11, 'auto остановлен', 'in_dev: потолок ожидания зоны исчерпан'],
   [10, 'auto старт', 'состояние in_dev, лимит 30 шагов, pid 123']],
  'operator',
  1),
 ('H26-operator',
  [[10, 'auto остановлен', 'in_dev: потолок ожидания зоны исчерпан'],
   [11, 'цикл оборван', 'RuntimeError: синтетический обрыв']],
  'operator',
  0),
 ('H27-operator',
  [[11, 'auto остановлен', 'in_dev: потолок ожидания зоны исчерпан'],
   [10, 'цикл оборван', 'RuntimeError: синтетический обрыв']],
  'operator',
  1)])
@pytest.mark.parametrize('order', ['original', 'reversed', 'rotated'])
def test_ac2_episode_order_and_restart(case, actions, actor, expected, order):
    """Равные ts и три подачи не меняют актуальность эпизода по числовому id.

    Ловит мутацию: сортировка по подаче, отмена до STOP либо только actor=auto
    меняют список ID; выбор первого STOP теряет восстановленный эпизод H56.
    """
    assert importlib.util.find_spec("orchestrator.doctor.idle_after_zone") is not None, "модуля ещё нет"
    from orchestrator.doctor import idle_after_zone
    assert hasattr(idle_after_zone, "warnings"), "функции ещё нет"
    tasks = [dict(id=A, target="artel", state="in_dev", paused=0)]
    steps = [dict(id=n, task_id=A, actor=actor, action=action, detail=detail, ts=STAMP)
             for n, action, detail in actions]
    if order == "reversed":
        steps = list(reversed(steps))
    elif order == "rotated":
        steps = steps[1:] + steps[:1]
    result = idle_after_zone.warnings(tasks, steps, [])
    assert isinstance(result, list), case
    assert [item["task_id"] for item in result] == [A] * expected, case
    assert len(result) == expected, case
    assert all(item["status"] == "warn" and item["detail"].count(A) == 1 for item in result), case


@pytest.mark.parametrize('action, detail', [('auto остановлен', 'in_dev: штатная остановка — команда stop'),
 ('auto старт', ''),
 ('цикл оборван', ''),
 ('state -> review', ''),
 ('agent run started', '')])
def test_ac2_other_task_does_not_cancel(action, detail):
    """Отменяющая запись B с большим id не относится к эпизоду A.

    Ловит мутацию: общий для задач последний эпизод скрывает находку A.
    """
    assert importlib.util.find_spec("orchestrator.doctor.idle_after_zone") is not None, "модуля ещё нет"
    from orchestrator.doctor import idle_after_zone
    assert hasattr(idle_after_zone, "warnings"), "функции ещё нет"
    tasks = [dict(id=t, target="artel", state="in_dev", paused=0) for t in (A, B)]
    steps = [dict(id=10, task_id=A, actor="auto", action="auto остановлен", detail=STOP, ts=STAMP),
             dict(id=11, task_id=B, actor="auto", action=action, detail=detail, ts=STAMP)]
    result = idle_after_zone.warnings(tasks, steps, [])
    assert [item["task_id"] for item in result] == [A]
    assert result[0]["status"] == "warn"


@pytest.mark.parametrize('case, row', [('H35', {'terminal': 'agent run finished', 'terminal_id': 6, 'live': False, 'count': 1}),
 ('H36', {'terminal': 'agent run FAILED', 'terminal_id': 6, 'live': False, 'count': 1}),
 ('H37', {'terminal': 'agent run TIMEOUT', 'terminal_id': 6, 'live': False, 'count': 1}),
 ('H38', {'terminal': 'agent run SKIPPED', 'terminal_id': 6, 'live': False, 'count': 1}),
 ('H39',
  {'terminal': 'шаг оборван смертью сессии test',
   'terminal_id': 6,
   'live': False,
   'count': 1,
   'actor': 'doctor',
   'detail': 'шаг id=5 (developer), старт 0: —',
   'start_actor': 'developer'}),
 ('H40',
  {'terminal': 'agent run finished',
   'terminal_id': 12,
   'live': False,
   'count': 1,
   'actor': 'developer',
   'start_actor': 'developer'}),
 ('H41', {'terminal': 'agent run finished', 'terminal_id': 4, 'live': False, 'count': 0}),
 ('H42', {'terminal': 'agent run FAILED', 'terminal_id': 4, 'live': False, 'count': 0}),
 ('H43', {'terminal': 'agent run TIMEOUT', 'terminal_id': 4, 'live': False, 'count': 0}),
 ('H44', {'terminal': 'agent run SKIPPED', 'terminal_id': 4, 'live': False, 'count': 0}),
 ('H45',
  {'terminal': 'шаг оборван смертью сессии test',
   'terminal_id': 4,
   'live': False,
   'count': 0,
   'actor': 'doctor',
   'detail': 'шаг id=5 (developer), старт 0: —',
   'start_actor': 'developer'}),
 ('H46', {'terminal': 'заметка', 'terminal_id': 6, 'live': False, 'count': 0}),
 ('H47', {'terminal': None, 'terminal_id': 6, 'live': False, 'count': 0}),
 ('H48', {'terminal': 'agent run finished', 'terminal_id': 6, 'live': True, 'count': 0})])
@pytest.mark.parametrize('reverse', [False, True])
def test_ac3_terminal_order_and_live_lease(case, row, reverse):
    """Закрытие старта №5 требует подходящего терминала после него, аренда запрещает сигнал.

    Ловит мутацию: терминал до старта либо заметка закрывают шаг; непризнание
    FAILED/TIMEOUT/SKIPPED/doctor теряет находку, игнорирование lease добавляет её.
    """
    assert importlib.util.find_spec("orchestrator.doctor.idle_after_zone") is not None, "модуля ещё нет"
    from orchestrator.doctor import idle_after_zone
    assert hasattr(idle_after_zone, "warnings"), "функции ещё нет"
    tasks = [dict(id=A, target="artel", state="in_dev", paused=0)]
    stop = dict(id=10, task_id=A, actor="auto", action="auto остановлен", detail=STOP, ts=STAMP)
    steps = [stop, dict(id=5, task_id=A, actor=row.get("start_actor", "auto"),
                        action="agent run started", detail="", ts=STAMP)]
    if row["terminal"] is not None:
        steps.append(dict(id=row["terminal_id"], task_id=A, actor=row.get("actor", "auto"),
                          action=row["terminal"], detail=row.get("detail", ""), ts=STAMP))
    if reverse:
        steps.reverse()
    result = idle_after_zone.warnings(tasks, steps, [A] if row["live"] else [])
    assert isinstance(result, list), case
    assert [item["task_id"] for item in result] == [A] * row["count"], case
    assert all(item["status"] == "warn" and item["detail"].count(A) == 1 for item in result), case
    assert idle_after_zone.warnings(tasks, [stop], [A]) == [], case


@pytest.mark.parametrize('case, events, expected', [('H49',
  [(31, '01K00000000000000000000000A', 'auto', 'agent run started', ''),
   (32, '01K00000000000000000000000A', 'auto', 'agent run finished', ''),
   (47, '01K00000000000000000000000A', 'auto', 'agent run started', ''),
   (51,
    '01K00000000000000000000000A',
    'auto',
    'auto остановлен',
    'in_dev: потолок ожидания зоны исчерпан')],
  0),
 ('H50',
  [(101, '01K00000000000000000000000A', 'auto', 'agent run started', ''),
   (103,
    '01K00000000000000000000000A',
    'auto',
    'auto остановлен',
    'in_dev: потолок ожидания зоны исчерпан'),
   (107, '01K00000000000000000000000B', 'auto', 'agent run finished', '')],
  0),
 ('H53',
  [(5, '01K00000000000000000000000A', 'developer', 'agent run started', ''),
   (10,
    '01K00000000000000000000000A',
    'auto',
    'auto остановлен',
    'in_dev: потолок ожидания зоны исчерпан'),
   (12, '01K00000000000000000000000A', 'reviewer', 'agent run finished', '')],
  0),
 ('H54',
  [(5, '01K00000000000000000000000A', 'developer', 'agent run started', ''),
   (10,
    '01K00000000000000000000000A',
    'auto',
    'auto остановлен',
    'in_dev: потолок ожидания зоны исчерпан'),
   (12,
    '01K00000000000000000000000A',
    'doctor',
    'шаг оборван смертью сессии test',
    'шаг id=55 (developer), старт 0: —')],
  0),
 ('H54-addressless',
  [(5, '01K00000000000000000000000A', 'developer', 'agent run started', ''),
   (10,
    '01K00000000000000000000000A',
    'auto',
    'auto остановлен',
    'in_dev: потолок ожидания зоны исчерпан'),
   (12, '01K00000000000000000000000A', 'doctor', 'шаг оборван смертью сессии test', '')],
  0),
 ('H54-positive',
  [(5, '01K00000000000000000000000A', 'developer', 'agent run started', ''),
   (10,
    '01K00000000000000000000000A',
    'auto',
    'auto остановлен',
    'in_dev: потолок ожидания зоны исчерпан'),
   (12,
    '01K00000000000000000000000A',
    'doctor',
    'шаг оборван смертью сессии test',
    'шаг id=5 (developer), старт 0: —')],
  1),
 ('H58',
  [(5, '01K00000000000000000000000A', 'developer', 'agent run started', ''),
   (10,
    '01K00000000000000000000000A',
    'auto',
    'auto остановлен',
    'in_dev: потолок ожидания зоны исчерпан'),
   (12,
    '01K00000000000000000000000A',
    'developer',
    'шаг оборван смертью сессии test',
    'шаг id=5 (developer), старт 0: —')],
  0),
 ('H59',
  [(5, '01K00000000000000000000000A', 'developer', 'agent run started', ''),
   (10,
    '01K00000000000000000000000A',
    'auto',
    'auto остановлен',
    'in_dev: потолок ожидания зоны исчерпан'),
   (12,
    '01K00000000000000000000000B',
    'doctor',
    'шаг оборван смертью сессии test',
    'шаг id=5 (developer), старт 0: —')],
  0),
 ('H57',
  [(5, '01K00000000000000000000000A', 'developer', 'agent run started', ''),
   (6, '01K00000000000000000000000A', 'reviewer', 'agent run started', ''),
   (7, '01K00000000000000000000000A', 'reviewer', 'agent run finished', ''),
   (10,
    '01K00000000000000000000000A',
    'auto',
    'auto остановлен',
    'in_dev: потолок ожидания зоны исчерпан')],
  0),
 ('H57-positive',
  [(5, '01K00000000000000000000000A', 'developer', 'agent run started', ''),
   (6, '01K00000000000000000000000A', 'reviewer', 'agent run started', ''),
   (7, '01K00000000000000000000000A', 'reviewer', 'agent run finished', ''),
   (10,
    '01K00000000000000000000000A',
    'auto',
    'auto остановлен',
    'in_dev: потолок ожидания зоны исчерпан'),
   (8, '01K00000000000000000000000A', 'developer', 'agent run finished', '')],
  1)])
@pytest.mark.parametrize('reverse', [False, True])
def test_ac3_specific_start_role_and_address(case, events, expected, reverse):
    """Закрытия разных ролей, задач и адресов не скрывают незакрытый старт.

    Ловит мутацию: учёт только последнего старта даёт ложный WARN H57;
    смешение actor/task_id или поиск 5 внутри 55 даёт ложный WARN H53/H54/H58/H59.
    Положительные контроли ловят запрет всех служебных закрытий и двух стартов.
    """
    assert importlib.util.find_spec("orchestrator.doctor.idle_after_zone") is not None, "модуля ещё нет"
    from orchestrator.doctor import idle_after_zone
    assert hasattr(idle_after_zone, "warnings"), "функции ещё нет"
    tasks = [dict(id=t, target="artel", state="in_dev", paused=0) for t in (A, B)]
    steps = [dict(id=n, task_id=t, actor=actor, action=action, detail=detail, ts=STAMP)
             for n, t, actor, action, detail in events]
    if reverse:
        steps.reverse()
    result = idle_after_zone.warnings(tasks, steps, [])
    assert isinstance(result, list), case
    assert [item["task_id"] for item in result] == [A] * expected, case
    assert all(item["status"] == "warn" and item["detail"].count(A) == 1 for item in result), case


@pytest.mark.parametrize('task_id', ['01K00000000000000000000000A', '01K00000000000000000000000B'])
def test_ac4_detail_is_limited_diagnostic(task_id):
    """H01 для двух полных ID сохраняет причину, границу знания и рекомендацию.

    Ловит мутацию: удаление ID, состояния, причины, журнала/аренд или рекомендации
    убирает обязательную часть; прямое обещание запуска/свободы/гибели запрещено.
    Полную смысловую оценку, включая сложные формулировки, выполняет ручной AC-7.
    """
    assert importlib.util.find_spec("orchestrator.doctor.idle_after_zone") is not None, "модуля ещё нет"
    from orchestrator.doctor import idle_after_zone
    assert hasattr(idle_after_zone, "warnings"), "функции ещё нет"
    tasks = [dict(id=task_id, target="artel", state="in_dev", paused=0)]
    steps = [dict(id=10, task_id=task_id, actor="auto", action="auto остановлен", detail=STOP, ts=STAMP)]
    result = idle_after_zone.warnings(tasks, steps, [])
    assert len(result) == 1
    detail = result[0]["detail"]
    assert detail.count(task_id) == 1
    text = detail.lower()
    for fragment in ("in_dev", "auto", "ожидан", "зон", "журнал", "аренд"):
        assert fragment in text, (fragment, detail)
    for alternatives in (("останов", "прекращ"), ("потол", "предел", "лимит"),
                         ("на момент", "сейчас", "при проверке", "текущ"),
                         ("не подтвержд", "нет подтвержд", "нет свидетельств", "не обнаруж", "не найден"),
                         ("продолж", "возобнов"), ("проверь", "проверить", "проверк"),
                         ("занят", "конфликт"), ("решени", "решить", "решите"),
                         ("возобнов", "продолж")):
        assert any(part in text for part in alternatives), (alternatives, detail)
    for claim in ("процесс погиб", "зона свободна", "запуск разрешён", "запуск разрешен"):
        assert claim not in text, detail


@pytest.fixture
def doctor_memory(monkeypatch):
    """Настоящая схема и часы; изоляция только соседних проверок doctor."""
    conn = sqlite3.connect(":memory:", cached_statements=0)
    conn.row_factory = sqlite3.Row
    store.create_schema(conn)
    instant = datetime(2026, 1, 15, 12, tzinfo=timezone.utc)

    class FixedDatetime(datetime):
        @classmethod
        def now(cls, tz=None):
            return instant if tz is not None else instant.replace(tzinfo=None)

    monkeypatch.setattr(liveness, "datetime", FixedDatetime)
    monkeypatch.setattr(store, "now", lambda: STAMP)
    monkeypatch.setattr(store, "db", lambda: conn)
    monkeypatch.setattr(doctor.targets, "load", lambda: {})
    monkeypatch.setattr(doctor, "provider_preflight_checks", lambda: {})
    monkeypatch.setattr(doctor.stack, "check_stack", lambda: [])
    # Перечень посторонних проверок базы явный: новая проверка сюда не попадает.
    for name in (
        'check_role_providers',
        'check_models_catalog',
        'check_models_local',
        'check_model_tariff_freshness',
        'check_model_tariff_vs_model_change',
        'check_model_provider_cli',
        'check_git_identity',
        'check_disk_space',
        'check_backup_age',
        'check_task_counters',
        'isolation_smoke',
        'check_foreign_provider_secrets',
        'check_role_git_boundary',
        'live_smoke',
        'check_compose_stands',
        'check_worktree_db_files',
        'check_root_pin',
        'check_pin_unpushed',
        'check_main_ci',
        'check_stale_cycles',
        'check_git_hooks',
        'check_codex_background_hooks',
        'check_observations',
        'check_role_log_pool_leak',
        'check_canary_pool_drift',
        'check_canary_sets',
        'check_canary_trigger',
        'check_canary_escalation_template',
        'check_canary_live',
        'check_pending_notes',
        'check_backlog_task_rows',
        'check_machine_load',
        'check_role_nproc',
        'check_target_layout',
        'check_target_wrapper',
        'check_target_wrapper_worktrees',
        'check_base_branch',
    ):
        monkeypatch.setattr(doctor, name, mock.Mock(return_value=doctor.Check(name, "ok", "контроль")))
    for name in (
        'check_role_models',
        'provider_isolation_smokes',
        'check_orphans',
        'check_leases',
        'check_merge_lock',
        'check_merge_queue',
        'check_hung_test_runs',
        'check_zone_waits',
        'check_branch_freshness',
        'check_task_branch_sync',
        'check_artifact_ref_sync',
        'check_clone_hooks',
        'check_token_repo_scope',
        'check_map_growth',
        'check_suite_duration',
        'check_suite_cost',
        'project_entry_checks',
        'check_project_conventions',
        'check_core_reference_volume',
        'recovery_check',
    ):
        monkeypatch.setattr(doctor, name, mock.Mock(return_value=[]))
    for name in ("targets_local_layer_check", "target_failure_errors_check"):
        monkeypatch.setattr(cli, name, mock.Mock(return_value=doctor.Check(name, "ok", "контроль")))
    evidence = SimpleNamespace(conn=conn, instant=instant, reads=set(), writes=[],
                               effects=[], rule_calls=0, lease_calls=set(), all_checks_calls=0)

    @contextmanager
    def observe():
        # Мониторы включаются только на команду, не на подготовку/прямой oracle/дамп.
        evidence.reads.clear()
        evidence.writes.clear()
        evidence.effects.clear()
        evidence.rule_calls = 0
        evidence.lease_calls.clear()
        evidence.all_checks_calls = 0
        write_ops = {sqlite3.SQLITE_INSERT, sqlite3.SQLITE_UPDATE, sqlite3.SQLITE_DELETE,
                     sqlite3.SQLITE_CREATE_TABLE, sqlite3.SQLITE_DROP_TABLE,
                     sqlite3.SQLITE_ALTER_TABLE, sqlite3.SQLITE_CREATE_INDEX,
                     sqlite3.SQLITE_DROP_INDEX, sqlite3.SQLITE_ATTACH, sqlite3.SQLITE_DETACH}

        def authorize(operation, arg1, arg2, database, source):
            if operation == sqlite3.SQLITE_READ:
                evidence.reads.add(arg1)
            if operation in write_ops:
                evidence.writes.append((operation, arg1, arg2))
                return sqlite3.SQLITE_DENY
            return sqlite3.SQLITE_OK

        def profile(frame, event, arg):
            if event != "call":
                return
            module = frame.f_globals.get("__name__")
            if module == "orchestrator.doctor.idle_after_zone":
                evidence.rule_calls += 1
            if module == "orchestrator.lease" and frame.f_code.co_name == "is_live":
                evidence.lease_calls.add(frame.f_locals.get("task_id"))
            if module == "orchestrator.doctor.cli" and frame.f_code.co_name == "all_checks":
                evidence.all_checks_calls += 1

        def forbidden(*args, **kwargs):
            evidence.effects.append((args, kwargs))
            raise RuntimeError("попытка побочного действия doctor")

        real_open, real_io_open, real_os_open = builtins.open, io.open, os.open

        def guarded_open(file, mode="r", *args, **kwargs):
            if any(flag in mode for flag in "wax+"):
                return forbidden(file, mode)
            return real_open(file, mode, *args, **kwargs)

        def guarded_io_open(file, mode="r", *args, **kwargs):
            if any(flag in mode for flag in "wax+"):
                return forbidden(file, mode)
            return real_io_open(file, mode, *args, **kwargs)

        def guarded_os_open(path, flags, *args, **kwargs):
            if flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND):
                return forbidden(path, flags)
            return real_os_open(path, flags, *args, **kwargs)

        previous = sys.getprofile()
        conn.set_authorizer(authorize)
        with monkeypatch.context() as guard:
            guard.setattr(builtins, "open", guarded_open)
            guard.setattr(io, "open", guarded_io_open)
            guard.setattr(os, "open", guarded_os_open)
            for module, names in (
                (subprocess, ("Popen", "run")),
                (os, ("kill", "killpg", "system", "unlink", "remove", "rename", "replace",
                      "mkdir", "rmdir", "chmod", "truncate", "fork", "posix_spawn")),
                (lease, ("acquire", "release", "release_any", "touch_heartbeat")),
                (zone_lock, ("claim", "release_claim", "cmd_zone_release")),
                (doctor.runner, ("cmd_run", "spawn_agent")),
                (auto, ("cmd_auto", "cmd_auto_epic")),
            ):
                for name in names:
                    if hasattr(module, name):
                        guard.setattr(module, name, forbidden)
            sys.setprofile(profile)
            try:
                yield
            finally:
                sys.setprofile(previous)
                conn.set_authorizer(None)

    evidence.observe = observe
    yield evidence
    conn.close()


def test_ac5_doctor_reports_two_idle_tasks(doctor_memory):
    """H51 связывает cmd_doctor, настоящую all_checks, правило и БД без блокировок.

    Ловит мутацию: неподключённая проверка теряет две WARN-строки; фильтр NULL
    теряет B, игнорирование heartbeat добавляет F; попытка записи с rollback
    или запуска/освобождения/изменения файла обнаруживается независимо от дампа.
    """
    assert importlib.util.find_spec("orchestrator.doctor.idle_after_zone") is not None, "модуля ещё нет"
    from orchestrator.doctor import idle_after_zone
    assert hasattr(idle_after_zone, "warnings"), "функции ещё нет"
    env = doctor_memory
    conn = env.conn
    c, d, e, f, g = ("01K00000000000000000000000C", "01K00000000000000000000000D",
                     "01K00000000000000000000000E", "01K00000000000000000000000F",
                     "01K00000000000000000000000G")
    # Фиксированные A–G — положительные и отрицательные соседи H51.
    tasks = [dict(id=t, target=target, state="in_dev", paused=0)
             for t, target in [(A, "artel"), (B, None), (c, "artel"), (d, "artel"),
                               (e, "external"), (f, "artel"), (g, "artel")]]
    conn.executemany("INSERT INTO tasks(id, target, state, paused) VALUES (:id, :target, :state, :paused)", tasks)
    steps = [dict(id=n, task_id=t, actor="auto", action=action, detail=detail, ts=STAMP)
             for n, t, action, detail in [
                 (10, A, "auto остановлен", STOP),
                 (11, B, "agent run started", ""), (12, B, "agent run finished", ""),
                 (13, B, "auto остановлен", STOP), (14, c, "auto остановлен", NORMAL),
                 (15, e, "auto остановлен", STOP), (16, f, "auto остановлен", STOP),
                 (17, g, "agent run started", ""), (18, g, "auto остановлен", STOP)]]
    conn.executemany("INSERT INTO steps(id, task_id, actor, action, detail, ts) VALUES (:id, :task_id, :actor, :action, :detail, :ts)", steps)
    for task_id, delta in [(B, 1), (f, -1)]:
        heartbeat = (env.instant - timedelta(seconds=config.LEASE_STALE_AFTER_SEC + delta)).strftime("%Y-%m-%d %H:%M:%SZ")
        conn.execute("INSERT INTO leases(task_id, session_id, pid, hostname, heartbeat_ts) VALUES (?, ?, ?, ?, ?)",
                     (task_id, "synthetic", 123, "synthetic-host", heartbeat))
    conn.commit()
    assert list(conn.execute("SELECT * FROM merge_locks")) == []
    live = [t["id"] for t in tasks if lease.is_live(conn, t["id"])]
    assert live == [f]
    expected = idle_after_zone.warnings(tasks, steps, live)
    assert isinstance(expected, list)
    assert sorted(item["task_id"] for item in expected) == [A, B]
    assert all(item["status"] == "warn" for item in expected)
    before = tuple(conn.iterdump())
    output = io.StringIO()
    with env.observe(), redirect_stdout(output):
        outcome = doctor.cmd_doctor()
    after = tuple(conn.iterdump())
    text = output.getvalue()
    lines = [line for line in text.splitlines() if "idle-after-zone:" in line]
    assert len(lines) == 2, text
    for item in expected:
        matching = [line for line in lines if item["task_id"] in line]
        assert len(matching) == 1, text
        assert matching[0].strip() == f"[WARN] idle-after-zone: {item['detail']}"
        assert matching[0].count(item["task_id"]) == 1
    assert outcome is None
    assert "check_git_identity: контроль" in text
    assert "DOCTOR: ок" in text
    assert {"tasks", "steps", "leases"} <= env.reads
    assert env.rule_calls > 0
    assert env.all_checks_calls > 0
    assert {B, f} <= env.lease_calls
    assert before == after
    assert env.writes == []
    assert env.effects == []


def test_ac6_doctor_no_warning_after_restart(doctor_memory):
    """H52 проходит настоящую цепочку doctor даже при пустом результате правила.

    Ловит мутацию: срез до auto старта возвращает лишнюю строку A; пропуск новой
    проверки не даёт входа/чтений; запись или побочное действие в пустой ветке
    обнаруживается отдельно от равенства дампов.
    """
    assert importlib.util.find_spec("orchestrator.doctor.idle_after_zone") is not None, "модуля ещё нет"
    from orchestrator.doctor import idle_after_zone
    assert hasattr(idle_after_zone, "warnings"), "функции ещё нет"
    env = doctor_memory
    conn = env.conn
    c = "01K00000000000000000000000C"  # третий сосед H52 без событий.
    tasks = [dict(id=t, target="artel", state="in_dev", paused=0) for t in (A, B, c)]
    conn.executemany("INSERT INTO tasks(id, target, state, paused) VALUES (:id, :target, :state, :paused)", tasks)
    steps = [dict(id=n, task_id=t, actor="auto", action=action, detail=detail, ts=STAMP)
             for n, t, action, detail in [(10, A, "auto остановлен", STOP),
                                          (11, A, "auto старт", ""),
                                          (12, B, "auto остановлен", NORMAL)]]
    conn.executemany("INSERT INTO steps(id, task_id, actor, action, detail, ts) VALUES (:id, :task_id, :actor, :action, :detail, :ts)", steps)
    conn.commit()
    expected = idle_after_zone.warnings(tasks, steps, [])
    assert expected == []
    before = tuple(conn.iterdump())
    output = io.StringIO()
    with env.observe(), redirect_stdout(output):
        outcome = doctor.cmd_doctor()
    after = tuple(conn.iterdump())
    text = output.getvalue()
    assert [line for line in text.splitlines() if "idle-after-zone:" in line] == []
    assert outcome is None
    assert "check_git_identity: контроль" in text
    assert "DOCTOR: ок" in text
    assert {"tasks", "steps"} <= env.reads
    assert env.rule_calls > 0
    assert env.all_checks_calls > 0
    assert before == after
    assert env.writes == []
    assert env.effects == []


@pytest.mark.parametrize("task_rows", [
    [],
    [("finished", "artel", "done", 0),
     ("foreign", "external", "in_dev", 0),
     ("paused", "artel", "in_dev", 1)],
])
def test_ac1_no_candidates_do_not_read_history_or_leases(task_rows):
    """Пустой список и три независимых исключения не требуют истории.

    Группа: долгоживущий
    Ловит мутацию: чтение steps или проверка аренды до отбора оставляет
    обращение в описи даже при правильном пустом результате.
    SQLite хранит событие каждого исключённого соседа; наблюдаются публичные
    чтения и обращения к steps через authorizer, без сравнения текста SQL.
    """
    from orchestrator.doctor import idle_after_zone

    conn = sqlite3.connect(":memory:", cached_statements=0)
    conn.row_factory = sqlite3.Row
    try:
        store.create_schema(conn)
        conn.executemany("INSERT INTO tasks(id, target, state, paused) VALUES (?, ?, ?, ?)", task_rows)
        conn.executemany(
            "INSERT INTO steps(task_id, actor, action, detail, ts) VALUES (?, ?, ?, ?, ?)",
            [(row[0], "auto", "auto остановлен", STOP, STAMP) for row in task_rows],
        )
        conn.commit()
        step_reads = []

        def observe_read(operation, table, column, database, source):
            if operation == sqlite3.SQLITE_READ and table == "steps":
                step_reads.append((table, column))
            return sqlite3.SQLITE_OK

        conn.set_authorizer(observe_read)
        with (mock.patch.object(store, "all_steps", wraps=store.all_steps) as all_history,
              mock.patch.object(store, "task_steps", wraps=store.task_steps) as task_history,
              mock.patch.object(lease, "is_live", return_value=False) as live):
            result = idle_after_zone.check_idle_after_zone(conn)
        assert result == []
        assert all_history.call_args_list == [], "запрошен общий журнал"
        assert task_history.call_args_list == [], "запрошена история без кандидатов"
        assert step_reads == [], "steps читалась в обход наблюдаемых интерфейсов"
        assert live.call_args_list == [], "аренда проверена без кандидатов"
    finally:
        conn.close()


@pytest.mark.parametrize("everyone_live, noise_count", [
    (False, 0), (False, 7), (True, 0), (True, 7),
])
def test_ac2_history_requests_and_events_are_limited_to_idle_candidates(everyone_live, noise_count):
    """Смешанная история сохраняется целиком только у неживых кандидатов.

    Группа: долгоживущий
    Ловит мутацию: общий журнал или чтение до аренды добавляет чужие запросы
    и события; фильтр target либо усечение теряет события и меняет Check;
    пропуск отрицательного кандидата виден в описи даже без изменения WARN.
    Два предупреждения сравниваются с warnings целиком и в порядке выдачи.
    Граница хранилища исполняет настоящие запросы SQLite через store;
    варианты добавляют семь посторонних событий и делают все аренды живыми.
    """
    from orchestrator.doctor import idle_after_zone

    task_rows = [
        ("a-null", None, "in_dev", 0),
        ("b-artel", "artel", "in_dev", 0),
        ("c-cancelled", "artel", "in_dev", 0),
        ("d-pending", "artel", "in_dev", 0),
        ("e-live", "artel", "in_dev", 0),
        ("f-foreign", "external", "in_dev", 0),
        ("g-finished", "artel", "done", 0),
        ("h-paused", "artel", "in_dev", 1),
    ]
    tasks = [dict(zip(("id", "target", "state", "paused"), row)) for row in task_rows]
    # 2, 10, 11 пересекают десятичную границу: строковый порядок теряет WARN.
    event_rows = [
        (2, "b-artel", "external", "developer", "agent run started", ""),
        (10, "b-artel", None, "developer", "agent run finished", ""),
        (11, "b-artel", "artel", "auto", "auto остановлен", STOP),
        (20, "a-null", None, "auto", "auto остановлен", STOP),
        (21, "a-null", "external", "operator", "заметка", "без смены состояния"),
        (30, "c-cancelled", None, "auto", "auto остановлен", STOP),
        (31, "c-cancelled", "external", "auto", "auto старт", ""),
        (40, "d-pending", None, "developer", "agent run started", ""),
        (41, "d-pending", "artel", "auto", "auto остановлен", STOP),
        (50, "e-live", "artel", "auto", "auto остановлен", STOP),
        (60, "f-foreign", "external", "auto", "auto остановлен", STOP),
        (70, "g-finished", "artel", "auto", "auto остановлен", STOP),
        (80, "h-paused", "artel", "auto", "auto остановлен", STOP),
    ]
    event_rows += [(100 + i, "f-foreign", None, "operator", "заметка", "шум")
                   for i in range(noise_count)]
    steps = [dict(zip(("id", "task_id", "target", "actor", "action", "detail"), row),
                  ts=STAMP, session_id=None) for row in event_rows]
    candidates = {"a-null", "b-artel", "c-cancelled", "d-pending", "e-live"}
    live_ids = candidates if everyone_live else {"e-live"}
    selected = candidates - live_ids
    expected_items = idle_after_zone.warnings(tasks, steps, list(live_ids))
    assert [item["task_id"] for item in expected_items] == ([] if everyone_live else ["a-null", "b-artel"])
    expected = [doctor.Check("idle-after-zone", item["status"], item["detail"])
                for item in expected_items]
    received = []
    requests = []
    reads = []
    real_task_steps = store.task_steps
    real_all_steps = store.all_steps

    def read_task(conn, task_id):
        requests.append(task_id)
        rows = real_task_steps(conn, task_id)
        received.extend(dict(row) for row in rows)
        return rows

    def read_all(conn):
        requests.append("<весь журнал>")
        rows = real_all_steps(conn)
        received.extend(dict(row) for row in rows)
        return rows

    def observe_read(operation, table, column, database, source):
        if operation == sqlite3.SQLITE_READ and table == "steps":
            reads.append((table, column))
        return sqlite3.SQLITE_OK

    conn = sqlite3.connect(":memory:", cached_statements=0)
    conn.row_factory = sqlite3.Row
    try:
        store.create_schema(conn)
        conn.executemany("INSERT INTO tasks(id, target, state, paused) VALUES (?, ?, ?, ?)", task_rows)
        conn.executemany(
            "INSERT INTO steps(id, task_id, target, actor, action, detail, ts, session_id) "
            "VALUES (:id, :task_id, :target, :actor, :action, :detail, :ts, :session_id)", steps,
        )
        conn.commit()
        conn.set_authorizer(observe_read)
        with (mock.patch.object(store, "task_steps", side_effect=read_task),
              mock.patch.object(store, "all_steps", side_effect=read_all),
              mock.patch.object(lease, "is_live", side_effect=lambda conn, task_id: task_id in live_ids) as live):
            result = idle_after_zone.check_idle_after_zone(conn)
        assert {call.kwargs["task_id"] if "task_id" in call.kwargs else call.args[1]
                for call in live.call_args_list} == candidates
        assert set(requests) == selected, requests
        event_fields = ("id", "task_id", "target", "actor", "action", "detail", "ts")
        assert sorted(tuple(row[field] for field in event_fields) for row in received) == sorted(
            tuple(step[field] for field in event_fields)
            for step in steps if step["task_id"] in selected)
        if everyone_live:
            assert reads == [], "при всех живых арендах steps не запрашивается"
        assert result == expected
    finally:
        conn.close()


def test_ac3_none_connection_does_not_access_storage_or_leases():
    """Отсутствующее соединение возвращает пустую диагностику до чтений.

    Группа: долгоживущий
    Ловит мутацию: удаление раннего выхода для None вызывает чтение store
    или проверку lease вместо пустого результата без обращений.
    Единственный вход этой ветки — None; прежнюю матрицу правило не дублирует.
    """
    from orchestrator.doctor import idle_after_zone

    with (mock.patch.object(store, "all_tasks") as tasks,
          mock.patch.object(store, "all_steps") as all_history,
          mock.patch.object(store, "task_steps") as task_history,
          mock.patch.object(lease, "is_live") as live):
        assert idle_after_zone.check_idle_after_zone(None) == []
    assert tasks.call_args_list == []
    assert all_history.call_args_list == []
    assert task_history.call_args_list == []
    assert live.call_args_list == []
