"""Цикл `auto`: advance до шага роли, затем — если роль ещё не закончила — run.

Крутится, пока в шаге работает агент (SPEC 01M1R8B3ZKXQT0Z0G6QQQDV906:
предварительный advance пробует готовый артефакт до запуска роли, не
после).

`auto --epic` — надзирающий процесс эпика (`cmd_auto_epic`, SPEC
01M5TBF7JRZ6FGRR4K53KPAJDS): ведёт линию задач эпика отвязанными `auto
<id>`, сам шагов ролей не делает и гейтов не проходит."""
import os
import re
import signal
import socket
import time
from dataclasses import dataclass, field

from . import (agent_log, alerts, artifact_branch, budget, ci, config,
              cycle_hint, fixation, fsm, lease, merge_after, merge_ci, models,
              parallel_limit, pause, pull, rounds, runner, session, store,
              verify, zone_lock)
from .advance_gates import refusal_classes, spec_audit

# Флаг «пришёл SIGTERM (команда `stop`, SPEC 01M1NWCHVTYQ0M8PCJ1YJ2N78P,
# требование 5)»: цикл доигрывает уже начатый шаг и останавливается сам
# на ближайшей границе между шагами, не разрывая run+advance текущего.
# Модульный уровень — сигнал асинхронный, обычный локальный флаг функции
# ему не адресуем.
_stop_requested = False

# Взведён только на время сна между опросами зоны
# (`_sleep_until_next_poll`) — единственная длинная пауза цикла, в которой
# «остановлюсь на границе между шагами» означало бы «не остановлюсь часами».
_zone_wait_sleeping = False


class _StopDuringZoneWait(Exception):
    """Сон между опросами зоны прерван командой `stop`. Бросается ИЗ
    обработчика сигнала, поэтому возникает ровно в точке `time.sleep` и
    только пока `_zone_wait_sleeping` взведён; ловит его тот же
    `_sleep_until_next_poll`, который сон и начал."""


def _on_sigterm(signum, frame) -> None:
    global _stop_requested
    _stop_requested = True
    if _zone_wait_sleeping:
        # Решение Оператора 28.09.2026 (ANSWER-2, п.1): пока ожидание зоны
        # включалось флагом вручную, «стоп учтётся на границе шагов» было
        # терпимо; с включённым `config.AUTO_WAIT_ZONE_DEFAULT` в ожидание
        # уходит КАЖДЫЙ вызов `auto`, и `stop` молча переставал бы работать
        # на срок до `config.ZONE_WAIT_MAX_SEC`. Уже начатый шаг роли это
        # по-прежнему не прерывает — там флаг не взведён.
        raise _StopDuringZoneWait()

# Действие журнала, которым отказ `advance` узнаётся вне зависимости от
# конкретной причины (SPEC T038, требование 1): каждая точка `cmd_advance`
# (orchestrator/fsm.py) журналирует отказ actor'ом "fsm" и action,
# начинающимся с этой фразы, — включая guard структуры артефакта
# («переход отклонён guard'ом»), который с SPEC 01M446WEVJXARR5CDED8RE9CCR
# (требование 4) — такой же отказ класса «чинит роль», как остальные.
REFUSAL_ACTION_PREFIX = "переход отклонён"

# Требование 3 (SPEC 01M1KCSTBYF1CRJBSY4P6VYQEA): состояния, чья остановка
# `auto` — штатный исход, не буксование, поэтому финальный выход цикла
# (без агентской роли) НЕ поднимает алерт `kind=attention`, независимо от
# числа пройденных шагов вызова. Ручные гейты — уже сегодня «ЖДЁТ
# ОПЕРАТОРА» в `catalog.cmd_status`; `done`/`killed` — задача закрыта,
# откручивать нечего. `escalated` сюда НЕ входит: SPEC требует алерт «любой
# причины» эскалации, в т.ч. когда задача уже была в ней до вызова (ANSWER-1,
# вопрос 2; AC-7, AC-17).
# `awaiting_human` (SPEC 01M5XZ9Z68V75VXF5Z66C708T4, требование 8) — тоже
# штатное ожидание: MR вливают люди проекта.
_NO_ALERT_FINAL_STATES = ("spec_gate", "acceptance", "merge_gate",
                         "awaiting_human", "done", "killed")


def _run_paused_refusal(conn, task_id: str, journaled_before: int) -> bool:
    """Отказал ли `run` ИМЕННО этим вызовом из-за паузы (REVIEW.md T070,
    итерация 2, замечание 1) — а не приписан ей задним числом по текущему
    `pause.is_paused`, который путает её с одновременным отказом по бюджету
    или лимиту параллельных задач.

    `journaled_before` — число строк журнала задачи ДО вызова `run`, тем же
    приёмом, что и `_advance_refusal`: отказ ищется среди добавленных им
    самим записей, а не среди всех, что видел журнал когда-либо.
    """
    for row in store.task_steps(conn, task_id)[journaled_before:]:
        if row["action"] == pause.REFUSAL_ACTION:
            return True
    return False


def _run_zone_wait_refusal(conn, task_id: str, journaled_before: int) -> bool:
    """Отказал ли `run` ИМЕННО этим вызовом из-за занятости зоны (SPEC
    01M1P9QAG65GVF69YJEV0V18D9, требование 3) — тот же приём отсечки, что
    `_run_paused_refusal` уже применяет к штатной паузе."""
    for row in store.task_steps(conn, task_id)[journaled_before:]:
        if row["action"] == zone_lock.REFUSAL_ACTION:
            return True
    return False


# Причина остановки цикла по исчерпанному потолку ожидания (требование
# 3, AC-4/AC-8б) — задача остаётся в `state`, НЕ эскалирует. Тексты
# входа/выхода самого ожидания (AC-1..AC-3) живут в `zone_lock.
# wait_enter_action`/`wait_exit_action` — `catalog.cmd_status`
# (требование 4, AC-6) читает те же записи независимо от `auto`, единый
# словарь, тот же приём, что уже развёл REFUSAL_ACTION/RELEASE_ACTION.
_ZONE_WAIT_CEILING_REASON = "потолок ожидания зоны исчерпан"

# Причина остановки цикла, если heartbeat lease этой сессии не удалось
# продлить внутри ожидания (REVIEW.md итерация 1, R1-F2): `lease.acquire`
# отказывает только чужой ЖИВОЙ сессии (см. её докстринг) — при
# `_wait_for_zone`, вызванном из-под `_cmd_auto`, это может значить
# только перехват lease другой сессией во время долгого ожидания.
# Продолжать опрос как ни в чём не бывало значило бы молча делить
# владение задачей с чужой сессией — именованная остановка безопаснее
# тихого игнорирования отказа.
_ZONE_WAIT_LEASE_LOST_REASON = "lease задачи потерян во время ожидания зоны"

# Причина остановки цикла по команде `stop` — общая у границы между шагами
# и у прерванного ожидания зоны (ANSWER-2, п.2: прерванное ожидание
# завершает цикл ТАК ЖЕ, как `stop` на границе): задача остаётся в своём
# состоянии, lease снимает `lease.run_locked` штатно, эскалации нет.
_STOP_COMMAND_REASON = "штатная остановка — команда stop"

# Отказ lease самого `auto <id>`: задачу ведёт другая живая сессия (SPEC
# 01M6HVPMYY2Q56JZ64KD28FTWK, требование 3). Имя — вне перечня действий
# Оператора надзора (`_operator_actions`) и вне «auto остановлен»/«переход
# отклонён»: запись удержаний не снимает и разбор канарейки не меняет.
AUTO_LEASE_REFUSED_ACTION = "auto не начат: lease задачи у другой сессии"


def _stop_command_stop(conn, task_id: str, state: str) -> "Stop":
    """Исход остановки по команде `stop` — один на обе её точки."""
    return Stop(state, _STOP_COMMAND_REASON,
                cycle_hint.launch_text(conn, task_id, "auto",
                                       "— продолжит отсюда"), False)


def _sleep_until_next_poll() -> bool:
    """Пауза до следующего опроса зоны; `True` — пришла команда `stop`,
    ожидание прерывается, не досыпая интервал.

    Пауза остаётся ОДНИМ вызовом `time.sleep(config.ZONE_WAIT_POLL_SEC)`:
    интервал опроса задача не меняет (ANSWER-2, п.1), и на «ровно
    интервал» опирается всё, что этот сон подменяет. Слышимость `stop`
    даёт не нарезка сна на короткие шаги, а прерывание самого сна —
    обработчик сигнала бросает `_StopDuringZoneWait` прямо из
    `time.sleep`, поэтому команда слышна в тот же момент, а не через
    очередной интервал опроса.
    """
    global _zone_wait_sleeping
    if _stop_requested:
        return True
    try:
        _zone_wait_sleeping = True
        # Сигнал мог прийти в окне между проверкой выше и взведением
        # флага — тогда обработчик только пометил `_stop_requested` и не
        # бросил; проверка закрывает окно, не начиная сон.
        if not _stop_requested:
            time.sleep(config.ZONE_WAIT_POLL_SEC)
    except _StopDuringZoneWait:
        pass
    finally:
        _zone_wait_sleeping = False
    return _stop_requested


def _wait_for_zone(conn, task_id: str, session_id: str, state: str) -> "Stop | None":
    """Цикл ожидания зоны требования 1 (AC-1..AC-4, AC-8а/б): опрашивает
    `zone_lock.blocking_conflict` целиком (та же проверка, что не пускает
    `run` дальше, не отдельная копия — `done`/`killed` держателя
    освобождают зону ровно так же, как и любой другой исход, AC-8а) с
    интервалом `config.ZONE_WAIT_POLL_SEC`, продлевая heartbeat lease
    (`lease.acquire` тем же `session_id`, что уже держит lease весь цикл
    `_cmd_auto`) на каждом опросе.

    Потолок `config.ZONE_WAIT_MAX_SEC` — НАКОПЛЕННОЕ время опросов
    (счётчик внутри самой функции), не разница `store.now()`: секундная
    точность `store.now()` не различает несколько РЕАЛЬНЫХ опросов
    внутри одного вызова (AC-8б, доли секунды) — счётчик верен
    независимо от того, подменяет ли вызывающий код источник времени.

    `None` — зона свободна (либо не была занята вовсе — вызывающий уже
    убедился в конфликте до вызова). `Stop` — потолок исчерпан, lease
    этой сессии потерян во время ожидания либо пришла команда `stop`
    (`_sleep_until_next_poll`, ANSWER-2 01M3KHQS7EQTHDT1RGCNH4KGTW):
    задача остаётся `state` (обычно `in_dev`), НЕ эскалирует
    (требование 3).
    """
    t = store.get_task(conn, task_id)
    conflict = zone_lock.blocking_conflict(conn, task_id, t)
    if conflict is None:
        return None
    path, occupier_id, occupier_state = conflict
    entry = zone_lock.wait_enter_action(path, occupier_id, occupier_state)
    store.journal(conn, task_id, "operator", entry, "")
    print(f"[{task_id}] {entry}")

    def interrupted(stop: "Stop") -> "Stop":
        # Парная запись выхода без освобождения зоны (SPEC
        # 01M5FGHNB29QA254FM07QR55AB, требование 1): без неё `status`
        # считал бы ожидание открытым. Только журнал — вывод цикла прежний.
        store.journal(conn, task_id, "operator",
                      zone_lock.wait_interrupted_action(
                          stop.reason, int(elapsed_sec // 60), occupier_id), "")
        return stop

    elapsed_sec = 0.0
    while True:
        if _stop_requested:
            return interrupted(_stop_command_stop(conn, task_id, state))
        if elapsed_sec >= config.ZONE_WAIT_MAX_SEC:
            hint = (f"artel.py status  (кто держит зону) — дождись мержа/kill "
                    f"занявшей задачи либо artel.py zone-release {task_id} "
                    f'--reason "<основание>", '
                    f"затем " + cycle_hint.launch_text(conn, task_id, "auto"))
            return interrupted(Stop(state, _ZONE_WAIT_CEILING_REASON, hint, False))
        if _sleep_until_next_poll():
            return interrupted(_stop_command_stop(conn, task_id, state))
        elapsed_sec += config.ZONE_WAIT_POLL_SEC
        lease_refusal, _ = lease.acquire(conn, task_id, session_id)
        if lease_refusal is not None:
            hint = cycle_hint.launch_text(conn, task_id, "auto",
                                          "— перезапусти ожидание")
            return interrupted(Stop(
                state, f"{_ZONE_WAIT_LEASE_LOST_REASON}: {lease_refusal}",
                hint, True))
        t = store.get_task(conn, task_id)
        conflict = zone_lock.blocking_conflict(conn, task_id, t)
        if conflict is None:
            break
        # Требование 1/AC-3: держатель мог смениться между опросами (одна
        # задача мержится/убивается, следующая по очереди зону не отпускает
        # тут же) — атрибуция записи выхода обязана называть ПОСЛЕДНЕГО
        # реального держателя, а не того, кто был занявшим до входа в цикл
        # (REVIEW.md итерации 1, R1-F1: без этого обновления запись «зона
        # свободна... держал <id>» называла бы устаревшего держателя).
        path, occupier_id, occupier_state = conflict

    minutes = int(elapsed_sec // 60)
    exit_action = zone_lock.wait_exit_action(occupier_id, minutes)
    store.journal(conn, task_id, "operator", exit_action, "")
    print(f"[{task_id}] {exit_action}")
    return None


def _run_wave_breaker_refusal(conn, task_id: str, journaled_before: int) -> bool:
    """Отказал ли `run` ИМЕННО этим вызовом из-за открытого алерта
    стоп-крана волны self (01M1THKRK8HPXA7Y2SRB0RFTN2, требование 1) —
    тот же приём отсечки, что `_run_paused_refusal` уже применяет к
    штатной паузе."""
    for row in store.task_steps(conn, task_id)[journaled_before:]:
        if row["action"] == runner.WAVE_BREAKER_REFUSAL_ACTION:
            return True
    return False


def _run_first_step_refusal(conn, task_id: str,
                            journaled_before: int) -> tuple | None:
    """(причина, подсказка) остановки, если `run` отказал ИМЕННО этим
    вызовом по конверту эпика или по `start_after` (SPEC
    01M5TBCY7WTN121S136XP2C6SR, требование 18); иначе `None`. Тот же приём
    отсечки, что `_run_wave_breaker_refusal`."""
    actions = {row["action"]
               for row in store.task_steps(conn, task_id)[journaled_before:]}
    t = store.get_task(conn, task_id)
    if runner.ENVELOPE_REFUSAL_ACTION in actions:
        return ("исчерпан конверт эпика — первый шаг роли не начат",
                f"artel.py epic envelope {t['epic_id']} N")
    if runner.START_AFTER_REFUSAL_ACTION in actions:
        waiting, dead = merge_after.start_after_pending(conn, t)
        ids = ", ".join(dep for dep, _ in waiting + dead)
        hint = f"ждёт start_after: {ids}"
        if dead:
            hint += (f" — убитую зависимость сними: artel.py epic start-after "
                     f"{task_id} <остальные id> (или "
                     f"«{merge_after.NONE_WORD}»)")
        return "зависимость запуска start_after не в done", hint
    return None


def _advance_refusal(conn, task_id: str, journaled_before: int) -> str | None:
    """Текст `action` записи `fsm` «переход отклонён…», добавленной ИМЕННО
    этим вызовом `cmd_advance`; `None` — отказ не журналировался (агент ещё
    работает — требование 4).

    `journaled_before` — число строк журнала задачи ДО вызова: отказ
    ищется среди добавленных после него, иначе отказ прошлого шага
    засчитался бы за отказ текущего.
    """
    for row in store.task_steps(conn, task_id)[journaled_before:]:
        if row["actor"] == "fsm" and row["action"].startswith(REFUSAL_ACTION_PREFIX):
            return row["action"]
    return None


# Состояния роли, где возврат с неотработанным основанием переделки
# держит пред-advance до первого завершённого шага ТОЙ ЖЕ роли (SPEC
# «регрессия №13» 01M1RHFRQ2C0P4A57XJJ1WZV8N, требования 1-2; ANSWER-1
# п.2, ANSWER-2 п.1): developer (`in_dev`) — прямой предмет регрессии
# №12/№13; analyst (`spec_writing`)/test_author (`tests_writing`) — тот
# же класс, обобщённый на возврат из `escalated` (требование 2,
# AC-2/AC-8). `review` намеренно не входит: свежесть ЕГО собственного
# вердикта уже держит отдельный, куда более старый механизм
# (`artifacts.fresh_verdict_iteration`/`reviewed_iter`), не предмет
# этой задачи.
_REWORK_GATE_STATES = ("in_dev", "spec_writing", "tests_writing")

# Именованная причина отказа обоих рубежей (требование 4) — общий текст
# с `orchestrator/fsm_advance.py::_review_rework_gate_refuses`.
REWORK_REFUSAL_ACTION = refusal_classes.REWORK_REFUSAL_ACTION

# Действие журнала общего узла чтения артефакта роли текущего состояния
# с ветки (`fsm._read_branch_text_or_refuse`).
TREE_NOT_ON_BRANCH_REFUSAL_ACTION = refusal_classes.TREE_NOT_ON_BRANCH_REFUSAL_ACTION

# Подкласс «роль ещё не закончила» (SPEC 01M290PYPV5T2NFW1Y0HB8BD6E,
# требование 3) — из единого перечня классов отказов.
ROLE_NOT_FINISHED_REFUSAL_ACTIONS = refusal_classes.ROLE_NOT_FINISHED_REFUSAL_ACTIONS

# Действия класса «чинит роль» (SPEC 01M446WEVJXARR5CDED8RE9CCR,
# требование 1) — прежнее имя перечня `in_dev` сохранено: класс задаёт
# `refusal_classes`, а не состояние.
_IN_DEV_ROLE_FIXABLE_REFUSAL_ACTIONS = tuple(
    action for action, klass in refusal_classes.REFUSAL_CLASSES.items()
    if klass == refusal_classes.ROLE_FIXES)

# Номер итерации ревью в detail записи `state -> in_dev`, оставленной
# `orchestrator/fsm_advance.py::review` (`f"замечания ревью, итерация
# {iters}"`) — тем же текстом отвечает и тестовая фикстура, дописывающая
# эту запись напрямую (`tasks/01M1RHFRQ2C0P4A57XJJ1WZV8N/acceptance_tests/`).
_ITERATION_IN_DETAIL = re.compile(r"итерация (\d+)")

# Тексты `detail` записи `state -> {state}`, которыми ЛЕГИТИМНЫЙ первый
# вход роли в состояние отличается от возврата с неотработанным основанием
# переделки (ANSWER-3, п.1-2 — регрессия против AC-7 приёмки
# 01M1R8B3ZKXQT0Z0G6QQQDV906: рубеж требований 1-2, применённый ко ВСЯКОМУ
# входу без разбора, держал пред-advance даже на первом же входе в
# `in_dev` и звал developer напрямую — прежде чем предварительный
# `advance` успевал наткнуться на лок `acceptance_tests/` и остановить
# цикл существующим механизмом требования 4 без единого шага developer).
# Единственные обработчики легитимного первого входа: `orchestrator/
# fsm.py::_cmd_approve` (`spec_gate -> in_dev`/`tests_writing`) и
# `orchestrator/fsm_advance.py::tests_writing` (`tests_writing -> in_dev`)
# — тексты ниже дословно совпадают с их `detail=`. Возврат из `escalated`
# несёт ОДИН и тот же общий текст независимо от основания эскалации
# (`orchestrator/fsm.py::_cmd_approve`, «эскалация разрешена, продолжаем»)
# и намеренно НЕ входит в этот список — ANSWER-2 п.2/AC-2/AC-8 требуют
# держать рубеж и на нём (см. PLAN «Влияние на систему»: цена лишнего шага
# роли на не-rework возврате из эскалации — сознательный компромисс).
_LEGIT_FIRST_ENTRY_DETAILS = (
    "гейт SPEC пройден — приёмочные тесты до кода",
    "приёмочные тесты готовы — трассируемость AC пройдена",
)
_LEGIT_FIRST_ENTRY_PREFIXES = (
    "тесты пропущены (skip_tests):",
    "SPEC schema_version ",
)


def _is_legit_first_entry_detail(detail: str | None) -> bool:
    """Прочитала выше — detail записи, отмечающей легитимный первый вход
    в состояние роли, не возврат с неотработанным основанием переделки."""
    if detail is None:
        return False
    if detail in _LEGIT_FIRST_ENTRY_DETAILS:
        return True
    return any(detail.startswith(prefix) for prefix in _LEGIT_FIRST_ENTRY_PREFIXES)


# detail записи `state -> {state}`, оставленной ИМЕННО возвратом из
# `escalated` (SPEC 01M1VBEDGMEXHVGWAH42FTDZ4X, требование 2): текст
# `fsm.py::_approve_escalated` — общий для ЛЮБОГО основания эскалации
# (провал агента, лимит, budget); текст `budget.py::_cmd_budget` — тот же
# самый исход, вынесенный поднятием потолка отдельной командой. Ни один из
# них не несёт своего собственного основания переделки (это ВОЗВРАТ к
# работе, прерванной эскалацией, не новое замечание ревью/reject) — запись
# с таким detail не может служить анкером рубежа «возврат не отработан»:
# она моложе настоящего анкера (возврата review/reject) и маскировала бы
# его собой, из-за чего шаг роли, отработанный ДО эскалации, ошибочно не
# засчитывался бы (SPEC «Контекст», регрессия AC-5).
_ESCALATED_RETURN_DETAILS = ("эскалация разрешена, продолжаем",
                            "бюджет поднят, продолжаем")

# Маркеры эскалаций, несущих СОБСТВЕННОЕ основание переделки — запись
# возврата из `escalated`, которой предшествовал любой из них, становится
# анкером рубежа `_role_step_since_state_entry`, а не пропускается как
# `_ESCALATED_RETURN_DETAILS` (см. докстринг там же). Конфликт подтяжки
# `in_dev` (SPEC 01M290PYPV5T2NFW1Y0HB8BD6E) и эскалация по содержимому
# артефакта роли — пометка `AC-n: escalate`/батч `QUESTIONS.md` (SPEC
# 01M2XFSJ1Z7BS6HR69SAT1D81Y, требование 3) — один класс: разрешить
# основание некому, кроме роли, и ответ Оператора обязан дойти до неё
# раньше следующего предварительного advance.
_ROLE_STEP_REQUIRED_MARKERS = fsm.ROLE_STEP_REQUIRED_MARKERS


def _role_step_since_state_entry(conn, task_id: str, state: str,
                                 role: str) -> tuple[bool, str | None]:
    """(был ли уже шаг `role` после ПОСЛЕДНЕЙ записи `state -> {state}`,
    detail этой записи) — требование 1 («запись agent run finished роли
    developer после записи state -> in_dev»), обобщённое на любое
    состояние из `_REWORK_GATE_STATES` (требование 2).

    Такой записи нет вовсе (легитимный первый вход в состояние в обход
    FSM — тестовые песочницы, правящие `tasks.state` напрямую, либо
    самый первый вход задачи в это состояние за всю её жизнь) — сверять
    не с чем, тот же вырожденный случай деградации, что и у остальных
    примитивов `auto.py`/`fsm_advance.py`: `(True, None)`, пред-advance
    не держится. Запись ЕСТЬ, но её `detail` называет легитимный первый
    вход (`_is_legit_first_entry_detail`, ANSWER-3) — та же деградация:
    роль объективно не могла отработать шаг РАНЬШЕ собственного первого
    входа в состояние, держать пред-advance здесь нечем, кроме уже
    существующих проверок требования 3/4 (PLAN.md не готов, лок
    `acceptance_tests/` и подобные).

    Записи возврата ИЗ `escalated` (`_ESCALATED_RETURN_DETAILS`,
    01M1VBEDGMEXHVGWAH42FTDZ4X, требование 2) пропускаются при поиске
    анкера — они не несут собственного основания переделки и не должны
    маскировать более раннюю запись, которая его несёт (см. её
    докстринг): анкером остаётся ПОСЛЕДНЯЯ запись `state -> {state}`
    среди ОСТАЛЬНЫХ, а «был ли шаг роли» проверяется от НЕЁ — в том
    числе через любые промежуточные записи возврата из эскалации
    (шаг роли, отработанный между анкером и эскалацией, засчитывается
    точно так же, как отработанный уже после возврата).

    Исключение (SPEC 01M290PYPV5T2NFW1Y0HB8BD6E, требование 1, П1
    копилки 11.09): эскалация `in_dev` по НЕРАЗРЕШЁННОМУ конфликту
    содержимого подтяжки метит себя `pull.PULL_CONFLICT_ROLE_STEP_MARKER`
    (журналируется сразу ПОСЛЕ записи `state -> escalated`, до возврата) —
    в отличие от `_ESCALATED_RETURN_DETAILS`, ЭТА эскалация несёт
    собственное основание переделки (разрешить конфликт некому, кроме
    роли): запись возврата, которой ПРЕДШЕСТВОВАЛ такой маркер, сама
    становится анкером — не пропускается, даже хотя её `detail` совпадает
    с общим текстом `_approve_escalated`. Маркер «гасится» первой же
    следующей записью `state -> {state}` (израсходован — независимо от
    того, пропущена она или стала анкером) и любым ДРУГИМ переходом
    состояния (`state -> X`, `X` не `escalated`) — иначе разросся бы на
    несвязанный последующий визит state, до которого маркер не долетел
    бы по смыслу.

    Тот же класс и тот же приём (SPEC 01M2XFSJ1Z7BS6HR69SAT1D81Y,
    требования 3-4, П1 копилки 13.09) — эскалация по СОДЕРЖИМОМУ артефакта
    роли (`fsm.ARTIFACT_ESCALATION_ROLE_STEP_MARKER`: пометка `AC-n:
    escalate` в `tests_writing`, батч `QUESTIONS.md` в `spec_writing`):
    без анкера на записи возврата пред-advance перечитывал ту же
    пометку/тот же батч и повторял уже отвеченную эскалацию раньше шага
    роли, поднимая `answer_baseline`. Оба маркера — `_ROLE_STEP_REQUIRED_
    MARKERS` — читаются и гасятся одинаково; в `spec_writing` анкером
    может стать и самая первая запись `state -> spec_writing` задачи
    (первый вход туда `cmd_new` не журналирует).
    """
    rows = store.task_steps(conn, task_id)
    marker = f"state -> {state}"
    last_entry = None
    role_step_required = False
    for i, row in enumerate(rows):
        action = row["action"]
        if action in _ROLE_STEP_REQUIRED_MARKERS:
            role_step_required = True
            continue
        if action == marker:
            if row["detail"] not in _ESCALATED_RETURN_DETAILS or role_step_required:
                last_entry = i
            role_step_required = False
            continue
        if action.startswith("state -> ") and action != "state -> escalated":
            role_step_required = False
    if last_entry is None:
        return True, None
    detail = rows[last_entry]["detail"]
    if _is_legit_first_entry_detail(detail):
        return True, detail
    ran = any(row["actor"] == role and row["action"] == "agent run finished"
              for row in rows[last_entry + 1:])
    return ran, detail


def _rework_not_addressed_reason(detail: str | None, role: str) -> str:
    """Именованная причина отказа (требование 4): буквальная фраза SPEC
    («замечания ревью не отработаны: нет шага <роль> после итерации N»),
    когда запись, вернувшая задачу в состояние, называет номер итерации
    ревью (`review -> in_dev`/эскалация по тому же основанию — обе несут
    «..., итерация N» в detail, см. `orchestrator/fsm_advance.py::
    review`); иначе (`acceptance`/`merge_gate`/`verifying` reject,
    эскалация по другому основанию, возврат в `spec_writing`/
    `tests_writing`) — тот же класс причины без придуманного номера.
    """
    match = _ITERATION_IN_DETAIL.search(detail or "")
    if match:
        return (f"замечания ревью не отработаны: нет шага {role} "
                f"после итерации {match.group(1)}")
    return f"возврат не отработан: нет шага {role} после возврата"


def _verifying_poll_note(conn, task_id: str, journaled_before: int) -> str | None:
    """Detail записи `fsm.VERIFYING_STATUS_ACTION`, добавленной ИМЕННО
    последним `fsm.cmd_advance` (тот же приём отсечки, что и
    `_advance_refusal` выше) — не самой свежей строки журнала вообще: тот
    же вызов мог дописать и другую запись (переход состояния).

    `None` — эта запись не появилась вовсе (не должно случиться при
    штатной работе `fsm.cmd_advance` из `verifying`, но `_advance_
    verifying_poll` обязана остаться безопасной и на такой исход).
    """
    for row in store.task_steps(conn, task_id)[journaled_before:]:
        if row["action"] == fsm.VERIFYING_STATUS_ACTION:
            return row["detail"]
    return None


def _advance_verifying_poll(conn, task_id: str, session_id: str) -> bool:
    """Один advance-опрос CI в `verifying` внутри цикла `auto` (SPEC T086,
    требование 1): не расходует `AUTO_MAX_STEPS` — пауза здесь ждёт
    внешнее событие (CI), не выполняет шаг конвейера (требование 1, AC-2).

    Опрос — тот же `fsm.cmd_advance`, что и ручной Оператор (требование 5
    не меняется): зелёный CI уже увёл задачу в `acceptance` изнутри него,
    исчерпанный потолок времени — в `escalated` (требования 3-4) — в
    обоих случаях эта функция возвращает `False`, дальше решает вызывающий
    цикл по новому `state`. Завершённый красный CI (требование 2, AC-4)
    здесь же и останавливает цикл `auto` — задача остаётся в `verifying`,
    подсказка называет `reject`; это и ожидание ручной проверки
    Оператора (`verify`) — единственные исходы, где функция сама
    печатает итог и возвращает `True` (цикл обязан остановиться немедленно,
    не дожидаясь потолка времени). «Проверок нет»/«проверки идут» не
    меняют состояние — функция засыпает на `VERIFYING_POLL_INTERVAL_SEC` и
    возвращает `False`, вызывающий цикл повторит опрос.
    """
    journaled_before = len(store.task_steps(conn, task_id))
    fsm.cmd_advance(task_id, session_id=session_id)
    t = store.get_task(conn, task_id)
    if t["state"] != "verifying":
        return False
    # Ожидание ручной проверки (SPEC 01M6F3DKM3KB2JYMD0J50YRBPE, требование
    # 5): ждёт Оператор, не CI — цикл останавливается без алерта, как на
    # гейте, и не держит lease; отметок цикл не ставит (инвариант 18).
    wait = verify.status_text(conn, t)
    if wait is not None:
        auto_stop(conn, task_id, "verifying",
                  f"{verify.AUTO_STOP_REASON} — {wait}",
                  verify.AUTO_STOP_HINT.format(id=task_id), alert=False)
        return True
    note = _verifying_poll_note(conn, task_id, journaled_before)
    if note is not None and ci.verifying_is_red(note):
        reason, hint = config.AUTO_STOP_VERIFYING_RED
        auto_stop(conn, task_id, "verifying", f"{reason} — {note}",
                  hint.format(id=task_id), alert=True)
        return True
    time.sleep(config.VERIFYING_POLL_INTERVAL_SEC)
    return False


def _final_stop_raises_alert(state: str, steps: int) -> bool:
    """Требование 3: алерт финального выхода цикла (нет агентской роли,
    `auto_stop_advice`) — за вычетом исключений требования 3 (ANSWER-1,
    вопрос 2): ручной гейт/терминал (`_NO_ALERT_FINAL_STATES`) и
    `spec_writing` без единого пройденного шага — роли не было с самого
    начала вызова, потому что `tasks/<id>/TZ.md` не заведён (SPEC T025;
    AC-16). Пауза сюда не доходит — обрабатывается отдельной веткой
    `SystemExit` внутри цикла шагов.
    """
    if state in _NO_ALERT_FINAL_STATES:
        return False
    if state == "spec_writing" and steps == 0:
        return False
    return True


def auto_stop_advice(conn, task_id: str, state: str) -> tuple[str, str]:
    """Причина остановки и следующая команда — по факту, а не по имени состояния.

    Имя состояния не всегда называет причину: в `escalated` задача оказывается
    и после падения агента, и после пробитого потолка, а команды у этих двух
    случаев разные. Потолок спрашиваем у того же `budget_block`, которым
    отказывается стартовать `run`, — так подсказка цикла не может разойтись с
    его отказом.

    Подсказки состояний из `fsm.APPROVE_NEEDS_SHA` несут `{sha}` (SPEC
    «approve: полный sha в подсказках», требование 1) — зафиксированный
    sha готовым к копированию, а не голым `<id>`, которым Оператору
    иначе пришлось бы достраивать значение по памяти (инцидент 02.09,
    мерж T101). Потолок бюджета подменяет подсказку `escalated` на
    `AUTO_STOP_BUDGET` (без `{sha}`, следующая команда — `budget`, не
    `approve`) — sha в этом случае не ищется.
    """
    checkpoint_refusal = store.review_checkpoint_refusal(conn, task_id)
    if checkpoint_refusal:
        return checkpoint_refusal, f"artel.py show {task_id}"
    reason, hint = config.AUTO_STOP.get(
        state, (f"состояние {state} циклом не обслуживается", "artel.py show {id}"))
    needs_sha = state in fsm.APPROVE_NEEDS_SHA
    if state == "escalated" and budget.budget_block(
            store.get_task(conn, task_id)) is not None:
        reason, hint = config.AUTO_STOP_BUDGET
        needs_sha = False
    elif state == "escalated" and fsm.unanswered_role_step_escalation(
            conn, task_id) is not None:
        reason, hint = config.AUTO_STOP_ESCALATED_ROLE_STEP
    audit_hint = ""
    if state == "spec_gate":
        # Последний вердикт аудита SPEC — из журнала (SPEC
        # 01M4MQAGRWMWR0GFDM9086P3TD, требования 14, 16): `fail` проходит
        # гейт только флагом Оператора, и подсказка его называет.
        verdict = spec_audit.last_verdict(conn, task_id)
        if verdict is not None:
            reason = f"{reason} (аудит SPEC: вердикт {verdict})"
        if verdict == "fail":
            audit_hint = (f"; вердикт fail принимается только флагом: "
                          f"artel.py approve {task_id} "
                          f'{spec_audit.ACCEPT_FAIL_FLAG} "<основание>"')
        # Перечень прежних решений (SPEC 01M6KB0SJHDA4D4GNEM7PGZ40P,
        # требование 5): на них обязано сослаться поле «Прежние решения»
        # файла решения `reject --decision`.
        prior = fsm.spec_gate_prior_block(conn, task_id)
        if prior:
            audit_hint += "\n  " + prior.replace("\n", "\n  ")
    sha_hint = set_hint = ""
    if needs_sha:
        target = store.task_target(conn, task_id)
        sha_hint = fixation.approve_sha_hint(task_id, target)
        # Набор моделей задачи — в подсказке гейта (SPEC
        # 01M3YCHS4F08VTV6XX10VF92H3, требование 8): Оператор решает
        # гейт, зная, на каких моделях шла задача.
        set_hint = models.task_set_hint(store.get_task(conn, task_id))
    return reason, hint.format(id=task_id, sha=sha_hint) + set_hint + audit_hint


def auto_stop(conn, task_id: str, state: str, reason: str, hint: str, *,
              alert: bool, review_checkpoint: bool = False) -> None:
    """Остановка цикла: запись в журнал и итог Оператору (требования 2, 5).

    `alert` (требование 3, обязателен и keyword-only — молчаливый дефолт
    свёл бы решение «поднимать или нет» на нет для любого пропущенного
    вызова, тот же довод, что и у `store.set_state`'а `expected_state`):
    каждая точка остановки цикла решает это явно, по СВОЕЙ причине —
    `False` только для ручного гейта/паузы/нулевого числа шагов без роли
    с самого начала (AC-14..AC-16), `True` во всех прочих случаях.
    """
    # Действие остановки нужно надзору циклов и ожидания зон. Тип причины
    # передаётся отдельно: открытие пересмотра уже уведомило Оператора.
    opened_checkpoint = (review_checkpoint
                         and store.review_checkpoint_facts(conn, task_id)["checkpoint"])
    detail = f"{state}: {reason}"
    if opened_checkpoint:
        import json
        detail = json.dumps(dict(kind="review_checkpoint", checkpoint_id=opened_checkpoint["id"],
                                 message=detail), ensure_ascii=False)
    store.journal(conn, task_id, "operator", zone_lock.AUTO_STOPPED_ACTION, detail)
    print(f"[{task_id}] auto остановлен: {reason}")
    print(f"  состояние: {state}")
    print(f"  дальше: {hint}")
    if alert:
        alerts.raise_attention_alert(
            conn, task_id, f"[{task_id}] auto остановлен: {state}: {reason}")


def cmd_auto(task_id: str, session_id: str | None = None,
            wait_zone: bool = False) -> None:
    """Цикл advance+run, пока в шаге работает агент, — до места, где нужен человек.

    `wait_zone` (SPEC 01M1VBEAWZW4EBZHKMGNBBK648, требования 1, 3,
    AC-1..AC-5): `True` (либо `config.AUTO_WAIT_ZONE_DEFAULT`, AC-5) —
    отказ занятости зоны не останавливает цикл, а ждёт освобождения
    (`_wait_for_zone`) и продолжает тем же вызовом (AC-3). С 28.09.2026
    настройка включена решением Оператора (SPEC
    01M3KHQS7EQTHDT1RGCNH4KGTW), поэтому ждут ВСЕ вызовы `auto`: флаг
    остаётся допустимым, но ничего не меняет, а дефолт `False` самого
    параметра значит лишь «флага в командной строке не было». Границы
    ожидания — потолок `config.ZONE_WAIT_MAX_SEC` и команда `stop`
    (`_sleep_until_next_poll` прерывает сон между опросами).

    Механику шага команда не дублирует: внутри те же `cmd_run` и
    `cmd_advance`, которые Оператор зовёт руками, — бюджет, ретраи, журнал
    и вердикты FSM остаются целиком в них. Своё у цикла одно — условие
    выхода: работаем, пока у шага есть агентская роль, останавливаемся на
    первом же состоянии без неё. Так новое агентское состояние (MVP,
    plan_review) подхватится само, а новое ручное — само остановит.

    Роль шага резолвит `runner.step_role`, а не прямое чтение
    `config.STATE_ROLE`: `spec_writing` — агентское состояние только при
    заведённом `tasks/<id>/TZ.md` (SPEC T025, требование 1) — условность
    зависит от конкретной задачи, а не только от имени состояния, поэтому
    статический словарь эту проверку сам провести не может.

    Решений auto не принимает: approve и reject остаются за Оператором —
    ручные гейты обходить нечем (docs/design.md §4, docs/invariants.md 18).

    Держит lease задачи один раз на весь цикл (SPEC T044, требование 2) и
    передаёт свой `session_id` во внутренние `run`/`advance` — те видят
    уже существующий lease своей же сессии и на каждом шаге его продлевают
    (требование 7), сами не отпуская (см. `orchestrator/lease.py`).

    Префикс -> полный id (SPEC T094, требование 3, AC-3) резолвится ЗДЕСЬ,
    до lease (REVIEW T094 итерация 1, замечание 1).
    """
    global _stop_requested
    _stop_requested = False
    # SIGTERM — сигнал команды `stop` (SPEC требование 5), штатная просьба
    # остановиться между шагами (см. `_stop_requested` выше). Ставится ДО
    # lease/цикла — сигнал технически может прийти даже до первого шага.
    signal.signal(signal.SIGTERM, _on_sigterm)
    conn = store.db()
    task_id = store.resolve_task_id(conn, task_id)
    # `run_locked` с `on_refusal="print"` возвращает `None` и при отказе, и
    # после тела — отказ lease узнаётся только по тому, что тело не звано.
    entered = False

    def body(sid: str) -> None:
        nonlocal entered
        entered = True
        _cmd_auto(conn, task_id, sid, wait_zone)

    try:
        lease.run_locked(conn, task_id, session_id, body, on_refusal="print")
    except BaseException as exc:
        # Обрыв НЕ через `stop` (SPEC требование 7, AC-11): сигнал без
        # обработчика вроде SIGINT, необработанное исключение — если
        # процесс успевает выполнить код (в отличие от SIGKILL/
        # аварийного убийства ОС), это место его ловит и журналирует
        # причину до того, как исключение уронит процесс.
        store.journal(conn, task_id, "operator", zone_lock.CYCLE_ABORTED_ACTION,
                      f"{type(exc).__name__}: {exc}")
        raise
    if not entered:
        # Именованный отказ (SPEC 01M6HVPMYY2Q56JZ64KD28FTWK, требование 3):
        # без записи надзор эпика принял бы этот выход за аварию.
        store.journal(conn, task_id, "operator", AUTO_LEASE_REFUSED_ACTION,
                      "lease задачи держит другая живая сессия — цикл не начат")


@dataclass
class _CycleState:
    """Состояние, разделяемое между итерациями цикла (AC-2): не локальные
    флаги `_cmd_auto`, а поля объекта, которым владеет и который мутирует
    только шаг (б) — `_pre_advance_step`. `idle_steps` — число шагов
    подряд без смены состояния (требование 2, сбрасывается любым
    переходом); `prev_refusal` — наследие стоп-крана «два подряд
    одинаковых отказа» (SPEC T038): с единой реакцией по классу отказа
    (SPEC 01M446WEVJXARR5CDED8RE9CCR) второй одинаковый отказ класса
    «чинит Оператор» не наступает — остановка уже на первом, поэтому
    `_pre_advance_step` только сбрасывает поле."""
    idle_steps: int = 0
    prev_refusal: str | None = None


@dataclass(frozen=True)
class Advanced:
    """Исход шага (б): переход выполнен предварительным advance по уже
    готовому артефакту роли — сам шаг роли этой итерации не нужен, не
    расходует `steps`."""
    before: str
    after: str


@dataclass(frozen=True)
class RoleRan:
    """Исход шага (в): `runner.cmd_run` отработал (успешно или с
    эффектом вроде эскалации внутри самого шага) — `after` уже отражает
    этот эффект."""
    role: str
    before: str
    after: str


@dataclass(frozen=True)
class Stop:
    """Исход шага (г): цикл обязан остановиться этой же итерацией — поля
    ровно те, что принимает `auto_stop` (шаг д)."""
    state: str
    reason: str
    hint: str
    alert: bool
    review_checkpoint: bool = False


def _step_limit_stop(conn, task_id: str, state: str, steps: int) -> Stop | None:
    """Стоп-кран (г) — лимит шагов за вызов. Гейтит попытку РОЛИ (реальный
    `run` или отказ, который её замещает), не саму итерацию цикла
    (REVIEW.md итерации 1, R1-F1): переход, который предварительный
    `advance` выполняет САМ по уже готовому артефакту — без единого
    вызова `runner.cmd_run` — бесплатен для лимита ровно так же, как
    раньше был бесплатен для него advance, следовавший за `run` СРАЗУ
    внутри одной и той же итерации (SPEC T038, «run+advance»): та же
    работа, просто вызов сдвинулся на итерацию раньше. C
    `AUTO_MAX_STEPS == 1` цикл всё равно обязан сделать РОВНО одну пару
    (advance, run) и встать (AC-1 приёмки): то же самое место проверки,
    только сам счётчик растёт реже."""
    if steps >= config.AUTO_MAX_STEPS:
        hint = (f"artel.py log {task_id} (что происходит), "
                f"затем " + cycle_hint.launch_text(conn, task_id, "auto",
                                                   "— продолжит отсюда"))
        return Stop(state, f"лимит {config.AUTO_MAX_STEPS} шагов за вызов исчерпан",
                    hint, True)
    return None


def _hook_refusal_stop(conn, task_id: str, state: str,
                       journaled_since: int) -> Stop | None:
    """Стоп-кран повтора отказа серверной проверки (SPEC
    01M8WA2G09V3WKKBXRDYHH2FZS, требование 6): второй подряд отказ хука
    при отправке документов, записанный этим вызовом `auto`, — шаги ролей
    дальше оплачивались бы впустую, сервер отвергает то же содержимое.
    Отказ, записанный до старта вызова, может быть первым из двух — после
    перезапуска роль получает один шаг на проверку исправления."""
    detail = artifact_branch.repeated_hook_refusal(
        store.task_steps(conn, task_id), journaled_since)
    if detail is None:
        return None
    hint = (f"artel.py log {task_id} (текст сервера), устранить причину, "
            f"затем " + cycle_hint.launch_text(conn, task_id, "auto"))
    return Stop(state, "отправка документов задачи дважды подряд отклонена "
                       f"серверной проверкой — {detail}", hint, True)


def _rework_gate_blocks(conn, task_id: str, state: str, role: str) -> bool:
    """Шаг (а) — решение «нужен ли пред-advance» (требования 1-2, SPEC
    «регрессия №13» 01M1RHFRQ2C0P4A57XJJ1WZV8N, ANSWER-1 п.2, ANSWER-2
    п.1): текущее пребывание в состоянии роли (`_REWORK_GATE_STATES`)
    началось переходом с основанием переделки (замечания ревью/reject/
    эскалация), ещё не отработанным — готовый артефакт роли мог
    существовать ещё ДО этого возврата (SPEC «Контекст», регрессия
    №12/№13), и предварительный advance продвинул бы задачу мимо роли по
    нему же. Гейт держит именно вызов advance — до первого завершённого
    шага той же роли ПОСЛЕ возврата; удовлетворив условие один раз, роль
    больше не блокируется этим гейтом до следующего такого возврата."""
    gated_role = role is not None and state in _REWORK_GATE_STATES
    role_ran, entry_detail = (
        _role_step_since_state_entry(conn, task_id, state, role)
        if gated_role else (True, None))
    if gated_role and not role_ran:
        reason = _rework_not_addressed_reason(entry_detail, role)
        store.journal(conn, task_id, "fsm", REWORK_REFUSAL_ACTION, reason)
        print(f"[{task_id}] переход отклонён: {reason}")
        return True
    return False


# Основание (требование 2) — единственный класс эскалации, отмеченный
# `pull.PULL_CONFLICT_ROLE_STEP_MARKER`, читается стоп-краном ниже.
_PULL_CONFLICT_BASIS_LABEL = "конфликт подтяжки"


def _pull_conflict_marker_streak(rows: list) -> int:
    """Число подряд идущих эскалаций `in_dev` по одному и тому же
    основанию — неразрешённому конфликту подтяжки (требование 2, AC-4):
    считает записи `pull.PULL_CONFLICT_ROLE_STEP_MARKER`, но сбрасывается
    ЛЮБЫМ переходом состояния, кроме самой пары `escalated`/`in_dev`
    (`state -> escalated` держит счёт — это собственный переход
    эскалации; `state -> in_dev` держит его тоже — это возврат
    Оператора) — задача реально продвинулась мимо конфликта (например,
    ушла в `review`), новая эскалация того же основания, если случится
    позже, начинает счёт заново, не продолжает старый."""
    streak = 0
    for row in rows:
        action = row["action"]
        if action == pull.PULL_CONFLICT_ROLE_STEP_MARKER:
            streak += 1
        elif (action.startswith("state -> ")
              and action not in ("state -> escalated", "state -> in_dev")):
            streak = 0
    return streak


def _role_step_between_repeated_refusals(rows: list, journaled_before: int,
                                         action: str, role: str) -> bool:
    """Был ли завершённый шаг `role` (запись `agent run finished`) между
    ПРЕДЫДУЩИМ отказом `action` этого же визита состояния и текущим
    (записи с индекса `journaled_before` — текущий вызов `cmd_advance`) —
    защита от кружения на отказе «мандат есть, раздел PLAN не оформлен»
    (SPEC 01M2XFSNVGWA2VX5XFEYR93Y4Z, требование 5/AC-5), с SPEC
    01M446WEVJXARR5CDED8RE9CCR (требование 2) — на любом отказе класса
    «чинит роль» в любом из четырёх агентских состояний.

    Именно «шаг между двумя отказами», не «шаг с момента входа в
    состояние» (`_role_step_since_state_entry`): в сценарии инцидента
    13.09 шаг developer уже БЫЛ до первого такого отказа, и общая проверка
    остановила бы цикл, не дав роли ни одного шага на оформление раздела
    (AC-3). Предыдущего отказа `action` в этом визите нет (граница — любая
    запись `state -> …`, как у `store.refusal_history`) — `False`: роль
    свой гарантированный шаг ещё не получала."""
    seen_role_step = False
    for row in reversed(rows[:journaled_before]):
        if row["action"] == action:
            return seen_role_step
        if row["action"].startswith("state -> "):
            return False
        if row["actor"] == role and row["action"] == "agent run finished":
            seen_role_step = True
    return False


def _pre_advance_step(conn, task_id: str, session_id: str, role: str,
                      state: str, before: str,
                      cycle: _CycleState) -> Advanced | Stop | None:
    """Шаг (б) — предварительный advance по уже готовым артефактам (SPEC
    01M1R8B3ZKXQT0Z0G6QQQDV906, требования 1-4): пробуем перейти по уже
    готовым артефактам ДО шага роли — так цикл не тратит шаг на
    подтверждение очевидного (PLAN.md, поднятый ready ДО возврата из
    эскалации по бюджету; REVIEW.md, вердикт которого уже вынесен).
    Разбор исхода включает часть стоп-кранов (г) — реакцию на отказ по
    его классу и «N шагов без перехода» — они считаются по факту именно
    ЭТОЙ попытки, поэтому естественно живут здесь же, не в отдельной
    функции.

    Реакция на журналируемый отказ — по классу из единого перечня
    `refusal_classes` (SPEC 01M446WEVJXARR5CDED8RE9CCR, требования 1-4),
    одинаково во всех четырёх агентских состояниях: «чинит Оператор»
    (и всё, чего в перечне нет) — `Stop` с первого отказа; «чинит роль»
    (включая guard артефакта) — `None`, вызывающий запускает шаг роли, а
    тот же отказ, повторившийся после завершённого шага той же роли в
    этом визите, — `Stop`.

    `None` — advance не перевёл состояние, а отказ, если был, класса
    «чинит роль»: вызывающий запускает роль как обычно.
    """
    journaled_before = len(store.task_steps(conn, task_id))
    guard_refused = fsm.cmd_advance(task_id, session_id=session_id)

    t = store.get_task(conn, task_id)
    new_state = t["state"]
    if new_state != before:
        # Требование 2 (AC-4): ЭТОТ ЖЕ вызов только что эскалировал по
        # неразрешённому конфликту подтяжки (маркер среди строк,
        # добавленных ИМЕННО этим `cmd_advance`, не более раннего) —
        # если это уже ВТОРАЯ подряд эскалация того же основания (гейт
        # (а) `_rework_gate_blocks` уже дал роли её единственный
        # гарантированный шанс между ними), новых шансов больше не даём:
        # именованная остановка вместо тихого продвижения в generic
        # «advance остановлен на escalated» (не даёт циклу жечь эскалации
        # по кругу).
        just_escalated_via_pull_conflict = any(
            row["action"] == pull.PULL_CONFLICT_ROLE_STEP_MARKER
            for row in store.task_steps(conn, task_id)[journaled_before:])
        if new_state == "escalated" and just_escalated_via_pull_conflict:
            streak = _pull_conflict_marker_streak(store.task_steps(conn, task_id))
            if streak >= 2:
                # Эскалация только что поднята — ANSWER после неё нет,
                # голый `approve` отказал бы (SPEC 01M44ENW1B73Z80PR73HP1C9CG).
                hint = (f"artel.py show {task_id} — реши конфликт вручную; "
                        + config.ESCALATED_ROLE_STEP_HINT.format(id=task_id))
                reason = (f"предварительный advance дважды упёрся в "
                          f"{_PULL_CONFLICT_BASIS_LABEL} без шага роли — "
                          f"решение Оператора")
                return Stop(new_state, reason, hint, True)
        # Требование 2 (SPEC 01M1R8B3ZKXQT0Z0G6QQQDV906): переход уже
        # случился по готовым артефактам — шаг роли этой итерации не
        # нужен, цикл продолжает уже с нового состояния. Не расходует
        # `steps` — ни один агент не звался.
        note = f"шаг {role} не нужен: переход выполнен по готовым артефактам"
        store.journal(conn, task_id, "operator", note, f"{before} -> {new_state}")
        print(f"[{task_id}] {note} ({before} -> {new_state})")
        cycle.idle_steps = 0
        cycle.prev_refusal = None
        return Advanced(before, new_state)

    refusal = _advance_refusal(conn, task_id, journaled_before)
    if guard_refused and refusal is None:
        # guard отказал, не журналировав отказ (подменённый `cmd_advance`
        # без записи): класса не прочитать — прежняя немедленная остановка.
        hint = f"почини артефакт и повтори artel.py advance {task_id}"
        return Stop(state,
                    f"advance отклонён guard'ом артефакта-условия — {hint}",
                    hint, True)
    cycle.prev_refusal = None
    if refusal is not None:
        # Отказ класса «чинит Оператор» (решение, мандат, сбой git/окружения,
        # действие вне перечня) прогон роли не лечит — остановка с первого
        # раза, без шага роли (требование 3).
        operator_class = (refusal_classes.refusal_class(refusal)
                          == refusal_classes.OPERATOR_FIXES)
        # Отказ класса «чинит роль», повторившийся после завершённого шага
        # той же роли в этом визите: роль свой гарантированный шаг уже
        # получила и причину не устранила — дальше решает Оператор
        # (требование 2). Подкласс «роль ещё не закончила» — артефакта роли
        # на ветке ещё нет, как и у нежурналируемого «PLAN.md не ready»:
        # роль дописывает его следующим шагом, от кружения держит порог
        # холостых шагов (`tests/test_auto_cycle.py::
        # test_review_iterations_are_passed_without_the_operator`).
        repeated = (refusal not in ROLE_NOT_FINISHED_REFUSAL_ACTIONS
                    and _role_step_between_repeated_refusals(
                        store.task_steps(conn, task_id), journaled_before,
                        refusal, role))
        if operator_class or repeated:
            hint = f"почини причину и повтори artel.py advance {task_id}"
            return Stop(state, f"{refusal} — {hint}", hint, True)
    cycle.idle_steps += 1
    if cycle.idle_steps >= config.AUTO_STALL_STEPS_LIMIT:
        # Требование 2 (SPEC 01M1KCSTBYF1CRJBSY4P6VYQEA): N шагов подряд без
        # перехода — считает и шаги роли на отказах класса «чинит роль» с
        # разными действиями (SPEC 01M446WEVJXARR5CDED8RE9CCR, требование
        # 7). Хвост «, последний отказ: …» — только если ПОСЛЕДНИЙ из N
        # шагов журналировал отказ (ANSWER-1, вопрос 3): его отсутствие
        # само по себе несёт факт «агент продолжал работу».
        tail = f", последний отказ: {refusal}" if refusal is not None else ""
        reason = f"цикл не сходится: {cycle.idle_steps} шагов без перехода{tail}"
        hint = (f"artel.py log {task_id} — глянь, что происходит на "
                f"последних шагах, затем artel.py advance {task_id}")
        return Stop(state, reason, hint, True)
    return None


def _role_run_step(conn, task_id: str, session_id: str, role: str,
                   state: str, before: str, steps: int,
                   wait_zone: bool) -> RoleRan | Stop:
    """Шаг (в) — запуск шага роли и разбор исхода: успешное завершение
    (включая эффект вроде эскалации внутри самого шага) против отказа
    `run` стартовать (пауза, занятость зоны, бюджет, лимит
    параллельности). Отказ стартовать `cmd_run` сообщает единственным
    способом — `sys.exit` с текстом; в цикле текст печатаем сами:
    пойманный `SystemExit` нигде не покажется.

    `wait_zone` (SPEC 01M1VBEAWZW4EBZHKMGNBBK648, требования 1, 3,
    AC-1..AC-4, AC-8): эффективный режим — `wait_zone or config.
    AUTO_WAIT_ZONE_DEFAULT` (AC-5). Отказ занятости зоны в этом режиме
    не останавливает цикл — `_wait_for_zone` ждёт освобождения (либо
    возвращает `Stop` по исчерпанному потолку, требование 3, по потере
    lease или по команде `stop`) и, если зона освободилась, ЭТА ЖЕ
    функция повторяет `runner.cmd_run` тем же вызовом (AC-3) — без
    выхода наружу и без ручного перезапуска.
    """
    while True:
        run_journaled_before = len(store.task_steps(conn, task_id))
        try:
            runner.cmd_run(task_id, session_id=session_id)
        except SystemExit as exc:
            print(str(exc))
            # Пауза (SPEC T070, требование 2) — не «эскалация по бюджету»:
            # причина должна быть видна Оператору в итоговом сообщении, а не
            # потеряться среди прочих отказов `run`. Причина — по тому, что
            # реально журналировал ИМЕННО этот вызов `cmd_run`
            # (`_run_paused_refusal`), а не по независимому текущему опросу
            # `pause.is_paused`: тот путал бы паузу с ОДНОВРЕМЕННЫМ отказом по
            # бюджету/лимиту параллельных задач, если Оператор выставил оба
            # (REVIEW.md T070, итерация 2, замечание 1).
            if _run_paused_refusal(conn, task_id, run_journaled_before):
                reason, hint = config.AUTO_STOP_PAUSE
                # Пауза — действие самого Оператора (ANSWER-1, вопрос 2): он
                # уже знает о причине остановки, алерт был бы уведомлением о
                # собственном же решении.
                return Stop(state, reason, hint.format(id=task_id), False)
            # Занятость зоны (SPEC 01M1P9QAG65GVF69YJEV0V18D9, требование 3) —
            # причина внешняя (держит другая задача), не буксование ЭТОГО
            # агента: `status`/`doctor` берут на себя объяснение, кто держит
            # зону (требование 4), алерт буксования не открывается.
            if _run_zone_wait_refusal(conn, task_id, run_journaled_before):
                if wait_zone or config.AUTO_WAIT_ZONE_DEFAULT:
                    wait_outcome = _wait_for_zone(conn, task_id, session_id, state)
                    if wait_outcome is not None:
                        return wait_outcome
                    # Зона освободилась — повторяем run тем же вызовом
                    # (AC-3), без выхода из этой функции.
                    continue
                reason, hint = config.AUTO_STOP_ZONE_WAIT
                return Stop(state, reason, hint.format(id=task_id), False)
            # Стоп-кран волны, часть 2 (01M1THKRK8HPXA7Y2SRB0RFTN2, требования
            # 1, 3-4) — причина уже видна первой строкой `doctor` и пометкой
            # `status` у каждой задачи target self: алерт буксования здесь
            # был бы дублем уже открытого incident-алерта.
            if _run_wave_breaker_refusal(conn, task_id, run_journaled_before):
                reason, hint = config.AUTO_STOP_WAVE_BREAKER
                return Stop(state, reason, hint.format(id=task_id), False)
            # Конверт эпика и `start_after` (SPEC 01M5TBCY7WTN121S136XP2C6SR,
            # требование 18) — причина в решении Оператора (поднять конверт)
            # или в другой задаче, не буксование агента: своя подсказка,
            # без алерта `attention`.
            first_step = _run_first_step_refusal(conn, task_id,
                                                 run_journaled_before)
            if first_step is not None:
                reason, hint = first_step
                return Stop(state, reason, hint, False)
            checkpoint_refusal = store.review_checkpoint_refusal(
                conn, task_id, config.STATE_ROLE.get(state))
            if checkpoint_refusal:
                return Stop(store.get_task(conn, task_id)["state"],
                            checkpoint_refusal, f"artel.py show {task_id}", False,
                            review_checkpoint=True)
            return Stop(state, "run отказался стартовать",
                        f"artel.py budget {task_id} <usd> или artel.py kill {task_id}",
                        True)
        else:
            break

    # Состояние перечитываем: упавший агент и исчерпанный потолок уводят
    # задачу в escalated изнутри run — `before`/`state` здесь ещё след
    # предыдущей роли (для сообщения ниже), не текущего перечитанного
    # состояния.
    t = store.get_task(conn, task_id)
    new_state = t["state"]
    # Живой вывод агента уже был на экране и в логе — здесь только сводка
    # шага и ссылка на лог прогона (требование 6). Advance по СВЕЖЕМУ
    # результату этого шага цикл не зовёт отдельно — тем же вызовом
    # займётся предварительный `advance` следующей итерации (или, если
    # роли в новом состоянии больше нет, финальный стоп ниже цикла).
    print(f"[{task_id}] auto шаг {steps}/{config.AUTO_MAX_STEPS}: {role} "
          f"{before} -> {new_state}, "
          f"лог: {agent_log.last_agent_log(task_id, role)}")
    return RoleRan(role, before, new_state)


def _cmd_auto(conn, task_id: str, session_id: str, wait_zone: bool = False) -> None:
    """Цикл `_auto_cycle` и сверка «кругов до кода» с порогом на его выходе
    (SPEC 01M59DP2GV3SAN54M562CQY42R, требование 6): переход в состояние без
    роли (`escalated`) выходит из цикла, и сверка обязана случиться в том же
    вызове `auto`, на какой бы остановке цикл ни вышел."""
    # Неподдержанный проект (SPEC 01M5W27CY7K7NR9347NKD8F0NX, требование
    # 4) — на входе цикла, до предварительного advance, опроса CI и git:
    # отказ одного `run` внутри цикла пришёл бы после них.
    runner.refuse_unsupported_project(conn, task_id, "auto")
    _auto_cycle(conn, task_id, session_id, wait_zone)
    rounds.raise_once(conn, task_id)


def _auto_cycle(conn, task_id: str, session_id: str, wait_zone: bool = False) -> None:
    """Цикл advance+run, пока в шаге работает агент, — до места, где нужен
    человек. После разбора (SPEC «R1» 01M1SC40NT8T1WFKKKJ67CK96Z) —
    короткая композиция именованных шагов: (а) `_rework_gate_blocks`, (б)
    `_pre_advance_step`, (в) `_role_run_step`, (г) `_step_limit_stop` (и
    часть стоп-кранов внутри (б)), (д) `auto_stop` — вызывается на каждом
    `Stop` и ниже цикла на финальной остановке.
    """
    t = store.get_task(conn, task_id)
    state = t["state"]
    # pid и сессия цикла — по ним `answer` узнаёт lease живого цикла, а
    # надзор эпика — старт своего дочернего (SPEC 01M6HVPMYY2Q56JZ64KD28FTWK,
    # требование 11).
    store.journal(conn, task_id, "operator", zone_lock.AUTO_START_ACTION,
                  f"состояние {state}, лимит {config.AUTO_MAX_STEPS} шагов, "
                  f"pid {os.getpid()}", session_id=session_id)
    print(f"[{task_id}] auto: старт из {state}, "
          f"лимит {config.AUTO_MAX_STEPS} шагов за вызов")
    journaled_since = len(store.task_steps(conn, task_id))

    steps = 0
    role = runner.step_role(t)
    cycle = _CycleState()

    # `verifying` не входит в STATE_ROLE (нет агентской роли, SPEC T086) —
    # условие цикла держит его отдельным дизъюнктом, не значением `role`:
    # состояние достижимо и как стартовое для всего вызова, и как исход
    # обычного шага изнутри цикла (review -> verifying при approved
    # вердикте, ADR-0009) — второе разрешает войти в опрос, даже если
    # `role` к этому моменту уже `None`.
    #
    # Канареечная задача (SPEC 01M1NEEWH5K1XPFRDGRMPYSBXJ, требование
    # 11/AC-11) в опрос НЕ входит вовсе: `_advance_verifying_poll` ждёт
    # реальный CI ветки, которого у неё нет и не будет (нет Draft MR,
    # нет origin) — без этого исключения цикл спал бы внутри ЭТОГО ЖЕ
    # вызова `AUTO_MAX_STEPS`-независимым `time.sleep` до самого потолка
    # `config.VERIFYING_CEILING_SEC` (боевое значение — часы), и только
    # тогда возвращал бы управление `canary._drive_task` — тот убивает
    # задачу на `verifying` сразу (`_kill_at_verifying`), но не успевает
    # даже начать: весь прогон канарейки блокируется здесь первым же
    # входом в `verifying` (диагностировано ANSWER-2/ANSWER-3, инцидент
    # 04-05.09 — часовые «зависания» шагов developer этой же задачи).
    while role is not None or (state == "verifying" and not t["is_canary"]):
        checkpoint_refusal = store.review_checkpoint_refusal(conn, task_id)
        if checkpoint_refusal:
            auto_stop(conn, task_id, store.get_task(conn, task_id)["state"],
                      checkpoint_refusal, f"artel.py show {task_id}", alert=False,
                      review_checkpoint=True)
            return
        # Цвет CI main после слияний доводится между шагами любой задачи
        # (SPEC 01M91HJWSKEQRK9F21A8Q7N3ZY, требование 9): частоту держит
        # таблица `merge_ci_watch`, исход пишется в журнал задачи слияния.
        merge_ci.settle(conn)
        if _stop_requested:
            # SPEC 01M1NWCHVTYQ0M8PCJ1YJ2N78P требование 5, AC-9:
            # проверяется ИМЕННО на границе между шагами (верх цикла,
            # после того как прошлый run+advance уже отработал целиком)
            # — уже начатый шаг сигнал не прерывает, доиграет своим
            # чередом. Вторая точка того же исхода — прерванное ожидание
            # зоны (`_wait_for_zone`, ANSWER-2 п.2), поэтому поля стопа
            # собирает общий `_stop_command_stop`.
            stop = _stop_command_stop(conn, task_id, state)
            auto_stop(conn, task_id, stop.state, stop.reason, stop.hint,
                      alert=stop.alert)
            return
        hook_stop = _hook_refusal_stop(conn, task_id, state, journaled_since)
        if hook_stop is not None:
            auto_stop(conn, task_id, hook_stop.state, hook_stop.reason,
                      hook_stop.hint, alert=hook_stop.alert)
            return
        if state == "verifying":
            if _advance_verifying_poll(conn, task_id, session_id):
                return
            rounds.raise_once(conn, task_id)
            t = store.get_task(conn, task_id)
            state = t["state"]
            role = runner.step_role(t)
            continue

        limit_stop = _step_limit_stop(conn, task_id, state, steps)
        if limit_stop is not None:
            auto_stop(conn, task_id, limit_stop.state, limit_stop.reason,
                      limit_stop.hint, alert=limit_stop.alert)
            return
        before = state

        if not _rework_gate_blocks(conn, task_id, state, role):
            outcome = _pre_advance_step(conn, task_id, session_id, role,
                                        state, before, cycle)
            if isinstance(outcome, Stop):
                auto_stop(conn, task_id, outcome.state, outcome.reason,
                          outcome.hint, alert=outcome.alert)
                return
            if isinstance(outcome, Advanced):
                rounds.raise_once(conn, task_id)
                t = store.get_task(conn, task_id)
                state = t["state"]
                role = runner.step_role(t)
                continue

        steps += 1
        outcome = _role_run_step(conn, task_id, session_id, role, state,
                                 before, steps, wait_zone)
        if isinstance(outcome, Stop):
            auto_stop(conn, task_id, outcome.state, outcome.reason,
                      outcome.hint, alert=outcome.alert,
                      review_checkpoint=outcome.review_checkpoint)
            return
        rounds.raise_once(conn, task_id)
        t = store.get_task(conn, task_id)
        state = t["state"]
        role = runner.step_role(t)

    merge_ci.settle(conn)
    reason, hint = auto_stop_advice(conn, task_id, state)
    checkpoint_stop = (store.review_checkpoint_refusal(conn, task_id) is not None
                       and store.review_checkpoint_facts(conn, task_id)["checkpoint"] is not None)
    auto_stop(conn, task_id, state, reason, hint,
              alert=False if checkpoint_stop else _final_stop_raises_alert(state, steps),
              review_checkpoint=checkpoint_stop)


# ===== Надзор эпика `auto --epic` (SPEC 01M5TBF7JRZ6FGRR4K53KPAJDS) =====
#
# Отвязанный долгоживущий процесс: на каждом опросе разбирает задачи
# эпика (`_epic_view`), запускает готовым отвязанные `auto <id>` в пределах
# лимитов и спит `EPIC_POLL_SEC`. Блокировка — строка `epic_supervisors`
# (не lease), дочерние — строки `epic_children`; их живость — по pid и
# времени старта процесса (`lease.process_alive`). Записи журнала надзора
# по эпику — `task_id` = id эпика, `target` = проект эпика, автор
# `store.EPIC_SUPERVISOR_ACTOR`.

EPIC_POLL_SEC = 15
# Период опроса открытого эпика, у которого нет неокончательных задач (SPEC
# 01M6HVPMYY2Q56JZ64KD28FTWK, требование 9): надзор ждёт новых задач эпика,
# а не завершается сам.
EPIC_IDLE_POLL_SEC = 5 * 60
EPIC_DEFAULT_PARALLEL = 1
EPIC_GATE_STATES = ("spec_gate", "acceptance", "merge_gate")
EPIC_SUPERVISOR_START_ACTION = "надзор эпика запущен"
EPIC_SUPERVISOR_END_ACTION = "надзор эпика завершён"
EPIC_SUPERVISOR_STOP_ACTION = "надзор эпика остановлен"
EPIC_SUPERVISOR_ABORT_ACTION = "надзор эпика оборван"
EPIC_SUPERVISOR_REFUSED_ACTION = "надзор эпика не запущен: жив другой"
EPIC_LOCK_DROPPED_ACTION = "мёртвая блокировка надзора эпика снята"
EPIC_CHILD_LAUNCH_ACTION = "надзор эпика: запущен дочерний auto"
EPIC_CHILD_LOST_ACTION = ("надзор эпика: дочерний auto вышел без записи об "
                          "остановке")
# Явное разрешение перезапуска задачи после остановки не на гейте —
# запись команды `epic retry` (требование 5).
EPIC_RETRY_ACTION = "epic retry: перезапуск разрешён"
# Отказ `run` по глобальному лимиту — литерал записи `runner.cmd_run`:
# место не освободилось, задача остаётся в очереди (требование 6).
_GLOBAL_LIMIT_REFUSAL_ACTION = "run отклонён: лимит параллельных задач"
# Остановка дочернего `auto` в этих состояниях — не «не на гейте»: из гейта
# и эскалации задачу выводит сам Оператор, окончательная не продолжается.
_NOT_HOLDING_STOP_STATES = EPIC_GATE_STATES + ("awaiting_human", "escalated",
                                               "done", "killed")
# Записи остановки цикла `auto`: первая из них после запуска дочернего
# задаёт причину его выхода (SPEC 01M6HVPMYY2Q56JZ64KD28FTWK, требование 4).
_CYCLE_END_ACTIONS = (zone_lock.AUTO_STOPPED_ACTION,
                      zone_lock.CYCLE_ABORTED_ACTION)
# Предел аварийных выходов дочернего подряд и запись надзора о нём
# (требование 4): актор — надзор, имя вне перечня `_operator_actions`.
EPIC_CRASH_LIMIT = 3
EPIC_CRASH_LIMIT_ACTION = "надзор эпика: предел аварий дочернего auto"
# Признак выхода после `pause --now` — запись `pause.cmd_pause_now`
# (требование 5); `pause.py` этого литерала константой не выносит.
_PAUSE_NOW_KILLED_ACTION = "pause --now: процесс агента прерван"
# Штатные отказы самого дочернего — удержание до действия Оператора, не
# авария (требование 3).
_NAMED_REFUSAL_ACTIONS = (AUTO_LEASE_REFUSED_ACTION,
                          runner.UNSUPPORTED_PROJECT_ACTION)
# Остановки ожидания зоны, которые снимает и снятое ожидание (требование 6).
_ZONE_WAIT_STOP_REASONS = (_ZONE_WAIT_CEILING_REASON,
                           _ZONE_WAIT_LEASE_LOST_REASON)
# Подъём бюджета из `escalated` пишет `state -> …` актора `operator` с этой
# деталью (`budget.cmd_budget`): это `budget`, не `approve`, — счёт аварий
# он не сбрасывает.
_BUDGET_RETURN_DETAIL = "бюджет поднят, продолжаем"
# Запись `zones-extend` (и `answer` с одним мандатом зон): после перечня
# путей ничего нет — счёт аварий не сбрасывает (требование 4).
_ZONES_EXTEND_ANSWER = re.compile(r"ANSWER создан \(мандат на расширение зон: "
                                  r"[^;()]*\)")
_PID_IN_DETAIL = re.compile(r"\bpid (\d+)")
# Места `parallel` эпика не занимает живой дочерний задачи, ждущей CI или
# Оператора (требование 7); ожидание зоны — отдельной проверкой.
_PLACELESS_STATES = EPIC_GATE_STATES + ("escalated", "awaiting_human",
                                        "verifying")

_epic_stop_requested = False
_epic_sleeping = False


class _EpicStopDuringSleep(Exception):
    """Сон надзора прерван SIGTERM (`epic stop`): бросается из обработчика
    сигнала, только пока `_epic_sleeping` взведён, — приём
    `_StopDuringZoneWait`."""


def _on_epic_sigterm(signum, frame) -> None:
    global _epic_stop_requested
    _epic_stop_requested = True
    if _epic_sleeping:
        raise _EpicStopDuringSleep()


def _epic_sleep(seconds: float = EPIC_POLL_SEC) -> None:
    global _epic_sleeping
    if _epic_stop_requested:
        return
    try:
        _epic_sleeping = True
        if not _epic_stop_requested:
            time.sleep(seconds)
    except _EpicStopDuringSleep:
        pass
    finally:
        _epic_sleeping = False


def _operator_actions() -> tuple[tuple, tuple]:
    """(действия, префиксы действий) записей команд Оператора, открывающих
    перезапуск (требование 4): `approve`/`reject`/`budget` — переходы
    `state -> …` автора `operator`; `answer`/`zones-extend` — «ANSWER
    создан…»; `pause`/`pause --now`; `resume` пишет журнал, только снимая
    паузу или после остановки цикла командой `stop` (`pause.cmd_resume`).
    Записи цикла `auto` и запуска дочернего в
    перечень не входят. Отложенный импорт: `amend` тянет граф гейтов."""
    from . import amend, ci_rerun
    return (("бюджет изменён", "resume", amend.AMEND_ACTION,
             ci_rerun.CI_RERUN_ACTION, EPIC_RETRY_ACTION),
            ("state -> ", "ANSWER создан", "pause"))


def _is_operator_action(row, actions: tuple, prefixes: tuple) -> bool:
    return row["actor"] == "operator" and (
        row["action"] in actions or row["action"].startswith(prefixes))


@dataclass
class _ChildRun:
    """Один запуск дочернего `auto` задачи по её журналу (SPEC
    01M6HVPMYY2Q56JZ64KD28FTWK, требование 4): записи окна запуска без
    записей самого надзора, исход и запись, от которой ищется действие
    Оператора."""
    pid: int | None
    begin_id: float
    rows: list
    outcome: str
    anchor: object
    stop: object
    lost: bool
    exit_id: float


_RUN_STOPPED, _RUN_CRASH, _RUN_NAMED, _RUN_PAUSE_NOW = (
    "остановка", "авария", "именованный отказ", "выход после pause --now")


def _pid_in(detail: str | None) -> int | None:
    match = _PID_IN_DETAIL.search(detail or "")
    return int(match.group(1)) if match else None


def _run_begins(rows: list, child) -> list[tuple[int, int | None]]:
    """(индекс первой записи окна, pid) каждого запуска дочернего задачи.

    Запуск — запись `EPIC_CHILD_LAUNCH_ACTION`; она пишется после `Popen`,
    и «auto старт» быстрого дочернего может лечь раньше неё — такая запись
    с тем же pid начинает окно (ANSWER-4, п. 1). Окно последнего дочернего
    начинается точно — после `step_id` его строки `epic_children`
    (максимум журнала до `Popen`); строка без записи запуска (запуск
    оборван до неё) — окно по ней же."""
    begins: list = []
    previous = -1
    for index, row in enumerate(rows):
        if not (row["actor"] == store.EPIC_SUPERVISOR_ACTOR
                and row["action"] == EPIC_CHILD_LAUNCH_ACTION):
            continue
        pid = _pid_in(row["detail"])
        begin = index
        if pid is not None:
            begin = next((early for early in range(previous + 1, index)
                          if rows[early]["action"] == zone_lock.AUTO_START_ACTION
                          and _pid_in(rows[early]["detail"]) == pid), index)
        begins.append((begin, pid))
        previous = index
    if child is not None:
        exact = next((index for index, row in enumerate(rows)
                      if row["id"] > child["step_id"]), len(rows))
        if begins and begins[-1][1] == child["pid"]:
            begins[-1] = (min(begins[-1][0], exact), child["pid"])
        else:
            begins.append((exact, child["pid"]))
    return begins


def _child_runs(rows: list, child) -> list[_ChildRun]:
    """Запуски дочернего задачи по порядку с исходом каждого (требования
    3-5). Исход задаёт первая запись остановки цикла после запуска; записи
    цикла после неё без нового запуска его не меняют. Именованный отказ —
    удержание; «auto старт» и первая остановка «auto остановлен» — штатная
    остановка; запись `pause --now` — не авария; иначе (нет старта, нет
    остановки, первая — «цикл оборван») — авария.

    `exit_id` — место выхода в журнале для счёта аварий подряд: «цикл
    оборван» либо запись надзора о выходе без записи остановки, без неё —
    граница окна."""
    begins = _run_begins(rows, child)
    runs = []
    for k, (begin, pid) in enumerate(begins):
        end = begins[k + 1][0] if k + 1 < len(begins) else len(rows)
        window = rows[begin:end]
        own = [row for row in window
               if row["actor"] != store.EPIC_SUPERVISOR_ACTOR]
        lost = next((row for row in window
                     if row["action"] == EPIC_CHILD_LOST_ACTION), None)
        stop = next((row for row in own if row["action"] in _CYCLE_END_ACTIONS),
                    None)
        started = any(row["action"] == zone_lock.AUTO_START_ACTION for row in own)
        named = next((row for row in own
                      if row["action"] in _NAMED_REFUSAL_ACTIONS), None)
        pause_now = next((row for row in own if row["actor"] == "operator"
                          and row["action"] == _PAUSE_NOW_KILLED_ACTION), None)
        exit_id = rows[end]["id"] - 0.5 if end < len(rows) else float("inf")
        if named is not None:
            outcome, anchor = _RUN_NAMED, named
        elif (started and stop is not None
              and stop["action"] == zone_lock.AUTO_STOPPED_ACTION):
            outcome, anchor = _RUN_STOPPED, stop
        elif pause_now is not None:
            outcome, anchor = _RUN_PAUSE_NOW, pause_now
        else:
            outcome, anchor = _RUN_CRASH, stop
            if stop is not None:
                exit_id = stop["id"]
            elif lost is not None:
                exit_id = lost["id"]
        begin_id = rows[begin]["id"] if begin < len(rows) else float("inf")
        runs.append(_ChildRun(pid, begin_id, own, outcome, anchor, stop,
                              lost is not None, exit_id))
    return runs


def _resets_crash_count(row) -> bool:
    """Действие Оператора из перечня сброса счёта аварий (требование 4):
    `epic retry`, `answer` (кроме записи вида `zones-extend`),
    `approve`/`reject` (`state -> …` актора `operator`, кроме подъёма
    бюджета), `amend-tests`, `resume` — снявший паузу и после `stop`."""
    if row["actor"] != "operator":
        return False
    from . import amend
    action = row["action"]
    if action in (EPIC_RETRY_ACTION, amend.AMEND_ACTION, "resume"):
        return True
    if action.startswith("state -> "):
        return row["detail"] != _BUDGET_RETURN_DETAIL
    if action.startswith("ANSWER создан"):
        return _ZONES_EXTEND_ANSWER.fullmatch(action) is None
    return False


def _crash_streak(rows: list, runs: list) -> int:
    """Аварийные выходы подряд к концу журнала: аварии, не разделённые
    действием из перечня сброса. Штатные остановки, прочие действия и
    смена состояния задачи серию не прерывают."""
    events = sorted([(run.exit_id, True) for run in runs
                     if run.outcome == _RUN_CRASH]
                    + [(row["id"], False) for row in rows
                       if _resets_crash_count(row)])
    streak = 0
    for _, crash in events:
        streak = streak + 1 if crash else 0
    return streak


def _operator_acted_after(rows: list, anchor) -> bool:
    actions, prefixes = _operator_actions()
    return any(row["id"] > anchor["id"]
               and _is_operator_action(row, actions, prefixes) for row in rows)


def _note_crash_limit(conn, epic_id: str, task_id: str, run: _ChildRun,
                      rows: list, streak: int) -> None:
    """Запись журнала задачи и тревога `attention` о пределе аварий — один
    раз на серию: запись уже есть в окне последнего запуска — второй нет."""
    if any(row["action"] == EPIC_CRASH_LIMIT_ACTION and row["id"] >= run.begin_id
           for row in rows):
        return
    detail = (f"эпик {epic_id}: аварийных выходов подряд — {streak}, "
              f"последний pid {run.pid}; перезапуска нет до действия "
              f"Оператора (artel.py epic retry {epic_id} {task_id})")
    store.journal(conn, task_id, store.EPIC_SUPERVISOR_ACTOR,
                  EPIC_CRASH_LIMIT_ACTION, detail)
    alerts.raise_attention_alert(
        conn, task_id, f"[{task_id}] {EPIC_CRASH_LIMIT_ACTION}: {detail}")
    print(f"[{epic_id}] {task_id}: {EPIC_CRASH_LIMIT_ACTION}: {detail}")


def _zone_wait_lifted(conn, t) -> bool:
    """Ожидание зоны снято (требование 6): держатель окончательный, вне
    `BLOCKING_STATES`, зону не держит по политике проекта или ожидание
    снято `zone-release` — `zone_lock.blocking_conflict` конфликта не
    видит."""
    return (t["state"] == "in_dev"
            and zone_lock.blocking_conflict(conn, t["id"], t) is None)


@dataclass
class _SupervisorMemory:
    """Память процесса надзора между опросами — только номер опроса,
    заметившего аварийный выход дочернего (якорь паузы требования 4): на
    нём аварийная задача не перезапускается. Счёт аварий — по журналу;
    новый процесс надзора начинает с пустой памятью."""
    poll: int = 0
    noticed: dict = field(default_factory=dict)


def _child_hold(conn, epic_id: str, t, child, memory: _SupervisorMemory,
                queue_free: set) -> str | None:
    """Статус задачи, чей последний дочерний `auto` надзора не жив; `None`
    — задача не держится и готова по общим правилам (SPEC
    01M6HVPMYY2Q56JZ64KD28FTWK, требования 1, 3-6).

    Штатная остановка не на гейте и именованный отказ держат задачу до
    действия из `_operator_actions` после записи остановки (отказа);
    остановку ожидания зоны снимает и снятое ожидание. Авария —
    перезапуск со следующего опроса, после трёх подряд — удержание до
    действия из перечня сброса. Отказ `run` по глобальному лимиту — не
    остановка, задача в очереди. Выход без записи об остановке помечается
    записью задачи один раз. `queue_free` пополняется задачами, которые
    очередь зоны для задачи эпика не держат (требование 6)."""
    task_id = t["id"]
    rows = store.task_steps(conn, task_id)
    runs = _child_runs(rows, child)
    run = runs[-1]
    if run.stop is None and not run.lost:
        store.journal(conn, task_id, store.EPIC_SUPERVISOR_ACTOR,
                      EPIC_CHILD_LOST_ACTION,
                      f"эпик {epic_id}: pid {child['pid']} не жив, записи "
                      f"«{zone_lock.AUTO_STOPPED_ACTION}» нет")
    if any(row["action"] == _GLOBAL_LIMIT_REFUSAL_ACTION for row in run.rows):
        return None
    if t["paused"]:
        return _HELD
    if run.outcome == _RUN_CRASH:
        # Исход пересчитывается на каждом опросе: запись `pause --now` могла
        # лечь позже, чем опрос заметил выход (ANSWER-4, п. 2).
        noticed = memory.noticed.setdefault((task_id, child["pid"]), memory.poll)
        if noticed == memory.poll:
            return _CRASH_WAIT
        streak = _crash_streak(rows, runs)
        if streak >= EPIC_CRASH_LIMIT:
            _note_crash_limit(conn, epic_id, task_id, run, rows, streak)
            queue_free.add(task_id)
            return _CRASH_LIMIT
        return None
    reason = ""
    if run.outcome == _RUN_STOPPED:
        stop_state, _, reason = (run.anchor["detail"] or "").partition(": ")
        if stop_state in _NOT_HOLDING_STOP_STATES:
            return None
    if _operator_acted_after(rows, run.anchor):
        return None
    if run.outcome == _RUN_NAMED or reason in (_STOP_COMMAND_REASON,
                                               config.AUTO_STOP_PAUSE[0]):
        queue_free.add(task_id)
    if reason.startswith(_ZONE_WAIT_STOP_REASONS) and _zone_wait_lifted(conn, t):
        return _ZONE_FREE
    return _HELD


def _first_in_zone_queue(conn, task_id: str, view) -> bool:
    """Задача, с которой ожидание зоны снято, — первая по
    `zone_lock.queue_order` среди задач очереди, которые её держат
    (требование 6): очередь для задачи эпика не держат задачи вне этого
    эпика и задачи из `view.queue_free`."""
    t = store.get_task(conn, task_id)
    members = zone_lock._queue_members(conn, task_id, t,
                                       zone_lock._own_paths(t["zones"]))
    for other in zone_lock.queue_order(conn, list(members)):
        if other == task_id:
            return True
        if other in view.status and other not in view.queue_free:
            return False
    return True


def _takes_place(conn, t) -> bool:
    """Живой дочерний занимает место `parallel` эпика, только если у задачи
    идёт агентный шаг или она к нему готова (требование 7): ожидание зоны,
    CI и Оператора места не занимает."""
    return (t["state"] not in _PLACELESS_STATES
            and zone_lock.wait_minutes(conn, t["id"]) is None)


# Ожидание людей проекта (SPEC 01M5XZ9Z68V75VXF5Z66C708T4, требование 9):
# остановка без удержания места — не перезапуск, не лимит эпика, не Оператор.
_AWAITING = "ждёт людей проекта"
_RUNNING, _WAITING, _HELD, _BUSY, _READY, _DEPENDS, _BLOCKED = (
    "под дочерним auto", "ждёт Оператора на гейте или в эскалации",
    "ждёт действия Оператора после остановки не на гейте",
    "под чужим живым lease", "готова", "ждёт start_after",
    "заблокирована без решения Оператора вне гейта")
_CRASH_WAIT, _CRASH_LIMIT, _ZONE_FREE, _ZONE_QUEUE = (
    "аварийный выход дочернего auto — перезапуск со следующего опроса",
    "предел аварий дочернего auto — ждёт действия Оператора",
    "ожидание зоны снято",
    "ожидание зоны снято — впереди в очереди зоны задача эпика")


@dataclass
class _EpicView:
    """Разбор задач эпика одного опроса надзора; `queue_free` — задачи,
    которые очередь зоны для задачи эпика не держат."""
    status: dict = field(default_factory=dict)
    why: dict = field(default_factory=dict)
    ready: list = field(default_factory=list)
    running: set = field(default_factory=set)
    free: int = 0
    live: bool = False
    queue_free: set = field(default_factory=set)


def _epic_view(conn, epic, memory: _SupervisorMemory | None = None) -> _EpicView:
    """Состояние линии эпика (требования 6, 7, 12): статус каждой
    неокончательной задачи, готовые к запуску по порядку эпика, свободные
    места и признак «надзору есть ради чего жить».

    `memory` — память процесса надзора между опросами; без неё вызов —
    первый опрос."""
    memory = memory if memory is not None else _SupervisorMemory()
    view = _EpicView()
    epic_id = epic["id"]
    tasks = store.epic_tasks(conn, epic_id)
    children = store.last_epic_children(conn, epic_id)
    awaiting = {t["id"] for t in tasks if t["state"] == "awaiting_human"}
    view.running = {task_id for task_id, child in children.items()
                    if task_id not in awaiting
                    and lease.process_alive(child["pid"], child["host"],
                                            child["started_at"])}
    # Живые lease пульта — тем же счётом, что `parallel_limit` (задачи с
    # пустым id нет — в счёт идут все строки).
    busy = {row["task_id"] for row in parallel_limit.busy_other_tasks(conn, "")}
    envelope = epic["envelope_usd"]
    exhausted = (envelope is not None
                 and budget.epic_spent(conn, epic_id) >= envelope)
    depends: dict = {}
    for t in tasks:
        task_id, state = t["id"], t["state"]
        if state in fsm.TERMINAL_STATES:
            continue
        if t["paused"]:
            view.queue_free.add(task_id)
        if task_id in awaiting:
            status = _AWAITING
        elif task_id in view.running:
            status = _RUNNING
        elif (state in EPIC_GATE_STATES or state == "escalated"
              or verify.waiting(conn, t)):
            # Ожидание ручной проверки — ждёт Оператора, как гейт (SPEC
            # 01M6F3DKM3KB2JYMD0J50YRBPE, требование 5): признак — само
            # ожидание текущего визита, не `verifying` целиком, — красный
            # CI по-прежнему удерживается `_child_hold`.
            status = _WAITING
        elif task_id in children and (hold := _child_hold(
                conn, epic_id, t, children[task_id], memory,
                view.queue_free)) is not None:
            status = hold
        elif task_id in busy:
            status = _BUSY
        elif merge_after.role_step_started(conn, task_id):
            status = _READY
        else:
            waiting, dead = merge_after.start_after_pending(conn, t)
            if dead:
                status = _BLOCKED
                view.why[task_id] = ("start_after на "
                                     + ", ".join(f"{d} ({s})" for d, s in dead))
            elif exhausted:
                status = _BLOCKED
                view.why[task_id] = "исчерпан конверт эпика до первого шага роли"
            elif waiting:
                status = _DEPENDS
                depends[task_id] = [dep for dep, _ in waiting]
            else:
                status = _READY
        view.status[task_id] = status

    def can_finish(task_id: str, seen: frozenset) -> bool:
        # Зависимость вне эпика (или уже окончательная) ждать есть смысл —
        # мёртвые отсеяны выше; внутри эпика — по её собственному статусу.
        status = view.status.get(task_id)
        if status is None or status not in (_BLOCKED, _DEPENDS):
            return True
        if status == _BLOCKED or task_id in seen:
            return False
        return all(can_finish(dep, seen | {task_id}) for dep in depends[task_id])

    for task_id in depends:
        if not can_finish(task_id, frozenset()):
            view.status[task_id] = _BLOCKED
            view.why[task_id] = ("start_after на заблокированную задачу: "
                                 + ", ".join(depends[task_id]))
    # Снятое ожидание зоны — в порядке очереди зоны, не эпика (требование 6).
    for task_id in [tid for tid, s in view.status.items() if s == _ZONE_FREE]:
        view.status[task_id] = (_READY if _first_in_zone_queue(conn, task_id, view)
                                else _ZONE_QUEUE)
    view.live = any(status != _BLOCKED for status in view.status.values())
    view.ready = [t["id"] for t in tasks if view.status.get(t["id"]) == _READY]
    parallel = epic["parallel"] or EPIC_DEFAULT_PARALLEL
    others = busy - view.running
    by_id = {t["id"]: t for t in tasks}
    # Место `parallel` — только идущий или готовый шаг (требование 7);
    # глобальная оценка считает всех живых дочерних, как `runner.cmd_run`
    # (требование 8).
    placed = [task_id for task_id in view.running
              if _takes_place(conn, by_id[task_id])]
    view.free = min(parallel - len(placed),
                    config.MAX_PARALLEL_TASKS - len(view.running) - len(others))
    return view


def _epic_journal(conn, epic, action: str, detail: str) -> None:
    store.journal(conn, epic["id"], store.EPIC_SUPERVISOR_ACTOR, action,
                  detail, target=epic["project"])


def _end_supervision(conn, epic, reason: str) -> None:
    """Самостоятельное завершение надзора (требования 9, 12, 13): запись
    журнала эпика и алерт `kind=attention` Оператору по эпику."""
    _epic_journal(conn, epic, EPIC_SUPERVISOR_END_ACTION, reason)
    alerts.raise_attention_alert(
        conn, epic["id"], f"[{epic['id']}] надзор эпика завершён: {reason}")
    print(f"[{epic['id']}] надзор эпика завершён: {reason}")


def _end_reason(view: _EpicView) -> str:
    if not view.status:
        # Открытый эпик без неокончательных задач надзор не завершает —
        # сюда доходит только закрытый (требования 9, 10).
        return "эпик закрыт, все задачи эпика окончательны"
    blocked = "; ".join(f"{task_id} — {view.why.get(task_id, _BLOCKED)}"
                        for task_id in view.status)
    return f"оставшиеся задачи заблокированы без решения Оператора вне гейта: {blocked}"


def _launch_epic_child(conn, epic, task_id: str, observation_id: str,
                       launch_child):
    """Дочерний `auto <id>` готовой задачи (требования 7, 9): задача —
    в наборе наблюдения эпика до запуска (в том числе снова, если `stop`
    её оттуда выключил); `launch_child` — отказ `_launch_observation`
    (`SystemExit`) завершает надзор. Возвращает `Popen` дочернего либо
    `None` — надзор завершён."""
    store.add_observation_tasks(conn, observation_id, [task_id])
    step_id, _ = store.journal_maxima(conn)
    try:
        proc = launch_child(conn, task_id, observation_id)
    except SystemExit as exc:
        _end_supervision(conn, epic, f"наблюдение {observation_id} отказало "
                                     f"запуску {task_id}: {exc}")
        return None
    store.insert_epic_child(conn, epic["id"], task_id, proc.pid,
                            socket.gethostname(), store.now(), step_id)
    store.journal(conn, task_id, store.EPIC_SUPERVISOR_ACTOR,
                  EPIC_CHILD_LAUNCH_ACTION, f"эпик {epic['id']}: pid {proc.pid}")
    _epic_journal(conn, epic, EPIC_CHILD_LAUNCH_ACTION,
                  f"{task_id}: pid {proc.pid}")
    return proc


def _supervise(conn, epic_id: str, observation_id: str, launch_child) -> None:
    """Опросы надзора. Открытый эпик без неокончательных задач надзор не
    завершает — ждёт новых задач с периодом `EPIC_IDLE_POLL_SEC` (SPEC
    01M6HVPMYY2Q56JZ64KD28FTWK, требование 9); закрытый эпик и задачи,
    заблокированные без решения Оператора вне гейта, завершают надзор, как
    раньше."""
    procs: list = []
    memory = _SupervisorMemory()
    while True:
        memory.poll += 1
        merge_ci.settle(conn)
        epic = store.get_epic(conn, epic_id)
        if _epic_stop_requested:
            _epic_journal(conn, epic, EPIC_SUPERVISOR_STOP_ACTION,
                          "SIGTERM (epic stop) — новых дочерних запусков нет")
            print(f"[{epic_id}] надзор эпика остановлен: SIGTERM")
            return
        # Вышедшие дочерние пожинаются: зомби отвечал бы на pid «жив».
        procs = [proc for proc in procs if proc.poll() is None]
        view = _epic_view(conn, epic, memory)
        idle = not view.status and epic["state"] == "open"
        if not view.live and not idle:
            _end_supervision(conn, epic, _end_reason(view))
            return
        for task_id in view.ready[:max(view.free, 0)]:
            if _epic_stop_requested:
                break
            proc = _launch_epic_child(conn, epic, task_id, observation_id,
                                      launch_child)
            if proc is None:
                return
            procs.append(proc)
            print(f"[{epic_id}] запущен дочерний auto {task_id}: pid {proc.pid}")
        _poll_mr_sync(conn, view)
        _epic_sleep(EPIC_IDLE_POLL_SEC if idle else EPIC_POLL_SEC)


def _poll_mr_sync(conn, view: _EpicView) -> None:
    """Опрос `mr-sync` задач эпика, ждущих людей проекта (SPEC
    01M6AB4VE2R0Q2V5D4MMJGNGH7, требование 6; ANSWER-1 п. 5): только
    сверка без `--confirm` и не чаще `policy.mr_sync_interval_min` минут —
    закрытие остаётся командой Оператора (требование 8 надзора). Отложенный
    импорт: `mr_sync` тянет гейт мержа."""
    awaiting = [task_id for task_id, status in view.status.items()
                if status == _AWAITING]
    if not awaiting:
        return
    from . import mr_sync
    mr_sync.supervised(conn, awaiting)


def drop_dead_supervisor_lock(conn, epic, row, by: str) -> bool:
    """Снимает мёртвую блокировку надзора эпика с записью журнала
    (требования 2, 11); `False` — строку уже сменил другой процесс."""
    store.begin_immediate(conn)
    try:
        current = store.epic_supervisor_row(conn, epic["id"])
        if current is None or current["pid"] != row["pid"]:
            conn.rollback()
            return False
        store.delete_epic_supervisor(conn, epic["id"], row["pid"])
        store.journal(conn, epic["id"], "operator", EPIC_LOCK_DROPPED_ACTION,
                      f"{by}: pid {row['pid']} ({row['host']}, с "
                      f"{row['started_at']}) не жив", target=epic["project"])
    except BaseException:
        conn.rollback()
        raise
    print(f"[{epic['id']}] {EPIC_LOCK_DROPPED_ACTION}: pid {row['pid']}")
    return True


def live_supervisor_lock(conn, epic_id: str):
    """Строка блокировки надзора эпика, если её процесс жив; иначе `None`."""
    row = store.epic_supervisor_row(conn, epic_id)
    if row is not None and lease.process_alive(row["pid"], row["host"],
                                               row["started_at"]):
        return row
    return None


def live_epic_children(conn, epic_id: str) -> list:
    """Живые дочерние `auto`, запущенные надзором эпика (требование 11)."""
    return [child for child in store.last_epic_children(conn, epic_id).values()
            if lease.process_alive(child["pid"], child["host"],
                                   child["started_at"])]


def _take_supervisor_lock(conn, epic, session_id: str) -> bool:
    """Блокировка надзора берётся самим надзирающим процессом своим pid в
    одной транзакции (требования 1, 2): живая чужая — выход без надзора;
    мёртвая — снимается с записью журнала."""
    epic_id = epic["id"]
    pid, host = os.getpid(), socket.gethostname()
    store.begin_immediate(conn)
    try:
        row = store.epic_supervisor_row(conn, epic_id)
        dropped = None
        if row is not None and (row["pid"], row["host"]) != (pid, host):
            if lease.process_alive(row["pid"], row["host"], row["started_at"]):
                conn.rollback()
                _epic_journal(conn, epic, EPIC_SUPERVISOR_REFUSED_ACTION,
                              f"надзор эпика ведёт pid {row['pid']}")
                print(f"[{epic_id}] надзор эпика уже ведёт pid {row['pid']} "
                      f"— второй не запускается")
                return False
            dropped = row
        store.delete_epic_supervisor(conn, epic_id)
        store.insert_epic_supervisor(conn, epic_id, pid, host, store.now(),
                                     session_id)
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    if dropped is not None:
        _epic_journal(conn, epic, EPIC_LOCK_DROPPED_ACTION,
                      f"auto --epic: pid {dropped['pid']} ({dropped['host']}, "
                      f"с {dropped['started_at']}) не жив")
    return True


def cmd_auto_epic(epic_id: str, observation_id: str, launch_child) -> None:
    """Надзирающий процесс эпика (SPEC 01M5TBF7JRZ6FGRR4K53KPAJDS) —
    исполняется отвязанным процессом `auto --epic <id> --observation <ID>
    --attach`. `launch_child(conn, task_id, observation_id)` — отвязанный
    запуск `auto <id>` с проверкой наблюдения (`artel._launch_epic_child`),
    возвращает `Popen`. Гейтов надзор не проходит (требование 8): задача на
    гейте просто не готова, `approve`/`reject` остаются Оператору.

    SIGTERM (`epic stop`) прерывает сон опроса; надзор пишет запись
    остановки и снимает свою блокировку. Блокировку снимает и любой иной
    выход процесса, кроме убийства без исполнения кода."""
    global _epic_stop_requested
    _epic_stop_requested = False
    conn = store.db()
    epic = store.get_epic(conn, epic_id)
    if epic is None:
        print(f"эпик {epic_id} не найден — надзор не запущен")
        return
    observer = store.observation(conn, observation_id)
    session_id = (observer["session_id"] if observer is not None
                  else session.resolve_session_id(None))
    signal.signal(signal.SIGTERM, _on_epic_sigterm)
    if not _take_supervisor_lock(conn, epic, session_id):
        return
    pid = os.getpid()
    _epic_journal(conn, epic, EPIC_SUPERVISOR_START_ACTION,
                  f"pid {pid}, наблюдение {observation_id}, лимит "
                  f"{epic['parallel'] or EPIC_DEFAULT_PARALLEL}")
    print(f"[{epic_id}] надзор эпика: pid {pid}, наблюдение {observation_id}")
    try:
        _supervise(conn, epic_id, observation_id, launch_child)
    except BaseException as exc:
        _epic_journal(store.db(), epic, EPIC_SUPERVISOR_ABORT_ACTION,
                      f"{type(exc).__name__}: {exc}")
        raise
    finally:
        closing = store.db()
        with closing:
            store.delete_epic_supervisor(closing, epic_id, pid)
