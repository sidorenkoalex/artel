"""Метрика «круги до кода»: аудиты SPEC, возвраты и эскалации задачи по
журналу `steps` (SPEC 01M59DP2GV3SAN54M562CQY42R, требование 1).

Один подсчёт на двух читателей: блок «Круги до кода» команды `report` и
однократное оповещение `rounds` цикла `auto`. Подсчёт — чистая функция над
уже прочитанными строками журнала задачи: `report` отдаёт ей свою единую
выборку журнала (ни одного нового запроса к `steps`), `auto` — журнал
задачи через `store.task_steps`. Стоимость шага читает существующий разбор
`spend.known_cost_breakdown` — своего разбора здесь нет.
"""
from dataclasses import dataclass
from decimal import Decimal

from . import alerts, brief, config, spend, store
from .advance_gates import spec_audit

AUDIT_ACTION = "state -> spec_audit"
ESCALATED_ACTION = "state -> escalated"
SPEC_WRITING_ACTION = "state -> spec_writing"
KNOWN_COST_ACTION = "agent cost KNOWN"
# Шаги до планки — роли, пишущие и проверяющие SPEC (требование 1).
BEFORE_PLANK_ACTORS = ("analyst", "spec_auditor")

ALERT_KIND = "warning"
ALERT_SOURCE = "rounds"
# Признак однократности оповещения (требование 7): запись журнала задачи,
# а не открытое оповещение — `ack` и закрытие оповещений внимания переходом
# её не снимают.
ALERT_MARK_ACTION = "круги до кода: оповещение"

_EXPLANATION_LIMIT = 4000
_TRUNCATED = "Перечень усечён и неполон."
_ADVICE = ("Сверить с Оператором требование, способ подтверждения и маршрут. "
           "Это предложение; автоматического решения нет, ответ до следующего "
           "шага не гарантирован.")
_UNAVAILABLE = "Разбор недоступен; история неполна, стоимость неполна.\n" + _ADVICE


@dataclass(frozen=True)
class Rounds:
    audits: int
    audit_returns: int
    gate_returns: int
    escalations: int
    review_iters: int
    cost_before_plank: float
    cost_total: float


def count(steps, review_iters: int | None) -> Rounds:
    """Подсчёт по строкам журнала ОДНОЙ задачи (`action`, `actor`,
    `detail`). Возврат с гейта SPEC — только `state -> spec_writing` с
    detail «возврат из spec_gate:»: снятие эскалации и возврат по вердикту
    аудита тем же действием возвратом с гейта не считаются."""
    audits = audit_returns = gate_returns = escalations = 0
    before = total = 0.0
    for row in steps:
        action = row["action"]
        detail = row["detail"] or ""
        if action == AUDIT_ACTION:
            audits += 1
        elif action == spec_audit.RETURN_ACTION:
            audit_returns += 1
        elif (action == SPEC_WRITING_ACTION
              and detail.startswith(brief.SPEC_GATE_RETURN_PREFIX)):
            gate_returns += 1
        elif action == ESCALATED_ACTION:
            escalations += 1
        elif action == KNOWN_COST_ACTION:
            usd = spend.known_cost_breakdown(detail)[0]
            if usd is None:
                continue
            total += usd
            if row["actor"] in BEFORE_PLANK_ACTORS:
                before += usd
    return Rounds(audits, audit_returns, gate_returns, escalations,
                  review_iters or 0, before, total)


@dataclass(frozen=True)
class CostCoverage:
    tariff_usd: Decimal | None
    cli_measurements: int
    issues: tuple[str, ...]


def _cost_coverage(steps) -> CostCoverage:
    tariff = None
    cli_measurements = 0
    issues = set()
    unknown_actions = {
        "agent cost UNKNOWN": "UNKNOWN: стоимость неизвестна",
        "agent cost UNCHARGED": "UNCHARGED: стоимость не учтена",
        "agent cost LOST": "LOST: стоимость неизвестна",
        "agent cost ESTIMATED": "ESTIMATED: только оценка",
    }
    for row in steps:
        action, detail = row["action"], row["detail"] or ""
        if action in unknown_actions:
            issues.add(unknown_actions[action])
            continue
        if action not in (KNOWN_COST_ACTION, "agent cost PARTIAL"):
            continue
        cli = (spend.known_cost_breakdown(detail)[0]
               if action == KNOWN_COST_ACTION else None)
        cli_measurements += cli is not None
        if action == "agent cost PARTIAL":
            issues.add("PARTIAL: частичная стоимость")
        source = spend.recorded_cost_source(detail)
        if source == spend.SOURCE_TARIFF:
            amount = spend.recorded_tariff_cost(action, detail)
            if amount is None:
                issues.add(f"{action.removeprefix('agent cost ')}: нечитаемая цена")
            else:
                tariff = (tariff if tariff is not None else Decimal(0)) + amount
        elif source == spend.SOURCE_CLI_FACT:
            if cli is None:
                issues.add("нечитаемая цена CLI")
        elif cli is None:
            # Старый KNOWN с одним actual_usd остаётся измерением CLI.
            issues.add("источник не установлен")
    return CostCoverage(tariff, cli_measurements, tuple(sorted(issues)))


def cost_coverage(steps) -> tuple[CostCoverage, CostCoverage]:
    """Известные части и пробелы каждой половины по всей истории задачи."""
    return (_cost_coverage([row for row in steps
                            if row["actor"] in BEFORE_PLANK_ACTORS]),
            _cost_coverage(steps))


def over_threshold(rounds: Rounds) -> bool:
    return (rounds.audits >= config.ROUNDS_ALERT_SPEC_AUDITS
            or rounds.escalations >= config.ROUNDS_ALERT_ESCALATIONS)


def alert_text(task_id: str, rounds: Rounds) -> str:
    return (f"задача {task_id}: {rounds.audits} аудитов SPEC, "
            f"{rounds.escalations} эскалаций до кода — ТЗ недоопределено?")


def explanation_limit() -> int:
    """Постоянный предел всего пояснения в символах, включая рекомендации."""
    return _EXPLANATION_LIMIT


def _snapshot(task_id: str, steps: list[dict], cutoff_id: int) -> list[dict]:
    from . import idgen

    if (not isinstance(task_id, str) or not idgen.is_task_id_form(task_id)
            or type(cutoff_id) is not int or cutoff_id < 0):
        raise ValueError("invalid snapshot identity")
    selected = []
    seen = set()
    for row in steps:
        if row["task_id"] != task_id:
            continue
        number = row["id"]
        if type(number) is not int or number <= 0:
            raise ValueError("invalid event identity")
        if number > cutoff_id:
            continue
        if number in seen:
            raise ValueError("ambiguous event identity")
        seen.add(number)
        selected.append(row)
    return sorted(selected, key=lambda row: row["id"])


def _completion_cost(rows: list[dict]) -> str:
    import re

    from . import retro

    total = Decimal(0)
    known = finished = 0
    for row in rows:
        if row["action"] != retro.FINISHED_JOURNAL_ACTION:
            continue
        finished += 1
        detail = row["detail"] or ""
        # runner пишет сумму сразу после rc и номера попытки. Дальше
        # идёт окружение: его произвольные значения не являются ценой.
        prefix = re.match(r"rc=-?[0-9]+, попытка [0-9]+/[0-9]+, ", detail)
        if prefix is None:
            continue
        cost_field = detail[prefix.end():].partition(", ")[0]
        match = retro.COST_RE.fullmatch(cost_field)
        if match is None:
            continue
        total += Decimal(match[1])
        known += 1
    # KNOWN — второй носитель той же цены; PARTIAL ещё не завершение.
    # Единица вклада — событие finished, а не уникальное значение цены.
    text = (f"Сумма завершений: ${total:f};" if known
            else "Сумма завершений: неизвестно.")
    if not known or known < finished:
        text += " Стоимость неполна."
    return text + " Это суммы учтённых завершений интервала, не цена возвратов."


def _event_explanations(rows: list[dict]):
    # report сам импортирует rounds: D4 нужен только при вызове разбора.
    from . import report

    returns_by_label = {}
    for row in rows:
        action, detail = row["action"], row["detail"] or ""
        event = f"Событие {row['id']}: "
        if (action == SPEC_WRITING_ACTION
                and row["actor"] == "operator"
                and detail.startswith(brief.SPEC_GATE_RETURN_PREFIX)):
            parsed = report.spec_decision_labels(
                detail.removeprefix(brief.SPEC_GATE_RETURN_PREFIX))
            yield event + "возврат с гейта."
            event_labels = set()
            decisions = parsed["decisions"]
            for decision in decisions:
                labels = set(decision["labels"])
                for family, code in sorted(labels):
                    yield f"решение {decision['number']} — {family}/{code}."
                if not labels:
                    yield f"решение {decision['number']} — причина неизвестна."
                event_labels.update(labels)
            if not parsed["known"] or not decisions:
                yield "Причина неизвестна."
            if not decisions or not all(d["complete"] for d in decisions):
                yield "Разметка неполна."
            for label in event_labels:
                returns_by_label.setdefault(label, set()).add(row["id"])
        elif action == spec_audit.RETURN_ACTION:
            yield event + "возврат аудита. Причина неизвестна."
        elif action == ESCALATED_ACTION:
            yield event + "эскалация. Причина неизвестна."
        elif action == AUDIT_ACTION:
            yield event + "вход в аудит; это не завершённый аудит и не вердикт."
        else:
            early = report._spec_early_event(row)
            if early is not None:
                revision = ("версия SPEC неизвестна" if early[3] is None
                            else "версия SPEC подтверждена")
                yield event + f"ранний отказ маршрута; {revision}."
    for (family, code), events in sorted(returns_by_label.items()):
        if len(events) > 1:
            yield f"Повтор: {family}/{code}."


def _bounded_explanation(header: str, events) -> str:
    # Резерв под отметку и совет оставляется до добавления каждой привязки:
    # даже единственная длинная метка не вытеснит их и не обрежется молча.
    available = explanation_limit() - len(_TRUNCATED) - len(_ADVICE) - 2
    if len(header) > available:
        return _TRUNCATED + "\n" + _ADVICE
    parts = [header]
    used = len(header)
    for part in events:
        if used + 1 + len(part) > available:
            parts.append(_TRUNCATED)
            break
        parts.append(part)
        used += 1 + len(part)
    parts.append(_ADVICE)
    return "\n".join(parts)


def explain(task_id: str, steps: list[dict], cutoff_id: int) -> str:
    """Безопасный разбор доступного префикса журнала одной задачи.

    Произвольная проза и поля событий не выводятся. Отсутствие начала
    истории или связи с требованием нельзя восполнить текстом решения.
    """
    try:
        rows = _snapshot(task_id, steps, cutoff_id)
        interval = (f"интервал {rows[0]['id']}–{cutoff_id}" if rows
                    else "интервал неизвестен: доступных записей нет")
        header = (f"Задача {task_id}; {interval}, до сигнала.\n"
                  "История неполна: нижняя граница полной истории неизвестна.\n"
                  "Требование: неизвестно; исполнитель: неизвестно; "
                  "полномочия: неизвестно. Для неподтверждённых записей "
                  "атрибуция неизвестна. Совпадение меток не доказывает "
                  "тождество требований.\n" + _completion_cost(rows))
        return _bounded_explanation(header, _event_explanations(rows))
    except Exception:
        # Наблюдение не должно срывать оповещение или выдавать текст ошибки.
        return _UNAVAILABLE


def raise_once(conn, task_id: str) -> bool:
    """Сверка задачи с порогом (требования 6-7): при достижении порога и
    без прежней записи «круги до кода: оповещение» поднимает оповещение
    `rounds` на проект задачи и пишет эту запись. True — поднято сейчас."""
    steps = store.task_steps(conn, task_id)
    if any(row["action"] == ALERT_MARK_ACTION for row in steps):
        return False
    rounds = count(steps, store.get_task(conn, task_id)["review_iters"])
    if not over_threshold(rounds):
        return False
    text = alert_text(task_id, rounds)
    try:
        cutoff_id = max(row["id"] for row in steps)
        explanation = explain(task_id, steps, cutoff_id)
    except Exception:
        explanation = _UNAVAILABLE
    alerts.raise_alert(conn, store.task_target(conn, task_id), ALERT_KIND,
                       ALERT_SOURCE, text)
    store.journal(conn, task_id, "fsm", ALERT_MARK_ACTION, text + "\n" + explanation)
    print(explanation)
    return True
