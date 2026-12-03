"""Потолок задачи: значение из SPEC, блокировка `run`, реакция после шага."""
import sqlite3
import sys

from scripts import guard

from . import (alerts, config, cycle_hint, gitcmd, lease, retro, spend, store,
              workspace)

# Действие журнала, которым `enforce_budget` фиксирует sha головы кодовой
# ветки в момент эскалации ПО БЮДЖЕТУ из состояния `review` (SPEC
# 01M1VBEDGMEXHVGWAH42FTDZ4X, требование 3): `fsm_advance.py::review()`
# читает эту запись, чтобы решить, нужен ли новый прогон reviewer при
# возврате (см. её докстринг про отсечку «новее последнего прогона
# reviewer»).
REVIEW_ESCALATION_CODE_SHA_ACTION = "эскалация review: sha кода зафиксирован"

# Префикс действия, которым `store.set_state` отмечает вход в состояние
# (`f"state -> {state}"`) — граница текущего пребывания задачи в состоянии
# для `journal_warning_once` ниже.
STATE_ENTRY_ACTION_PREFIX = "state -> "

# Действия журнала двух подавляемых бюджетных предупреждений — литералы
# СЕГОДНЯШНЕГО журнала (тексты эта задача не меняет, требование 7): имя
# нужно, потому что с дедупликацией действие записи стало ещё и ключом
# сверки — расхождение литералов между записью и сверкой было бы молчаливой
# потерей подавления.
SPEC_NOT_APPLIED_ACTION = "бюджет из SPEC не применён"
BUDGET_WARNING_ACTION = "бюджет: предупреждение"


def journal_warning_once(conn, task_id: str, actor: str, action: str,
                         detail: str, *, key: str | None) -> bool:
    """Пишет предупреждение в журнал, если такого же в ТЕКУЩЕМ пребывании
    задачи в состоянии ещё не было; `True` — запись добавлена, `False` —
    повтор подавлен (SPEC 01M3HP7WAXKFK3GYZ3T6HX08M0, требования 1-4).

    Живёт здесь, а не в `store.py`: журнал остаётся только дописываемым, и
    подавление — правило ТРЁХ вызывающих мест, не свойство носителя
    (ANSWER-1 п. 1-2). Из четырёх файлов зоны задачи `budget.py` —
    единственный, который уже импортирует на уровне модуля второй
    потребитель узла (`runner.py`), поэтому общий узел не требует ни
    нового модуля, ни отложенных импортов ради цикла.

    Печать в stdout остаётся за вызывающим и подавлению НЕ подлежит
    (требование 6): Оператор у терминала видит каждое срабатывание.
    Счётчика повторов нет — ни в записи, ни сводной строкой на выходе из
    состояния (ANSWER-1 п. 1).

    Граница пребывания — последняя запись входа в состояние
    (`STATE_ENTRY_ACTION_PREFIX`) журнала этой задачи: тот же приём скоупа
    без новой колонки, которым уже пользуется `store.refusal_history`.
    Сверяется ЛЮБОЙ вход в состояние, а не вход в названное состояние:
    последний переход и есть начало текущего пребывания, а повторный вход
    в то же состояние сдвигает границу вперёд и открывает предупреждению
    журнал заново (требование 4). Такой записи нет вовсе (задача рождается
    в `spec_writing` напрямую через `insert_task`; лёгкая песочница ставит
    состояние минуя `set_state`) — граница 0, весь журнал считается одним
    пребыванием: тот же вырожденный случай, что и у `refusal_history`.

    `key` — что считается «тем же предупреждением» (требование 3), и
    допустимых значений ровно два:
    * `key=detail` — ключ есть текст записи: для предупреждений, чей текст
      и есть смысл (`pre-flight WARNING`, «бюджет из SPEC не применён»);
      другая версия CLI, другая причина «не применён» дают новую запись;
    * `None` — ключ есть само действие: у «бюджет: предупреждение» ключ по
      SPEC — пересечённый порог `config.BUDGET_ALERT_RATIO`, а он у этой
      записи один, тогда как текст несёт текущие суммы и меняется на каждом
      шаге.

    Третьего значения нет, и узел отказывает на нём громко (`ValueError`),
    а не подавляет «как получится»: своего носителя у ключа в журнале нет
    (колонку не заводим — `orchestrator/store.py` не в зонах, ANSWER-1
    п. 1), поэтому сверка восстанавливает ключ прошлой записи из её же
    `detail`. Ключ, отличный от текста, не совпал бы с ним НИКОГДА —
    подавление молча выключилось бы, без единого красного теста (REVIEW
    итерации 1, R1-F2; живой сценарий — второй порог бюджета,
    `docs/backlog.md`, с естественным `key=f"{ratio}"`). Понадобится такой
    ключ — он потребует носителя, а не молчаливого расхождения.
    """
    if key is not None and key != detail:
        raise ValueError(
            "journal_warning_once: ключ восстанавливается из текста записи, "
            "своего носителя у него нет — допустимо key=None (ключ = само "
            f"действие) либо key=detail, но не {key!r} при detail {detail!r}")
    rows = store.task_steps(conn, task_id)
    since = 0
    for i, row in enumerate(rows):
        if row["action"].startswith(STATE_ENTRY_ACTION_PREFIX):
            since = i + 1
    for row in rows[since:]:
        # Ключ прошлой записи — её же `detail` (контракт выше): колонки под
        # ключ в журнале нет, и сравнивать больше не с чем.
        if row["action"] == action and (key is None or row["detail"] == key):
            return False
    store.journal(conn, task_id, actor, action, detail)
    return True


def spec_budget(meta: dict) -> tuple[float | None, str]:
    """Потолок из frontmatter SPEC: (сумма, причина отказа).

    Исходов три, а не два. Поля нет — (None, ""), и это не событие: задача
    работает по дефолту, как работала (требование 2). Поле есть, но взять
    его нельзя — (None, причина): аналитик что-то имел в виду, и молчать об
    этом нельзя. Иначе (сумма, "").

    Число разбирается тем же `cli_number`, что и аргумент команды `budget`:
    одно правило на оба входа в потолок, включая отсев nan/inf.

    Причин отказа две, и они разные по смыслу: «не сумма» — значение
    непонятно, «выше потолка ролей» — значение понятно, но применить его
    значило бы поднять потолок задачи выше `ROLE_BUDGET_CAP` без Оператора
    (инвариант 10, ADR-0014). В пределах потолка ролей значение
    применяется и выше, и ниже DEFAULT_BUDGET_USD — сравнение с потолком
    задачи здесь ни при чём: у задач из старых БД потолок $5–$10 от
    прежних дефолтов, и сравнение с текущим потолком отвергло бы у них
    разрешённые SPEC суммы.
    """
    if "budget_usd" not in meta:
        return None, ""
    raw = str(meta["budget_usd"]).strip()
    # YAML-кавычки вокруг числа — форма записи, а не отказ: `budget_usd: "25"`
    # аналитик пишет по привычке, и сумма от этого суммой быть не перестаёт.
    if len(raw) >= 2 and raw[0] == raw[-1] and raw[0] in "\"'":
        raw = raw[1:-1].strip()
    value = spend.cli_number(raw)
    if value is None or value <= 0:
        return None, f"'{raw}' — не сумма в долларах"
    if value > config.ROLE_BUDGET_CAP:
        return None, (f"${value:.2f} выше потолка ролей "
                      f"${config.ROLE_BUDGET_CAP:.2f} — "
                      f"поднятие выше только командой budget (Оператором)")
    return value, ""


def apply_spec_budget(conn, t: sqlite3.Row, meta: dict) -> None:
    """Ставит задаче потолок из SPEC — перечитывая изменения, но никогда
    поверх ручного.

    Вызывается на переходе spec_writing -> spec_gate: SPEC к этому моменту
    прочитан и признан готовым, а денег задача ещё не потратила (агент
    запускается только из in_dev и review).

    Кто задал потолок, помнит `budget_source`: значение из SPEC никогда
    не перебивает поднятие Оператора (`budget_source=operator`) — в
    какую бы сторону ни шёл порядок (требование 4). Но источник `spec`
    сам по себе не запрещает повторное применение — запрещает только
    совпадение с уже применённым значением (REVIEW.md
    01M1SHJX22EMEP4AJ9FFJJ09DC итерация 1, R1-F1): approve на spec_gate
    (SPEC 01M1SHJX22EMEP4AJ9FFJJ09DC, требования 4-5) зовёт эту функцию
    ВТОРЫМ разом, уже после того, как `spec_writing -> spec_gate`
    применил исходное значение — если Оператор успел поправить SPEC
    ПРЯМО на гейте, новое значение обязано подхватиться, а не быть
    молча отвергнутым как «уже применён».

    Функция ничего не бросает и состояние не двигает: и непонятное значение,
    и значение выше дефолта — это предупреждение Оператору, а не остановка
    задачи (требование 3). Отказ и «не применён» — разные действия журнала:
    Оператор читает журнал по действию, и обе строки означают, что потолок
    остался прежним.
    """
    task_id = t["id"]
    old = t["budget_usd"] or 0.0
    value, refused = spec_budget(meta)

    if refused:
        detail = f"{refused}, остаётся потолок ${old:.2f}"
        store.journal(conn, task_id, "fsm", "бюджет из SPEC отклонён", detail)
        print(f"[{task_id}] ВНИМАНИЕ: бюджет из SPEC отклонён: {detail}")
        return
    if value is None:
        return

    source = t["budget_source"]
    if source == config.BUDGET_SOURCE_OPERATOR:
        detail = f"${value:.2f} — потолок задан Оператором, остаётся ${old:.2f}"
        journal_warning_once(conn, task_id, "fsm",
                             SPEC_NOT_APPLIED_ACTION, detail, key=detail)
        print(f"[{task_id}] бюджет из SPEC не применён: {detail}")
        return
    if source == config.BUDGET_SOURCE_SPEC and value == old:
        detail = f"${value:.2f} — уже применён, остаётся ${old:.2f}"
        journal_warning_once(conn, task_id, "fsm",
                             SPEC_NOT_APPLIED_ACTION, detail, key=detail)
        print(f"[{task_id}] бюджет из SPEC не применён: {detail}")
        return

    store.update_task(conn, task_id, budget_usd=value,
                      budget_source=config.BUDGET_SOURCE_SPEC,
                      updated_at=store.now())
    detail = (f"${value:.2f} (прежний потолок ${old:.2f}, "
              f"дефолт ${config.DEFAULT_BUDGET_USD:.2f})")
    store.journal(conn, task_id, "fsm", "бюджет из SPEC", detail)
    print(f"[{task_id}] бюджет из SPEC: {detail}")


DIVISION_FRAME_ACTION = "потолок из рамки деления"
DRAFT_FRAME_ACTION = "потолок из рамки черновика эпика"


def apply_division_frame(conn, task_id: str, value: float, parent_id: str,
                         number: int) -> None:
    """Рамка части, утверждённая `approve` деления, — потолок заведённой
    части с источником `operator` (SPEC 01M5TB6VDVV6AM8DWPGVQE8CDW,
    требование 10): рамку утвердил Оператор, и `budget_usd` из SPEC части
    её не перебивает (`apply_spec_budget`); поднять её можно командой
    `budget`."""
    apply_operator_frame(conn, task_id, value, DIVISION_FRAME_ACTION,
                         f"рамка части {number} деления {parent_id}")


def apply_operator_frame(conn, task_id: str, value: float, action: str,
                         source: str) -> None:
    """Потолок задачи из рамки, утверждённой Оператором (часть деления,
    черновик эпика — SPEC 01M5TBFCVFNN95BHH0E9C6KBKB, требование 6):
    источник `operator`, запись журнала `action` с происхождением
    `source` и прежним потолком."""
    old = store.get_task(conn, task_id)["budget_usd"] or 0.0
    store.update_task(conn, task_id, budget_usd=value,
                      budget_source=config.BUDGET_SOURCE_OPERATOR,
                      updated_at=store.now())
    detail = f"${value:.2f} — {source} (прежний потолок ${old:.2f})"
    store.journal(conn, task_id, "operator", action, detail)
    print(f"[{task_id}] {action}: {detail}")


def recommended_budget_usd(ac_count: int, zone_files: int) -> float:
    """Ориентир потолка задачи по калибровочной таблице
    (`config.BUDGET_CALIBRATION_TABLE`, ADR-0014 п.7) — по числу
    критериев приёмки SPEC и числу файлов зоны (SPEC
    01M1TQ11K4WJZD7ZE3MR0J4ZK4, требование 1).

    Таблица проверяется по порядку: первый уровень, чьи оба потолка
    (критериев приёмки, файлов зоны) не превышены, и даёт ответ;
    последний уровень таблицы не ограничен ни тем, ни другим — функция
    всегда возвращает значение.
    """
    for amount, max_ac, max_zone_files in config.BUDGET_CALIBRATION_TABLE:
        if max_ac is not None and ac_count > max_ac:
            continue
        if max_zone_files is not None and zone_files > max_zone_files:
            continue
        return max(amount, config.BUDGET_CALIBRATION_FLOOR_USD)
    return config.BUDGET_CALIBRATION_FLOOR_USD


def calibration_warning(actual_usd: float, orientir_usd: float) -> str | None:
    """«рамка ниже калибровки: $N против ~$M» (SPEC
    01M1TQ11K4WJZD7ZE3MR0J4ZK4, AC-6/AC-10) — `actual_usd` ниже
    `orientir_usd` больше чем на треть; иначе `None`.

    Общий узел для `catalog.cmd_new` (требование 2) и гейта SPEC
    (требование 3, `fsm._cmd_approve`) — SPEC требует буквально одну и
    ту же строку в обеих точках.
    """
    if actual_usd < orientir_usd * 2 / 3:
        return (f"рамка ниже калибровки: ${actual_usd:.2f} против "
                f"~${orientir_usd:.2f}")
    return None


def count_zone_paths(text: str | None) -> int:
    """Число непустых путей в строке зон через запятую (SPEC
    01M1TQ11K4WJZD7ZE3MR0J4ZK4, требования 2-3) — общий разбор и для
    frontmatter `zones:` SPEC (гейт SPEC), и для строки «Зоны: ...» ТЗ
    (`new`, где текст предложения может нести завершающую точку сразу
    за последним путём).

    Разбор — ТОТ ЖЕ, что у остальных потребителей строки зон
    (`guard.zone_line_items`, SPEC 01M3H3JW9XE1THF0HK8RESZ0CV, требование
    2): своего деления по запятым здесь больше нет, и путь, разорванный
    вёрсткой ТЗ, не даёт лишней зоны. Именно `zone_line_items`, а не
    `guard.zone_items`: последний добавляет кандидаты упоминаний путей из
    той же строки, и пояснение в скобках рядом с зоной («scripts/guard.py
    (см. docs/stack.md)») удвоило бы число зон — калибровка бюджета
    считает элементы перечня, а не все упомянутые пути."""
    return len(guard.zone_line_items(text))


def spent_with_estimate(t: sqlite3.Row) -> float:
    """`spent_usd + spent_estimate_usd` задачи (SPEC
    01M1NWCM3TDY0YABEKE8DYQA1C, требование 5): бюджетный гейт сравнивает
    с потолком эту сумму, а не только точный расход — иначе верхняя
    оценка неучтённой стоимости (требование 3) не защищала бы потолок
    ни от чего."""
    return (t["spent_usd"] or 0.0) + (t["spent_estimate_usd"] or 0.0)


# Конверт бюджета эпика (SPEC 01M5TBCY7WTN121S136XP2C6SR, требования 1-5;
# ADR-0028 п. 8). Порог предупреждения и алерта — своя константа, не
# `config.BUDGET_ALERT_RATIO` потолка задачи (требование 2).
EPIC_ALERT_RATIO = 0.8
# Записи журнала ЭПИКА (`task_id` = id эпика, как у команд `epic …`):
# изменение конверта начинает счёт алерта 80 % заново, запись алерта —
# признак «при этом конверте алерт уже был» (требование 5).
EPIC_ENVELOPE_ACTION = "конверт эпика изменён"
EPIC_ALERT_ACTION = "алерт 80 % конверта эпика"
EPIC_ALERT_SOURCE = "budget.epic_envelope"


def epic_spent(conn, epic_id: str) -> float:
    """Потрачено по эпику — сумма `spent_with_estimate` его задач.
    Единственная формула (требование 1): её зовут проверка запуска
    `runner`, алерт 80 %, модель доски и строка `watch`.

    Сумма округляется до центов здесь, в одной точке: ошибка представления
    дробных долларов ($4,10 + $3,53 + $0,37 = 7.999…) иначе прячет ровно
    исчерпанный конверт от проверок исчерпания, сравнивающих с конвертом
    в долларах с центами."""
    return round(sum(spent_with_estimate(t)
                     for t in store.epic_tasks(conn, epic_id)), 2)


def epic_envelope_warning(spent: float, envelope) -> bool:
    """Потрачено по эпику не ниже порога 80 % конверта; эпик без конверта
    порога не имеет (требование 10).

    Сравнение в целых центах с переводом округлением до ближайшего, не
    отбрасыванием: `int(0.29 * 100) == 28`. Порог в процентах берётся из
    `EPIC_ALERT_RATIO` при каждом вызове."""
    if envelope is None:
        return False
    percent = round(EPIC_ALERT_RATIO * 100)
    return round(spent * 100) * 100 >= round(envelope * 100) * percent


def epic_warning_text(epic_id: str, spent: float, envelope: float) -> str:
    return (f"эпик {epic_id}: потрачено ${spent:.2f} из конверта "
            f"${envelope:.2f} — не ниже {int(EPIC_ALERT_RATIO * 100)} % "
            f"конверта")


def check_epic_alert(conn, task_id: str) -> None:
    """Алерт Оператору после начисления стоимости шага задачи эпика
    (требование 5): потрачено по эпику не ниже порога — один алерт на
    значение конверта, в том числе после его `alert-ack`.

    Признак «уже поднят» — журнал эпика: последняя из записей «конверт
    изменён»/«алерт» — алерт. `BEGIN IMMEDIATE` до чтения признака, запись
    журнала алерта закрывает транзакцию: два одновременных начисления
    одного эпика алерт не удвоят."""
    epic_id = store.task_epic_id(conn, task_id)
    if not epic_id:
        return
    epic = store.get_epic(conn, epic_id)
    if epic is None or epic["envelope_usd"] is None:
        return
    spent = epic_spent(conn, epic_id)
    if not epic_envelope_warning(spent, epic["envelope_usd"]):
        return
    text = epic_warning_text(epic_id, spent, epic["envelope_usd"])
    store.begin_immediate(conn)
    try:
        last = store.last_task_step_of(
            conn, epic_id, (EPIC_ENVELOPE_ACTION, EPIC_ALERT_ACTION))
        if last is not None and last["action"] == EPIC_ALERT_ACTION:
            conn.rollback()
            return
        store.journal(conn, epic_id, "orchestrator", EPIC_ALERT_ACTION,
                      f"{text} (задача {task_id})", target=epic["project"])
    except BaseException:
        conn.rollback()
        raise
    alerts.raise_alert(conn, epic_id, "threshold", EPIC_ALERT_SOURCE, text)
    print(f"[{task_id}] ВНИМАНИЕ: {text}")


def task_spent(t: sqlite3.Row) -> float:
    """Траты задачи для потолка — `spent_with_estimate`, округлённая до
    центов в одной точке (тот же приём, что `epic_spent`): ошибка
    представления дробных долларов ($19,99 + $0,15 + $4,86 = 24.999…)
    иначе прячет ровно исчерпанный потолок, а тексты показывают «$25.00».
    Её зовут и `budget_block`, и `enforce_budget`: сравнение и тексты
    берут одно значение."""
    return round(spent_with_estimate(t), 2)


def _cents(usd: float) -> int:
    """Доллары в целые центы округлением до ближайшего, не отбрасыванием:
    `int(2.03 * 100) == 202`."""
    return round(usd * 100)


def budget_exhausted(spent: float, budget: float) -> bool:
    """Траты не меньше потолка — сравнение в целых центах."""
    return _cents(spent) >= _cents(budget)


def budget_warning(spent: float, budget: float) -> bool:
    """Траты не ниже порога `config.BUDGET_ALERT_RATIO` потолка — в целых
    центах, как `epic_envelope_warning`: порог 70 % от $8,30 в дробных
    долларах — 5.8100000000000005, и ровно $5,81 предупреждения не дали
    бы. Процент берётся из константы при каждом вызове."""
    percent = round(config.BUDGET_ALERT_RATIO * 100)
    return _cents(spent) * 100 >= _cents(budget) * percent


def budget_block(t: sqlite3.Row) -> str | None:
    """Сообщение, почему `run` не стартует по бюджету, или None.

    Потолок ≤ 0 (или NULL в БД прошлых версий) — потолка нет: иначе задача
    без бюджета эскалировалась бы на первом же шаге при нулевом расходе.
    """
    budget, spent = t["budget_usd"] or 0.0, task_spent(t)
    if budget <= 0 or not budget_exhausted(spent, budget):
        return None
    return (f"[{t['id']}] бюджет исчерпан: ${spent:.2f} из ${budget:.2f} — "
            f"агент не запускается.\n"
            f"  подними потолок: artel.py budget {t['id']} <usd>\n"
            f"  или закрой задачу: artel.py kill {t['id']}")


def enforce_budget(conn, task_id: str, state: str) -> bool:
    """Реакция на потолок после шага: True — задача ушла в escalated.

    Считает по свежим значениям из БД — стоимость шага туда уже прибавлена.
    """
    t = store.get_task(conn, task_id)
    budget, spent = t["budget_usd"] or 0.0, task_spent(t)
    if budget <= 0:
        return False

    if budget_exhausted(spent, budget):
        # Точка возврата (T006): шаг мог отработать успешно, и возвращать
        # задачу из escalated надо туда, где она стояла, а не в разработку.
        store.update_task(conn, task_id, escalated_from=state)
        if state == "review":
            # Требование 3: sha кода на момент эскалации ИЗ review — до
            # смены состояния, чтобы момент записи однозначно предшествовал
            # самой эскалации. Пусто (git не ответил) — не журналируем
            # вовсе, тот же вырожденный случай, что и у соседних sha-примитивов
            # (`fixation.py`): нечему быть опорой сравнения.
            code_sha = gitcmd.branch_head_sha(
                t["branch"], repo=workspace.task_repo(task_id))
            if code_sha:
                store.journal(conn, task_id, "fsm",
                              REVIEW_ESCALATION_CODE_SHA_ACTION, code_sha)
        store.set_state(conn, task_id, "escalated", "fsm",
                        expected_state=state,
                        detail=f"бюджет исчерпан: ${spent:.2f} из ${budget:.2f}")
        print(f"  дальше: artel.py budget {task_id} <usd>  (или kill)")
        return True

    if budget_warning(spent, budget):
        detail = (f"израсходовано ${spent:.2f} из ${budget:.2f} — "
                  f"больше {int(config.BUDGET_ALERT_RATIO * 100)}% бюджета")
        # Ключ подавления — не текст, а пересечённый порог (SPEC требование
        # 3): суммы в тексте свои на каждом шаге, и ключом по тексту
        # подавление не сработало бы ни разу. Порог у этой записи один
        # (`config.BUDGET_ALERT_RATIO`), поэтому ключом служит само
        # действие — `key=None`. Ветка ИСЧЕРПАНИЯ выше подавления не знает
        # (требование 5, AC-7): она возвращает управление раньше.
        journal_warning_once(conn, task_id, "fsm", BUDGET_WARNING_ACTION,
                             detail, key=None)
        print(f"[{task_id}] ВНИМАНИЕ: {detail}")
    return False


def check_program_spend(conn, task_id: str, cost: dict | None) -> None:
    """Пороги суммарного расхода программы: предупреждение и событие журнала.

    Второй контур учёта поверх потолков задач (roadmap §5, ADR-0003 3ж):
    кошелёк Оператора один на все target'ы, поэтому сумма считается по
    всем задачам всех проектов, а не по текущей. Пороги ничего не
    блокируют — пробой стоп-лосса это повод для внеочередного пересмотра
    программы, а не для остановки шага.

    Событие пишется в момент ПЕРЕСЕЧЕНИЯ порога, а не пока сумма выше
    него: иначе каждый следующий шаг повторял бы ту же строку, и в
    журнале порог перестал бы читаться как событие. Стоимость шага уже
    учтена в `spent_usd` — значение до шага восстанавливается вычитанием.

    Носитель события журнала ЗАДАЧИ остаётся (существующие тесты
    `tests/test_multitarget.py::ProgramSpendTest`,
    `tests/test_multitarget_invariants.py::ProgramSpendAcrossTargetsTest`
    читают его по имени действия и не про алерты — не трогаем по принципу
    целостности); ДОБАВЛЕНА таблица `alerts` (kind=threshold, A3, SPEC T022
    требование 7) как задаче-независимый носитель порога программы: дедуп
    `alerts.raise_alert` закрывает «повторный прогон не дублирует» без
    своей проверки здесь (порог и так пересекается не более одного раза
    на задачу — before<threshold<=after монотонно, — но дедуп защищает от
    случая, когда тот же порог пересекла ДРУГАЯ задача секундой позже
    с тем же текстом сообщения).
    """
    if cost is None or cost["usd"] <= 0:
        return
    after = store.total_spent(conn)
    before = after - cost["usd"]
    for ratio in config.PROGRAM_ALERT_RATIOS:
        threshold = config.PROGRAM_STOP_LOSS_USD * ratio
        if before < threshold <= after:
            detail = (f"суммарно по всем задачам ${after:.2f} из "
                      f"${config.PROGRAM_STOP_LOSS_USD:.2f} — пересечён "
                      f"порог {int(ratio * 100)}% расхода программы")
            store.journal(conn, task_id, "orchestrator",
                          "программа: порог расхода", detail)
            alerts.raise_alert(conn, None, "threshold",
                              "budget.program_spend", detail)
            print(f"[{task_id}] ВНИМАНИЕ: {detail}")


def reseed_program_spend(conn) -> None:
    """Пересевает суммарный программный расход (roadmap §5, `PROGRAM_
    STOP_LOSS_USD`) суммой «Стоимость итого» из всех `docs/retro/T*.md`
    (SPEC T049, требования 4–5, холодный старт — ADR-0005 п.5). Журнал
    шагов, откуда раньше считались события порога, при потере `.artel/`
    теряется вместе с БД — RETRO переживает потерю (в git-истории main,
    ADR-0005 п.1) и остаётся единственным детерминированным источником.

    Сумма кладётся в `spent_usd` синтетической строки `tasks`
    (`config.PROGRAM_SPEND_RESEED_TASK_ID`): `store.total_spent`
    суммирует именно эту колонку по ВСЕМ строкам — тем самым пересев
    учитывается порогами программы (`check_program_spend`) без
    отдельного контура учёта.

    Именно поэтому в сумму идёт RETRO только тех задач, чьей строки
    СЕЙЧАС нет в `tasks` (`store.task_exists`) — только они и есть
    «потерянный вместе с БД» расход, ради которого вообще существует
    этот пересев (SPEC T049, ADR-0005 п.5). RETRO задачи, чья строка
    в БД жива (обычное, не холодное состояние — `.artel` не терялась),
    уже учтена в `total_spent` её собственным `tasks.spent_usd`:
    сложить эту же сумму ещё раз в синтетическую строку — задвоить
    программный расход на «тёплом» пульте (REVIEW T049 итерации 1,
    замечание blocker, воспроизведено на `T001` со своей строкой И
    своим RETRO одновременно).

    Идемпотентно — сумма и число задач каждый раз ПЕРЕСЧИТЫВАЮТСЯ заново
    и ПЕРЕЗАПИСЫВАЮТ прежнее значение строки, не прибавляются к нему:
    повторный `init`/пересев после появления новых RETRO не задваивает
    расход. RETRO ещё нет вовсе (все учтены живыми строками `tasks`, или
    каталог недоступен) — функция не создаёт строку и не журналирует:
    нечего пересевать, а не «пересеяно $0.00 по 0 задачам» в каждом
    прогоне `init` пустого/тёплого проекта.
    """
    retro_dir = config.ROOT / retro.RETRO_DIR_REL
    total = 0.0
    count = 0
    if retro_dir.is_dir():
        for path in sorted(retro_dir.glob("T*.md")):
            if store.task_exists(conn, path.stem):
                continue
            try:
                text = path.read_text(encoding="utf-8")
            except OSError:
                continue
            cost = retro.parse_total_cost(text)
            if cost is None:
                continue
            total += cost
            count += 1
    if count == 0:
        return

    task_id = config.PROGRAM_SPEND_RESEED_TASK_ID
    if not store.task_exists(conn, task_id):
        store.insert_task(conn, task_id,
                          "Пересеянный программный расход (RETRO, "
                          "холодный старт)", "done", "",
                          config.DEFAULT_TARGET, total)
    store.update_task(conn, task_id, spent_usd=total, budget_usd=total,
                      updated_at=store.now())
    store.journal(conn, task_id, "orchestrator", "программа: пересев расхода",
                  f"расход пересеян из RETRO: ${total:.2f} по {count} задачам")


def cmd_budget(task_id: str, raw_usd: str, session_id: str | None = None) -> None:
    """Меняет потолок задачи — единственный способ снять блокировку по бюджету.

    Берёт lease задачи перед работой (SPEC T044, требование 2) — обёртка
    вокруг `_cmd_budget`, см. `orchestrator/lease.py`. `same_host_ok=True`
    (SPEC 01M1VBEDGMEXHVGWAH42FTDZ4X, требование 1): `budget` — ЕДИНСТВЕННАЯ
    команда, которой разрешено менять потолок под живым lease того же
    hostname чужой сессии (другой терминал того же Оператора) — «Не
    входит» SPEC прямо ограничивает исключение этой командой.

    `mid_step` читается ДО `run_locked` — живая (в момент вызова, до
    какой-либо мутации lease самим `acquire`) lease-строка задачи, чья бы
    сессия её ни держала, означает «прямо сейчас идёт шаг роли» (требование
    1, AC-2/AC-10): auto держит lease весь цикл, поэтому и собственная
    сессия внутри `auto`, и чужая сессия того же хоста — оба случая «во
    время шага».

    Префикс -> полный id (SPEC T094, требование 3, AC-3) резолвится ЗДЕСЬ,
    до lease (REVIEW T094 итерация 1, замечание 1).
    """
    conn = store.db()
    task_id = store.resolve_task_id(conn, task_id)
    mid_step = lease.is_live(conn, task_id)
    lease.run_locked(conn, task_id, session_id,
                     lambda sid: _cmd_budget(conn, task_id, raw_usd, mid_step),
                     same_host_ok=True)


def _cmd_budget(conn, task_id: str, raw_usd: str, mid_step: bool = False) -> None:
    t = store.get_task(conn, task_id)
    new_budget = spend.cli_number(raw_usd)
    if new_budget is None or new_budget <= 0:
        sys.exit(f"budget: '{raw_usd}' — не сумма в долларах "
                 f"(пример: artel.py budget {task_id} 10)")

    old, spent = t["budget_usd"] or 0.0, t["spent_usd"] or 0.0
    # Источник «operator» ставится и здесь, и при поднятии уже поднятого:
    # решение Оператора о деньгах не перебивается значением из SPEC ни
    # после него, ни до (apply_spec_budget).
    store.update_task(conn, task_id, budget_usd=new_budget,
                      budget_source=config.BUDGET_SOURCE_OPERATOR,
                      updated_at=store.now())
    detail = f"${old:.2f} -> ${new_budget:.2f}, израсходовано ${spent:.2f}"
    if mid_step:
        # Отложенный импорт (тот же приём, что `lease.warn_foreign_live`
        # уже применяет к `runner`): `runner.py` на уровне модуля
        # импортирует `budget` — обратный импорт на уровне модуля был бы
        # циклом.
        from . import runner
        role = runner.step_role(t)
        if role is not None:
            detail += f", во время шага {role}"
    store.journal(conn, task_id, "operator", "бюджет изменён", detail)
    print(f"[{task_id}] бюджет: ${old:.2f} -> ${new_budget:.2f} "
          f"(израсходовано ${spent:.2f})")

    if new_budget <= spent:
        print(f"  этого мало: израсходовано ${spent:.2f} — run остаётся "
              f"заблокирован")
        return
    # Задача с spent_usd >= прежнего потолка стояла заблокированной по бюджету
    # (после пересечения потолка `run` не стартует, другой эскалации взяться
    # неоткуда), и поднятие потолка эту блокировку снимает целиком: возвращаем
    # задачу в шаг, на котором её застал потолок, как это делает approve.
    if t["state"] == "escalated" and old > 0 and spent >= old:
        back = t["escalated_from"] or "in_dev"
        store.update_task(conn, task_id, escalated_from=None)
        store.set_state(conn, task_id, back, "operator",
                        expected_state=t["state"], detail="бюджет поднят, продолжаем")
        print("  дальше: " + cycle_hint.launch_text(conn, task_id, "run"))
