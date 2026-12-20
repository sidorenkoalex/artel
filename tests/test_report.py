"""Юнит-тесты чистых функций `orchestrator/report.py` (tasks/T092/SPEC.md).

Сквозной путь (запись файла по фиксированному пути, печать пути, read-only
относительно `state.db`) уже покрыт приёмочными тестами
`tasks/T092/acceptance_tests/` — здесь только функции метрик и рендера,
тем же приёмом, что `tests/test_retro.py` держит для `orchestrator/retro.py`.
"""
import json
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from orchestrator import agent_log, config, report, store  # noqa: E402
from tests.sandbox import TmpRootTest  # noqa: E402


# Токены рядом с долларами (SPEC 01M31ZHWJWRSACYMRWTCPBC0DM, требования
# 4-5): панель «Токены и стоимость» показывает разбивку по ЧЕТЫРЁМ общим
# видам цены в разрезе задач и в разрезе ролей, а строка без записей
# токенов — прочерк вместо нуля.
TOKEN_KINDS = ("input", "output", "cache_write", "cache_read")
TOKENS = dict(zip(TOKEN_KINDS, (11, 13, 17, 19)))
TOKENS_TOTAL = sum(TOKENS.values())

#: Прочерк «данных нет» — та же константа, которой отчёт уже показывает
#: пустые колонки закрытой задачи.
DASH = report._DASH


def _known_cost_detail(usd: float, tokens: dict) -> str:
    """Деталь записи «agent cost KNOWN» — тем же форматом, каким её пишет
    `spend.charge_step`: разбивку по видам несут только такие записи."""
    by_kind = ", ".join(f"{kind}={tokens[kind]}" for kind in TOKEN_KINDS)
    return (f"попытка 1/1, model=alfa-model-x, provider=alfa-cli: "
            f"стоимость ${usd:.4f}, токенов {sum(tokens.values())}, "
            f"источник=факт CLI, разбивка по видам: {by_kind} | "
            f"actual_usd={usd!r}")


def _row(**fields):
    """Строка `steps`/`tasks`, доступная по имени колонки — как sqlite3.Row."""
    return fields


def _event(**fields) -> str:
    """Строка потока `--output-format stream-json` (tasks/T095/SPEC.md)."""
    return json.dumps(fields, ensure_ascii=False) + "\n"


def _read_call(call_id: str, file_path: str) -> str:
    return _event(type="assistant", message={"role": "assistant", "content": [
        {"type": "tool_use", "id": call_id, "name": "Read",
         "input": {"file_path": file_path}}]})


class RatioTest(unittest.TestCase):

    def test_empty_entries_return_none(self):
        self.assertIsNone(report._ratio([]))

    def test_counts_and_rounds_percentages(self):
        entries = ([_row(actor="autogate")] * 9
                  + [_row(actor="operator")] * 11)

        result = report._ratio(entries)

        self.assertEqual(result["total"], 20)
        self.assertEqual(result["autogate"], 9)
        self.assertEqual(result["operator"], 11)
        self.assertEqual(result["autogate_pct"], 45)
        self.assertEqual(result["operator_pct"], 55)


class GateRatioTest(unittest.TestCase):

    def test_ignores_other_actions_and_actors(self):
        steps = [
            _row(id=1, action="state -> merge_gate", actor="autogate"),
            _row(id=2, action="state -> in_dev", actor="autogate"),
            _row(id=3, action="state -> merge_gate", actor="fsm"),
        ]

        result = report._gate_ratio(steps)

        self.assertEqual(result["history"]["total"], 1)
        self.assertEqual(result["history"]["autogate"], 1)

    def test_last_window_uses_only_the_tail_of_qualifying_entries(self):
        history = [_row(id=i, action="state -> merge_gate", actor="operator")
                  for i in range(15)]
        history += [_row(id=15 + i, action="state -> merge_gate",
                         actor="autogate") for i in range(10)]

        result = report._gate_ratio(history)

        self.assertEqual(result["history"]["operator"], 15)
        self.assertEqual(result["history"]["autogate"], 10)
        # Последние 10 записей — все autogate: окно не совпадает с историей.
        self.assertEqual(result["last_window"]["autogate"], 10)
        self.assertEqual(result["last_window"]["operator"], 0)

    def test_no_qualifying_entries_gives_none_ratios(self):
        result = report._gate_ratio([_row(id=1, action="state -> in_dev",
                                          actor="operator")])

        self.assertIsNone(result["history"])
        self.assertIsNone(result["last_window"])


class OperatorJournalByDayTest(unittest.TestCase):

    def test_groups_operator_entries_by_day(self):
        steps = [
            _row(actor="operator", ts="2026-08-30 10:00:00Z"),
            _row(actor="operator", ts="2026-08-30 11:00:00Z"),
            _row(actor="operator", ts="2026-08-31 09:00:00Z"),
        ]

        with _frozen_today("2026-09-01"):
            result = report._operator_journal_by_day(steps)

        self.assertEqual(result, [("2026-08-30", 2), ("2026-08-31", 1)])

    def test_excludes_non_operator_actors(self):
        steps = [
            _row(actor="operator", ts="2026-08-31 09:00:00Z"),
            _row(actor="autogate", ts="2026-08-31 09:05:00Z"),
        ]

        with _frozen_today("2026-09-01"):
            result = report._operator_journal_by_day(steps)

        self.assertEqual(result, [("2026-08-31", 1)])

    def test_excludes_entries_older_than_the_window(self):
        steps = [
            _row(actor="operator", ts="2026-01-01 00:00:00Z"),
            _row(actor="operator", ts="2026-08-31 00:00:00Z"),
        ]

        with _frozen_today("2026-09-01"):
            result = report._operator_journal_by_day(steps)

        self.assertEqual(result, [("2026-08-31", 1)])

    def test_malformed_timestamp_is_skipped_not_raised(self):
        steps = [_row(actor="operator", ts="")]

        result = report._operator_journal_by_day(steps)

        self.assertEqual(result, [])


class CostPerDoneTaskTest(unittest.TestCase):

    def test_none_without_done_tasks(self):
        tasks = [_row(state="in_dev", spent_usd=5.0)]

        self.assertIsNone(report._cost_per_done_task(tasks))

    def test_averages_only_done_tasks(self):
        tasks = [
            _row(state="done", spent_usd=50.0),
            _row(state="done", spent_usd=250.0),
            _row(state="done", spent_usd=300.0),
            _row(state="in_dev", spent_usd=999.0),
        ]

        self.assertEqual(report._cost_per_done_task(tasks), 200.0)


class MetricsHtmlTest(unittest.TestCase):
    """`report._metrics_html` — верхняя оценка отдельной строкой от
    точного расхода (SPEC 01M1NWCM3TDY0YABEKE8DYQA1C, требование 6)."""

    def test_estimate_and_exact_spend_are_distinct_figures(self):
        """Ловит мутацию: `_metrics_html` складывает `total_spent` и
        `total_estimate` в одну сумму вместо двух раздельных строк —
        тогда в HTML вместо «$3.00»/«$7.00» появится «$10.00», и
        `assertNotIn` ниже упадёт."""
        html = report._metrics_html([], [], 3.0, 7.0)

        self.assertIn("$3.00", html)
        self.assertIn("$7.00", html)
        self.assertNotIn("$10.00", html, "суммы не должны складываться")

    def test_zero_estimate_still_shows_its_own_zeroed_line(self):
        """В отличие от RETRO (условная строка, требование 7), report —
        всегда видимая метрика: нулевая оценка означает «пока нет
        неучтённых шагов», а не «строка скрыта».

        Ловит мутацию: `_metrics_html` копирует условие RETRO (строка
        печатается только при `total_estimate > 0`) — тогда при
        `total_estimate=0.0` «Суммарная верхняя оценка» пропадёт из
        HTML, и первый `assertIn` ниже упадёт."""
        html = report._metrics_html([], [], 3.0, 0.0)

        self.assertIn("Суммарная верхняя оценка", html)
        self.assertIn("$0.00", html)

    def test_ac2_decision_labels_follow_only_initial_tokens(self):
        """Форма решения сохраняет решения, а метки берёт только из начала текста.

        Группа: долгоживущий
        Красен до реализации: spec_decision_labels отсутствует в report.
        Ловит мутацию: поиск меток во всех полях добавляет постороннюю причину;
        принятие неизвестного класса ошибочно делает разметку полной.
        """
        assert hasattr(report, "spec_decision_labels"), "нет spec_decision_labels"
        from orchestrator import spec_gate_decision

        def document(texts):
            return "# Решение Оператора на гейте SPEC\n\n## Решения\n" + "".join(
                f"### Решение {number}\nТекст: {text}\n"
                "Утверждения о коде и поведении: нет\n"
                "Чем проверяется: AC-2; не меняет файлов; [rules:outside]\n"
                "Существующие тесты: нет\nПрежние решения: первое решение\n"
                "Зоны: выполнимо в зонах SPEC\n"
                for number, text in enumerate(texts, 1))

        cases = [
            ("  [spec:counterexample] \t[spec:green-list] уточнить", [("spec", "counterexample"), ("spec", "green-list")], True),
            ("[spec:counterexample] [spec:counterexample] повтор", [("spec", "counterexample")], True),
            ("[operator:x] [rules:a_2] [evidence:b-3] [other:z9] текст", [("operator", "x"), ("rules", "a_2"), ("evidence", "b-3"), ("other", "z9")], True),
            ("[unknown:x] [spec:counterexample] текст", [("spec", "counterexample")], False),
            ("[spec:] [spec:ok] текст", [("spec", "ok")], False),
            ("[spec:<script>] [spec:ok] текст", [("spec", "ok")], False),
            ("[spec:Я] [spec:ok] текст", [("spec", "ok")], False),
            ("[spec:Upper] [spec:ok] текст", [("spec", "ok")], False),
            ("[spec:9x] [spec:ok] текст", [("spec", "ok")], False),
            ("[spec:a.b] [spec:ok] текст", [("spec", "ok")], False),
            ("[spec:x][rules:y] текст", [], False),
            ("[spec:x]suffix текст", [], False),
            ("обычный текст [spec:counterexample]", [], False),
            ("<!-- [spec:comment] --> обычный текст", [], False),
            ("без разметки", [], False),
            ("[spec:first] обычный текст [spec:late]", [("spec", "first")], True),
        ]
        for text, labels, complete in cases:
            with self.subTest(text=text):
                source = document([text, "[spec:counterexample] второе решение"])
                self.assertEqual(len(spec_gate_decision.parse(source)), 2)
                result = report.spec_decision_labels(source)
                self.assertTrue(result["known"])
                self.assertEqual(len(result["decisions"]), 2)
                first, second = result["decisions"]
                self.assertEqual(first["number"], 1)
                self.assertEqual(set(map(tuple, first["labels"])), set(labels))
                self.assertEqual(first["complete"], complete)
                self.assertEqual(second["number"], 2)
                self.assertEqual(set(map(tuple, second["labels"])), {("spec", "counterexample")})
                self.assertTrue(second["complete"])
                for decision in result["decisions"]:
                    self.assertNotIn("outside", str(decision))
                    self.assertNotIn("обычный текст", str(decision))
        for source in ["[spec:counterexample] старый текст", "", document(["[spec:x] x"]).replace("Зоны:", "Неправильное поле:")]:
            with self.subTest(source=source):
                result = report.spec_decision_labels(source)
                self.assertFalse(result["known"])
                self.assertEqual(result["decisions"], [])

    def test_ac3_audit_and_returns_use_each_tasks_previous_state(self):
        """Парные записи не удваивают аудит; прошлый pass не переживает новый аудит.

        Группа: долгоживущий
        Красен до реализации: spec_feedback отсутствует в report.
        Ловит мутацию: общий previous_state смешивает задачи; счёт парных строк
        удваивает вердикт, а сохранённый старый pass добавляет after_pass.
        """
        assert hasattr(report, "spec_feedback"), "нет spec_feedback"
        tasks = [{"id": "T901", "target": "alpha"}, {"id": "T902", "target": "beta"}]
        # Каждый вариант — законченный визит; количество возвратов не зависит от текста.
        for verdict, destination, operator_return, expected in [
            ("pass", "spec_gate", True, (1, 1, 0)),
            ("concerns", "spec_gate", False, (0, 0, 0)),
            ("fail", "spec_gate", False, (0, 0, 0)),
            ("fail", "spec_writing", False, (0, 0, 1)),
        ]:
            with self.subTest(verdict=verdict, destination=destination):
                paired = "аудит SPEC: возврат аналитику по fail" if destination == "spec_writing" else "аудит SPEC: вердикт"
                entries = [
                    ("T901", "fsm", "state -> spec_audit", ""),
                    ("T901", "fsm", f"state -> {destination}", (f"аудит SPEC: вердикт {verdict} — SPEC ждёт approve" if destination == "spec_gate" else "аудит SPEC: вердикт fail, возврат 1 из 2 — отклонения SPEC-AUDIT.md:")),
                    ("T901", "fsm", paired, f"вердикт {verdict}; сигналы: нет"),
                    ("T902", "fsm", "state -> escalated", ""),
                    ("T902", "operator", "state -> spec_writing", "возврат из spec_gate: pass"),
                ]
                if operator_return:
                    entries.append(("T901", "operator", "state -> spec_writing", "свободная причина без служебных слов"))
                steps = [dict(id=i, task_id=t, actor=a, action=b, detail=d) for i, (t, a, b, d) in enumerate(entries, 1)]
                result = report.spec_feedback(tasks, steps)["projects"]
                summary = result["alpha"]
                self.assertEqual(summary["audit_first"], {key: int(key == verdict) for key in ("pass", "concerns", "fail")})
                self.assertEqual(summary["audit_repeat"], {"pass": 0, "concerns": 0, "fail": 0})
                op, after, auto = expected
                self.assertEqual(summary["returns"], dict(operator=op, after_pass=after, automatic_fail=auto, total=op + auto))
                self.assertEqual(result["beta"]["returns"]["total"], 0)
        for second in ["pass", "concerns", "fail", None]:
            with self.subTest(second=second):
                # Сначала fail с автоматическим возвратом, затем два аудита.
                entries = [
                    ("fsm", "state -> spec_audit", ""),
                    ("fsm", "state -> spec_writing", "аудит SPEC: вердикт fail, возврат 1 из 2 — отклонения"),
                    ("fsm", "аудит SPEC: возврат аналитику по fail", "вердикт fail; возврат по fail"),
                    ("fsm", "state -> spec_audit", ""),
                    ("fsm", "state -> spec_gate", "аудит SPEC: вердикт pass — SPEC ждёт approve"),
                    ("fsm", "аудит SPEC: вердикт", "вердикт pass; сигналы: нет"),
                    ("operator", "state -> spec_audit", "новая проверка"),
                    ("fsm", "state -> spec_gate", f"аудит SPEC: вердикт {second} — SPEC ждёт approve" if second else "неизвестный исход"),
                    ("operator", "state -> spec_writing", "pass в произвольной причине"),
                ]
                steps = [dict(id=i, task_id="T901", actor=a, action=b, detail=d) for i, (a, b, d) in enumerate(entries, 1)]
                summary = report.spec_feedback(tasks, steps)["projects"]["alpha"]
                self.assertEqual(summary["audit_first"], {"pass": 0, "concerns": 0, "fail": 1})
                self.assertEqual(summary["audit_repeat"], {"pass": 1 + int(second == "pass"), "concerns": int(second == "concerns"), "fail": int(second == "fail")})
                self.assertEqual(summary["returns"], dict(operator=1, after_pass=int(second == "pass"), automatic_fail=1, total=2))
        # Одинаковые события разных проектов в двух порядках выявляют общий previous_state.
        for order in [("T901", "T902"), ("T902", "T901")]:
            entries = [("T901", "fsm", "state -> spec_gate", ""), ("T902", "fsm", "state -> escalated", "")]
            entries += [(task, "operator", "state -> spec_writing", "возврат из spec_gate: pass") for task in order]
            steps = [dict(id=i, task_id=t, actor=a, action=b, detail=d) for i, (t, a, b, d) in enumerate(entries, 1)]
            result = report.spec_feedback(tasks, steps)["projects"]
            self.assertEqual(result["alpha"]["returns"]["operator"], 1)
            self.assertEqual(result["alpha"]["returns"]["after_pass"], 0)
            self.assertEqual(result["beta"]["returns"]["operator"], 0)

    def test_ac4_early_compatibility_and_revision_identity(self):
        """Таблица A2/D2 фильтрует события до счёта SHA-редакций.

        Группа: долгоживущий
        Красен до реализации: spec_feedback отсутствует в report.
        Ловит мутацию: profile_unavailable принимается с оформлением;
        дедупликация по коду или null теряет задачи и неизвестные редакции.
        """
        assert hasattr(report, "spec_feedback"), "нет spec_feedback"
        import hashlib

        sha = "2d711642b726b04401627ca9fbac32f5c8530fb1903cc4db02258717921a4881"
        other_sha = hashlib.sha256(b"x\n").hexdigest()
        tasks = [{"id": "T901", "target": "alpha"}, {"id": "T902", "target": "alpha"}]
        a2 = ["spec_unavailable", "profile_unavailable", "route_unavailable", "empty_zones", "protected_direct"]
        d2 = ["green_range", "green_syntax", "green_mismatch"]
        actions = [
            "переход отклонён: зоны SPEC — оформление",
            "переход отклонён: зоны SPEC — решение Оператора",
            "переход отклонён: зелёные AC SPEC — оформление",
            "переход отклонён: зелёные AC SPEC — решение Оператора",
            "spec-audit отклонён", "approve возврата в аудит отклонён", "approve отклонён",
        ]
        stages = ["analyst_submit", "operator_submit", "manual_audit", "audit_return", "spec_approve"]
        for stage in stages:
            for code in a2 + d2:
                if stage == "analyst_submit":
                    allowed = actions[:2] if code in ["empty_zones", "protected_direct"] else [actions[1] if code in a2 else actions[2]]
                elif stage == "operator_submit":
                    allowed = [actions[1] if code in a2 else actions[3]]
                else:
                    allowed = [{"manual_audit": actions[4], "audit_return": actions[5], "spec_approve": actions[6]}[stage]]
                actor = "fsm" if stage in stages[:2] else "operator"
                for action in actions:
                    with self.subTest(stage=stage, code=code, action=action):
                        event = dict(id=1, task_id="T901", actor=actor, action=action, detail=json.dumps(dict(version=1, stage=stage, reason_code=code, spec_sha=sha, explanation="профиль проекта недоступен — зоны SPEC не проверены")))
                        early = report.spec_feedback(tasks, [event])["projects"]["alpha"]["early"]
                        count = int(action in allowed)
                        self.assertEqual((early["raw"], early["unique"], early["unknown_revision"]), (count, count, 0))
                        if count:
                            self.assertEqual(len(early["reasons"]), 1)
                            row = early["reasons"][0]
                            for key, value in dict(family="A2" if code in a2 else "D2", code=code, stage=stage, task_id="T901", raw=1, unique=1, unknown_revision=0).items():
                                self.assertEqual(row[key], value)
                            wrong_actor = "operator" if actor == "fsm" else "fsm"
                            rejected = report.spec_feedback(tasks, [dict(event, actor=wrong_actor)])["projects"]["alpha"]["early"]
                            self.assertEqual((rejected["raw"], rejected["unique"]), (0, 0))
        base = dict(version=1, stage="analyst_submit", reason_code="profile_unavailable", spec_sha=sha, explanation="не включать в ключ")
        event = dict(id=1, task_id="T901", actor="fsm", action=actions[1], detail=json.dumps(base))
        for field, value in [("actor", "operator"), ("actor", "agent"), ("action", "reason_code"), ("version", True), ("version", 1.0), ("version", "1"), ("version", 2), ("stage", "unknown"), ("reason_code", "unknown")]:
            with self.subTest(field=field, value=value):
                changed = dict(event)
                if field in ["actor", "action"]:
                    changed[field] = value
                else:
                    changed["detail"] = json.dumps(dict(base, **{field: value}))
                early = report.spec_feedback(tasks, [changed])["projects"]["alpha"]["early"]
                self.assertEqual((early["raw"], early["unique"], early["unknown_revision"]), (0, 0, 0))
        for field in ["version", "stage", "reason_code"]:
            detail = dict(base)
            detail.pop(field)
            early = report.spec_feedback(tasks, [dict(event, detail=json.dumps(detail))])["projects"]["alpha"]["early"]
            self.assertEqual((early["raw"], early["unique"]), (0, 0))
        for detail in ["{broken", "reason_code profile_unavailable", "[]", "null", "1", "{}"]:
            early = report.spec_feedback(tasks, [dict(event, detail=detail)])["projects"]["alpha"]["early"]
            self.assertEqual((early["raw"], early["unique"]), (0, 0))
        for revision in [None, "", "abc", "g" * 64, 123, "a" * 40, "absent"]:
            for action, expected in [(actions[1], 2), (actions[0], 0)]:
                detail = dict(base, reason_code="spec_unavailable", spec_sha=revision)
                if revision == "absent":
                    detail.pop("spec_sha")
                entries = [dict(event, id=i, action=action, detail=json.dumps(detail)) for i in [2, 3]]
                entries.insert(0, dict(event, id=1, action="аудит SPEC: вход", detail=json.dumps({"spec_sha": "a" * 40})))
                early = report.spec_feedback(tasks, entries)["projects"]["alpha"]["early"]
                self.assertEqual((early["raw"], early["unique"], early["unknown_revision"]), (expected, 0, expected))
        entries = [dict(event, id=i, detail=json.dumps(dict(base, explanation=str(i)))) for i in [1, 2, 3]]
        early = report.spec_feedback(tasks, entries)["projects"]["alpha"]["early"]
        self.assertEqual((early["raw"], early["unique"]), (3, 1))
        for extra in [
            dict(event, detail=json.dumps(dict(base, spec_sha=other_sha))),
            dict(event, detail=json.dumps(dict(base, stage="operator_submit"))),
            dict(event, detail=json.dumps(dict(base, reason_code="route_unavailable"))),
            dict(event, task_id="T902"),
        ]:
            early = report.spec_feedback(tasks, entries + [dict(extra, id=4)])["projects"]["alpha"]["early"]
            self.assertEqual((early["raw"], early["unique"]), (4, 2))
        # Десять фиксированных ID из AC, один код: это десять находок, не возвратов.
        ids = ["T901", "T902", "T903", "T904", "T905", "T906", "T907", "T908", "T909", "T910"]
        summary = report.spec_feedback([dict(id=t, target="alpha") for t in ids], [dict(event, id=i, task_id=t) for i, t in enumerate(ids, 1)])["projects"]["alpha"]
        self.assertEqual((summary["early"]["raw"], summary["early"]["unique"]), (10, 10))
        self.assertEqual(summary["returns"]["total"], 0)

    def test_ac5_decisions_returns_and_reason_pairs_are_distinct(self):
        """Эталон пяти решений даёт три возврата и четыре пары переход–причина.

        Группа: долгоживущий
        Красен до реализации: spec_feedback отсутствует в report.
        Ловит мутацию: счёт решений по уникальным причинам даёт четыре вместо
        пяти; объединение одинакового кода разных классов создаёт ложный повтор.
        """
        assert hasattr(report, "spec_feedback"), "нет spec_feedback"

        def document(texts):
            return "# Решение Оператора на гейте SPEC\n\n## Решения\n" + "".join(
                f"### Решение {n}\nТекст: {text} уточнение\n"
                "Утверждения о коде и поведении: нет\n"
                "Чем проверяется: AC-5; не меняет файлов\n"
                "Существующие тесты: нет\nПрежние решения: первое решение\n"
                "Зоны: выполнимо в зонах SPEC\n" for n, text in enumerate(texts, 1))

        for first, known, x_decisions in [
            (["[spec:counterexample]", "[spec:counterexample]", "[spec:green-list]"], 5, 4),
            (["[spec:counterexample] [spec:counterexample] [spec:green-list]"], 3, 3),
        ]:
            with self.subTest(first=first):
                steps = []
                for task, texts in [("T901", first), ("T901", ["[spec:counterexample]"]), ("T902", ["[spec:counterexample]"])]:
                    steps.extend([
                        dict(id=len(steps)+1, task_id=task, actor="fsm", action="state -> spec_gate", detail=""),
                        dict(id=len(steps)+2, task_id=task, actor="operator", action="state -> spec_writing", detail="возврат из spec_gate: " + document(texts)),
                    ])
                summary = report.spec_feedback([dict(id="T901", target="alpha"), dict(id="T902", target="alpha")], steps)["projects"]["alpha"]
                self.assertEqual(summary["returns"], dict(operator=3, after_pass=0, automatic_fail=0, total=3))
                self.assertEqual(summary["decisions"], dict(known=known, labelled=known))
                self.assertEqual(summary["transition_code_pairs"], 4)
                self.assertEqual(summary["coverage"], dict(full=3, partial=0, unknown=0))
                reasons = {(row["class"], row["code"]): row for row in summary["reasons"]}
                self.assertEqual(set(reasons), {("spec", "counterexample"), ("spec", "green-list")})
                x, y = reasons[("spec", "counterexample")], reasons[("spec", "green-list")]
                self.assertEqual((x["decisions"], x["returns"], x["task_returns"]), (x_decisions, 3, {"T901": 2, "T902": 1}))
                self.assertEqual((y["decisions"], y["returns"], y["task_returns"]), (1, 1, {"T901": 1}))
        steps = []
        for task, label in [("T901", "spec"), ("T902", "operator")]:
            steps.extend([
                dict(id=len(steps)+1, task_id=task, actor="fsm", action="state -> spec_gate", detail=""),
                dict(id=len(steps)+2, task_id=task, actor="operator", action="state -> spec_writing", detail="возврат из spec_gate: " + document([f"[{label}:x]"])),
            ])
        summary = report.spec_feedback([dict(id="T901", target="alpha"), dict(id="T902", target="alpha")], steps)["projects"]["alpha"]
        reasons = {(r["class"], r["code"]): r for r in summary["reasons"]}
        self.assertEqual(set(reasons), {("spec", "x"), ("operator", "x")})
        self.assertEqual(reasons[("spec", "x")]["task_returns"], {"T901": 1})
        self.assertEqual(reasons[("operator", "x")]["task_returns"], {"T902": 1})

    def test_ac6_coverage_and_project_membership_need_confirmed_returns(self):
        """Полные, частичные и неизвестные возвраты сохраняют отдельные знаменатели.

        Группа: долгоживущий
        Красен до реализации: spec_feedback отсутствует в report.
        Ловит мутацию: наличие одной метки объявляет возврат полным;
        steps.target переносит чужую причину в проект и создаёт ложный повтор.
        """
        assert hasattr(report, "spec_feedback"), "нет spec_feedback"

        def document(texts):
            return "# Решение Оператора на гейте SPEC\n\n## Решения\n" + "".join(
                f"### Решение {n}\nТекст: {text}\n"
                "Утверждения о коде и поведении: нет\n"
                "Чем проверяется: AC-6; не меняет файлов\n"
                "Существующие тесты: нет\nПрежние решения: первое решение\n"
                "Зоны: выполнимо в зонах SPEC\n" for n, text in enumerate(texts, 1))

        full = document(["[spec:x] первое", "[spec:y] второе"])
        partial = document(["[spec:x] первое", "без метки"])
        # Три возврата основного примера, затем независимые варианты неизвестности.
        for extra, known, labelled, full_count, partial_count, unknown in [
            ([], 4, 3, 1, 1, 1),
            ([document(["без метки"])], 5, 3, 1, 1, 2),
            ([full.replace("Зоны:", "Нет поля:")], 4, 3, 1, 1, 2),
            ([document(["[unknown:x] [spec:x] текст"])], 5, 4, 1, 2, 1),
        ]:
            steps = []
            for text in [full, partial, "старый свободный текст pass [spec:x]"] + extra:
                steps.extend([
                    dict(id=len(steps)+1, task_id="T901", target="beta", actor="fsm", action="state -> spec_gate", detail=""),
                    dict(id=len(steps)+2, task_id="T901", target="beta", actor="operator", action="state -> spec_writing", detail="возврат из spec_gate: " + text),
                ])
            tasks = [dict(id="T901", target="alpha"), dict(id="T902", target="beta"), dict(id="T903", target="empty")]
            baseline = report.spec_feedback(tasks, steps)["projects"]["alpha"]
            self.assertEqual(baseline["decisions"], dict(known=known, labelled=labelled))
            self.assertEqual(baseline["coverage"], dict(full=full_count, partial=partial_count, unknown=unknown))
            self.assertEqual(sum(baseline["coverage"].values()), baseline["returns"]["total"])
            for task, actor, action, detail in [
                ("T901", "operator", "решение", full),
                ("T901", "operator", "approve отклонён", full),
                ("T902", "fsm", "state -> spec_gate", ""),
                ("T902", "operator", "state -> spec_writing", "возврат из spec_gate: " + document(["[spec:x] текст"])),
                ("T999", "fsm", "state -> spec_gate", ""),
                ("T999", "operator", "state -> spec_writing", "возврат из spec_gate: " + full),
            ]:
                steps.append(dict(id=len(steps)+1, task_id=task, target="alpha", actor=actor, action=action, detail=detail))
            result = report.spec_feedback(tasks, steps)["projects"]
            self.assertEqual(result["alpha"], baseline)
            self.assertEqual(result["beta"]["returns"]["total"], 1)
            self.assertEqual(result["beta"]["reasons"][0]["task_returns"], {"T902": 1})
            self.assertEqual(set(result["alpha"]["task_ids"]), {"T901"})
            self.assertEqual(result["empty"]["returns"]["total"], 0)
            self.assertEqual(result["empty"]["reasons"], [])
            self.assertEqual(result["empty"]["task_ids"], [])
        # Автоматический fail и два неизвестных возврата не образуют причину unknown.
        entries = [
            ("T901", "fsm", "state -> spec_audit", ""),
            ("T901", "fsm", "state -> spec_writing", "аудит SPEC: вердикт fail, возврат 1 из 2"),
            ("T901", "fsm", "аудит SPEC: возврат аналитику по fail", "вердикт fail"),
            ("T901", "fsm", "state -> spec_gate", ""),
            ("T901", "operator", "state -> spec_writing", "старые данные"),
            ("T902", "fsm", "state -> spec_gate", ""),
            ("T902", "operator", "state -> spec_writing", "старые данные"),
        ]
        result = report.spec_feedback([dict(id="T901", target="alpha"), dict(id="T902", target="alpha")], [dict(id=i, task_id=t, actor=a, action=b, detail=d) for i, (t, a, b, d) in enumerate(entries, 1)])["projects"]["alpha"]
        self.assertEqual(result["coverage"], dict(full=0, partial=0, unknown=3))
        self.assertEqual(result["decisions"], dict(known=0, labelled=0))
        self.assertEqual(result["reasons"], [])
        self.assertEqual(result["transition_code_pairs"], 0)
        self.assertEqual(report.spec_feedback([], []), {"projects": {}})

    def test_ac7_feedback_html_exposes_counts_without_free_text(self):
        """Новый блок показывает отдельные метрики и экранирует данные сводки.

        Группа: долгоживущий
        Красен до реализации: spec_feedback_html отсутствует в report.
        Ловит мутацию: рендер вставляет сырой проект как тег, теряет счётчик
        редакций либо выводит свободные поля решения вместо чисел.
        """
        assert hasattr(report, "spec_feedback_html"), "нет spec_feedback_html"
        from html import escape, unescape

        # Различимые фиксированные числа не дают одному соседнему счётчику скрыть пропуск.
        project, task = 'p<script>"&', 'T<901>"&'
        summary = {"projects": {project: dict(
            task_ids=[task],
            audit_first={"pass": 11, "concerns": 13, "fail": 17},
            audit_repeat={"pass": 19, "concerns": 23, "fail": 29},
            returns=dict(operator=31, after_pass=7, automatic_fail=37, total=68),
            decisions=dict(known=97, labelled=89),
            coverage=dict(full=5, partial=3, unknown=60),
            transition_code_pairs=12,
            reasons=[{ "class": "spec", "code": "counterexample", "decisions": 53, "returns": 7, "task_returns": {task: 7}},
                     { "class": "spec", "code": "green-list", "decisions": 36, "returns": 5, "task_returns": {task: 5}}],
            early=dict(raw=79, unique=71, unknown_revision=2, reasons=[dict(family="A2", code="profile_unavailable", stage="analyst_submit", task_id=task, raw=79, unique=71, unknown_revision=2)]),
            detail="TEXT_SENTINEL_ae31", explanation="EXPLANATION_SENTINEL_ae31",
            fields={"Чем проверяется": "EVIDENCE_SENTINEL_ae31"},
        )}}
        rendered = report.spec_feedback_html(summary)
        visible = unescape(re.sub(r"<[^>]*>", " ", rendered))
        self.assertIn(escape(project), rendered)
        self.assertIn(escape(task), rendered)
        self.assertNotIn("<script>", rendered)
        self.assertNotIn("<901>", rendered)
        for token in ["counterexample", "profile_unavailable", "analyst_submit", "A2"]:
            self.assertIn(token, visible)
        for number in [11, 13, 17, 19, 23, 29, 31, 7, 37, 68, 97, 89, 5, 3, 60, 12, 53, 36, 79, 71, 2]:
            with self.subTest(number=number):
                self.assertRegex(visible, rf"(?<![0-9]){number}(?![0-9])")
        for token in ["TEXT_SENTINEL_ae31", "EXPLANATION_SENTINEL_ae31", "EVIDENCE_SENTINEL_ae31"]:
            self.assertNotIn(token, rendered)
        # Любое значение, пришедшее для отображения, остаётся текстом, в том числе код.
        for field in ["family", "code", "stage"]:
            summary["projects"][project]["early"]["reasons"][0][field] = f"{field}<img>"
        rendered = report.spec_feedback_html(summary)
        for field in ["family", "code", "stage"]:
            self.assertIn(f"{field}&lt;img&gt;", rendered)
        self.assertNotIn("<img>", rendered)
        empty = report.spec_feedback_html({"projects": {}})
        empty_text = unescape(re.sub(r"<[^>]*>", " ", empty)).strip()
        self.assertTrue(empty_text, "пустая строка не сообщает об отсутствии данных")
        self.assertRegex(empty_text.lower(), r"нет|отсутств|пуст|no data")
        self.assertNotIn("counterexample", empty_text)
        # Нулевые возвраты и десять ранних находок должны остаться разными числами.
        row = summary["projects"][project]
        row.update(audit_first={"pass": 0, "concerns": 0, "fail": 0}, audit_repeat={"pass": 0, "concerns": 0, "fail": 0},
                   returns=dict(operator=0, after_pass=0, automatic_fail=0, total=0),
                   decisions=dict(known=0, labelled=0), coverage=dict(full=0, partial=0, unknown=0),
                   transition_code_pairs=0, reasons=[])
        row["early"] = dict(raw=10, unique=10, unknown_revision=0, reasons=[dict(family="D2", code="green_range", stage="operator_submit", task_id=task, raw=10, unique=10, unknown_revision=0)])
        visible = unescape(re.sub(r"<[^>]*>", " ", report.spec_feedback_html(summary)))
        self.assertRegex(visible, r"(?<![0-9])0(?![0-9])")
        self.assertRegex(visible, r"(?<![0-9])10(?![0-9])")
        self.assertIn("green_range", visible)
        # Сквозная композиция чистых поверхностей: чувствительные строки исходных
        # событий не должны появиться ни в решении, ни в HTML нового блока.
        assert hasattr(report, "spec_feedback"), "нет spec_feedback"
        decision = (
            "# Решение Оператора на гейте SPEC\n\n## Решения\n"
            "### Решение 1\nТекст: [spec:counterexample] TEXT_SENTINEL_ae31\n"
            "Утверждения о коде и поведении: опыт: CLAIM_SENTINEL_ae31\n"
            "Чем проверяется: AC-7; не меняет файлов; EVIDENCE_SENTINEL_ae31\n"
            "Существующие тесты: нет\nПрежние решения: первое решение\n"
            "Зоны: выполнимо в зонах SPEC\n")
        events = [
            dict(id=1, task_id=task, actor="fsm", action="state -> spec_gate", detail=""),
            dict(id=2, task_id=task, actor="operator", action="state -> spec_writing", detail="возврат из spec_gate: " + decision),
            dict(id=3, task_id=task, actor="operator", action="approve отклонён", detail=json.dumps(dict(version=1, stage="spec_approve", reason_code="green_range", spec_sha="b" * 64, explanation="EXPLANATION_SENTINEL_ae31"))),
        ]
        rendered = report.spec_feedback_html(report.spec_feedback([dict(id=task, target=project)], events))
        for token in ["TEXT_SENTINEL_ae31", "CLAIM_SENTINEL_ae31", "EVIDENCE_SENTINEL_ae31", "EXPLANATION_SENTINEL_ae31"]:
            self.assertNotIn(token, rendered)
        self.assertIn(escape(project), rendered)
        self.assertIn(escape(task), rendered)


    def test_early_revision_hex_case_is_same_digest(self):
        """Регистр шестнадцатеричной записи не меняет SHA текста SPEC.

        Ловит мутацию: сохранение регистра spec_sha вместо нормализации
        считает одну редакцию двумя подтверждёнными находками.
        """
        events = [dict(
            id=i, task_id="T901", actor="operator", action="approve отклонён",
            detail=json.dumps(dict(version=1, stage="spec_approve",
                                   reason_code="green_syntax", spec_sha=sha)),
        ) for i, sha in enumerate(("ab" * 32, "AB" * 32), 1)]
        result = report.spec_feedback([dict(id="T901", target="alpha")], events)
        early = result["projects"]["alpha"]["early"]
        self.assertEqual(early["raw"], 2)
        self.assertEqual(early["unique"], 1)
        self.assertEqual(early["unknown_revision"], 0)
        self.assertEqual(len(early["reasons"]), 1)
        self.assertEqual(early["reasons"][0]["unique"], 1)


    def test_ac1_rounds_tariff_sources_and_repeated_completion(self):
        """Начисления разных ролей отделены от CLI и повторов завершения.

        Группа: долгоживущий
        Красен до реализации: публичной rounds_html и тарифной пары ещё нет.
        Ловит мутацию: потеря PARTIAL с причиной обрыва уменьшает пару;
        учёт finished удваивает её, дедупликация одинаковых сумм теряет
        начисление, а ограничение ролей теряет reviewer во второй половине.
        """
        assert hasattr(report, "rounds_html"), "нет публичной rounds_html"
        from html import unescape
        from contextlib import ExitStack

        def visible(value):
            return " ".join(unescape(re.sub(r"<[^>]+>", " ", value)).split())

        def render(events):
            task = dict(id="T901", target="alpha", state="spec_writing",
                        created_at="2026-12-20 00:00:00Z", review_iters=0)
            steps = [dict(id=i, task_id="T901", actor=actor, action=action,
                          detail=detail, ts="2026-12-20 01:00:00Z")
                     for i, (actor, action, detail) in enumerate(events, 1)]
            # Поверхность обязана обходиться переданными строками истории.
            with ExitStack() as stack:
                stack.enter_context(_frozen_today("2026-12-20"))
                for obj, name in [(store, "db"), (Path, "open")]:
                    stack.enter_context(mock.patch.object(
                        obj, name, side_effect=AssertionError("внешнее чтение")))
                stack.enter_context(mock.patch(
                    "builtins.open", side_effect=AssertionError("чтение файла")))
                stack.enter_context(mock.patch(
                    "subprocess.Popen", side_effect=AssertionError("внешний процесс")))
                html = report.rounds_html([task], steps)
            # Сохраняемая таблица: поиск по смыслу заголовков, не по CSS/номеру.
            for table in re.findall(r"<table\b[^>]*>(.*?)</table>", html, re.S | re.I):
                headers = []
                for row in re.findall(r"<tr\b[^>]*>(.*?)</tr>", table, re.S | re.I):
                    if re.search(r"<th\b", row, re.I):
                        headers = [visible(c).lower() for c in re.findall(
                            r"<th\b[^>]*>(.*?)</th>", row, re.S | re.I)]
                    cells = [visible(c) for c in re.findall(
                        r"<td\b[^>]*>(.*?)</td>", row, re.S | re.I)]
                    if "T901" not in cells:
                        continue
                    tariff = [cells[i] for i, h in enumerate(headers)
                              if "тариф" in h and i < len(cells)]
                    cli = [cells[i] for i, h in enumerate(headers)
                           if "cli" in h and i < len(cells)]
                    if tariff and cli:
                        return " ".join(tariff), " ".join(cli), visible(html)
            self.fail("нет отдельных подписанных тарифной и CLI-пар в строке T901")

        def money(text):
            return re.findall(r"\$\s*(\d+\.\d+)(?!\d)", text)

        known = ("попытка 1/1, model=example, provider=example: стоимость $1.2345, "
                 "токенов 60, источник=расчёт по тарифу, разбивка по видам: input=60")
        partial = ("попытка 1/1, model=example, provider=example: таймаут шага, "
                   "финальное событие потока отсутствует — частичная стоимость по тарифу "
                   "модели example: $0.1111, источник=расчёт по тарифу, 111100 токенов, "
                   "разбивка по видам: input=111100, output=0, cache_write=0, "
                   "cache_read=0 | тариф модели с 2026-12-01")
        cli = [
            ("analyst", "agent cost KNOWN",
             "попытка 1/1, model=example, provider=example: стоимость $0.7500, "
             "токенов 60, источник=факт CLI, разбивка по видам: input=60 | actual_usd=0.75"),
            ("developer", "agent cost KNOWN", "actual_usd=1.25"),
        ]
        for reason in ["таймаут шага", "обрыв stdout-пайпа"]:
            for suffix in ["", ", note=$7.7777, input=600, дата=2027-01-01"]:
                # Числа/модель/дата в хвосте не являются новой ценой.
                k = known if not suffix else known.replace("example", "other").replace(
                    "input=60", "input=600") + suffix
                p = partial.replace("таймаут шага", reason)
                if suffix:
                    p = p.replace("example", "other").replace(
                        "2026-12-01", "2027-01-01").replace("input=111100", "input=222200") + suffix
                initial = [("analyst", "agent cost KNOWN", k),
                           ("spec_auditor", "agent cost PARTIAL", p)]
                for additions, expected in [
                    ([], ["1.3456", "1.3456"]),
                    ([("developer", "agent cost KNOWN", known.replace("1.2345", "2.0000"))],
                     ["1.3456", "3.3456"]),
                    ([("developer", "agent cost KNOWN", known.replace("1.2345", "2.0000")),
                      ("reviewer", "agent cost KNOWN", known.replace("1.2345", "2.5000"))],
                     ["1.3456", "5.8456"]),
                ]:
                    events = initial + additions + cli
                    for repeats in [False, True]:
                        with self.subTest(reason=reason, suffix=suffix, expected=expected,
                                          repeats=repeats):
                            history = list(events)
                            if repeats:
                                history += [(actor, "agent run finished", detail)
                                            for actor, _, detail in events]
                                history += [("analyst", "operator note", known)]
                            tariff_text, cli_text, text = render(history)
                            self.assertEqual(money(tariff_text), expected)
                            self.assertEqual(money(cli_text), ["0.75", "2.00"])
                            self.assertRegex(tariff_text.lower(), r"partial|частич|неполн")
                            self.assertIn("до планки", text.lower())
                            self.assertIn("всего", text.lower())

        for events, expected in [
            ([("analyst", "agent cost KNOWN", known),
              ("analyst", "agent cost KNOWN", known)], ["2.4690", "2.4690"]),
            ([("reviewer", "agent cost KNOWN", known.replace("1.2345", "2.5000"))],
             ["2.5000"]),
            ([("analyst", "agent run finished", "actual_usd=5.0, стоимость $5.0000")], []),
            ([("analyst", "agent cost KNOWN", "actual_usd=5.0")], []),
        ]:
            with self.subTest(events=events):
                tariff_text, cli_text, _ = render(events)
                self.assertEqual(money(tariff_text), expected)
                if events[0][0] == "reviewer":
                    self.assertRegex(tariff_text.split("/")[0].lower(),
                                     r"нет|не измер|неизмер|—|–")
                if not expected:
                    self.assertRegex(tariff_text.lower(), r"нет|не измер|неизмер|—|–")
                    wanted = ["5.00", "5.00"] if events[0][1] == "agent cost KNOWN" else ["0.00", "0.00"]
                    self.assertEqual(money(cli_text), wanted)

    def test_ac2_rounds_tariff_zero_missing_and_partial_history(self):
        """Ноль, неизвестные источники и неполные начисления не смешиваются.

        Группа: долгоживущий
        Красен до реализации: rounds_html с тарифной полнотой ещё нет.
        Ловит мутацию: поиск любых денег в хвосте создаёт ложное измерение;
        потеря известной части смешанной истории обнуляет её, а общая отметка
        PARTIAL ошибочно делает неполной первую половину при сбое developer.
        """
        assert hasattr(report, "rounds_html"), "нет публичной rounds_html"
        from html import unescape

        def visible(value):
            return " ".join(unescape(re.sub(r"<[^>]+>", " ", value)).split())

        def render(events):
            task = dict(id="T902", target="alpha", state="spec_writing",
                        created_at="2026-12-20 00:00:00Z", review_iters=0)
            steps = [dict(id=i, task_id="T902", actor=actor, action=action,
                          detail=detail, ts="2026-12-20 01:00:00Z")
                     for i, (actor, action, detail) in enumerate(events, 1)]
            with _frozen_today("2026-12-20"):
                html = report.rounds_html([task], steps)
            for table in re.findall(r"<table\b[^>]*>(.*?)</table>", html, re.S | re.I):
                headers = []
                for row in re.findall(r"<tr\b[^>]*>(.*?)</tr>", table, re.S | re.I):
                    if re.search(r"<th\b", row, re.I):
                        headers = [visible(c).lower() for c in re.findall(
                            r"<th\b[^>]*>(.*?)</th>", row, re.S | re.I)]
                    cells = [visible(c) for c in re.findall(
                        r"<td\b[^>]*>(.*?)</td>", row, re.S | re.I)]
                    if "T902" in cells:
                        tariff = [cells[i] for i, h in enumerate(headers)
                                  if "тариф" in h and i < len(cells)]
                        if tariff:
                            return " ".join(tariff)
            self.fail("нет тарифного результата строки T902")

        known = ("попытка 1/1, model=example, provider=example: стоимость $1.2345, "
                 "токенов 60, источник=расчёт по тарифу, разбивка по видам: input=60")
        partial = ("попытка 1/1, model=example, provider=example: таймаут шага, "
                   "финальное событие потока отсутствует — частичная стоимость по тарифу "
                   "модели example: $0.1111, источник=расчёт по тарифу, 111100 токенов, "
                   "разбивка по видам: input=111100, output=0, cache_write=0, "
                   "cache_read=0 | тариф модели с 2026-12-01")
        missing = [
            ("agent cost KNOWN", known.replace("$1.2345", "не разобрана"),
             r"нечита|не разоб|неполн|нет.*сумм|нет.*цен"),
            ("agent cost UNKNOWN", "стоимость неизвестна", r"unknown|неизвест"),
            ("agent cost UNCHARGED", "стоимость не учтена", r"uncharged|не учт"),
            ("agent cost KNOWN", known.replace("$1.2345", "$7.7777").replace(
                ", источник=расчёт по тарифу", ""), r"источник.*(?:не|нет)|не.*источник"),
            ("agent cost KNOWN", known.replace("$1.2345", "не разобрана") +
             ", input=999, тариф input=$88.0000, note=$7.7777",
             r"нечита|не разоб|неполн|нет.*сумм|нет.*цен"),
            ("agent cost PARTIAL", partial.replace(
                ", источник=расчёт по тарифу", ""), r"источник.*(?:не|нет)|не.*источник"),
            ("agent cost PARTIAL", partial.replace("$0.1111", "не разобрана") +
             ", note=$7.7777", r"нечита|не разоб|неполн|нет.*сумм|нет.*цен"),
        ]
        for action, detail, meaning in missing:
            for mixed in [False, True]:
                with self.subTest(action=action, detail=detail, mixed=mixed):
                    events = [("analyst", action, detail)]
                    if mixed:
                        events.insert(0, ("analyst", "agent cost KNOWN", known))
                    text = render(events)
                    self.assertEqual(re.findall(r"\$\s*(\d+\.\d+)", text),
                                     ["1.2345", "1.2345"] if mixed else [])
                    self.assertRegex(text.lower(), meaning)
                    self.assertRegex(text.lower(), r"неполн|частич|unknown|uncharged|неизвест|не учт|нечита|не разоб|нет|не установлен")
                    if action == "agent cost PARTIAL":
                        self.assertRegex(text.lower(), r"partial|частич|неполн")

        for events, expected, partial_expected in [
            ([], [], False),
            ([("analyst", "agent cost KNOWN", known.replace("1.2345", "0.0000"))],
             ["0.0000", "0.0000"], False),
            ([("analyst", "agent cost PARTIAL", partial)], ["0.1111", "0.1111"], True),
            ([("analyst", "agent cost KNOWN", known),
              ("analyst", "agent cost PARTIAL", partial)], ["1.3456", "1.3456"], True),
            ([("analyst", "agent cost KNOWN", "actual_usd=3.0")], [], False),
        ]:
            with self.subTest(expected=expected, events=events):
                text = render(events)
                self.assertEqual(re.findall(r"\$\s*(\d+\.\d+)", text), expected)
                if not expected:
                    self.assertRegex(text.lower(), r"нет|не измер|неизмер|—|–")
                if partial_expected:
                    self.assertRegex(text.lower(), r"partial|частич|неполн")
        text = render([("analyst", "agent cost KNOWN", known),
                       ("developer", "agent cost PARTIAL", partial)])
        self.assertEqual(re.findall(r"\$\s*(\d+\.\d+)", text), ["1.2345", "1.3456"])
        halves = text.split("/", 1)
        self.assertEqual(len(halves), 2, text)
        self.assertNotRegex(halves[0].lower(), r"partial|частич|неполн")
        self.assertRegex(halves[1].lower(), r"partial|частич|неполн")

    def test_ac3_rounds_tariff_statistics_use_measured_task_populations(self):
        """Статистика считает известные суммы задач и разные выборки половин.

        Группа: долгоживущий
        Красен до реализации: rounds_html с тарифной статистикой ещё нет.
        Ловит мутацию: среднее вместо медианы даёт 4/5 вместо 2/3;
        позиционная медиана меняется при перестановке задач, потеря нуля
        уменьшает n, а статистика событий считает две записи B двумя задачами.
        """
        assert hasattr(report, "rounds_html"), "нет публичной rounds_html"
        from html import unescape
        from datetime import datetime, timedelta

        def visible(value):
            return " ".join(unescape(re.sub(r"<[^>]+>", " ", value)).split())

        def task(name, project, created):
            return dict(id=name, target=project, state="spec_writing",
                        created_at=created, review_iters=0)

        def event(name, role, kind, amount):
            if kind == "PARTIAL":
                detail = ("попытка 1/1, model=example, provider=example: таймаут шага, "
                          "финальное событие потока отсутствует — частичная стоимость по тарифу "
                          f"модели example: ${amount}, источник=расчёт по тарифу, 111100 токенов, "
                          "разбивка по видам: input=111100, output=0, cache_write=0, "
                          "cache_read=0 | тариф модели с 2026-12-01")
            elif kind == "UNKNOWN":
                detail = "стоимость неизвестна"
            else:
                detail = (f"попытка 1/1, model=example, provider=example: стоимость ${amount}, "
                          "токенов 60, источник=расчёт по тарифу, разбивка по видам: input=60")
            return dict(task_id=name, actor=role, action="agent cost " + kind,
                        detail=detail, ts="2026-12-20 01:00:00Z")

        def totals(tasks, events, anchor):
            steps = [dict(e, id=i) for i, e in enumerate(events, 1)]
            with _frozen_today("2026-12-20"):
                html = report.rounds_html(tasks, steps)
            for table in re.findall(r"<table\b[^>]*>(.*?)</table>", html, re.S | re.I):
                rows = re.findall(r"<tr\b[^>]*>(.*?)</tr>", table, re.S | re.I)
                if not any(anchor in [visible(c) for c in re.findall(
                        r"<td\b[^>]*>(.*?)</td>", row, re.S | re.I)] for row in rows):
                    continue
                headers, result = [], []
                for row in rows:
                    if re.search(r"<th\b", row, re.I):
                        headers = [visible(c).lower() for c in re.findall(
                            r"<th\b[^>]*>(.*?)</th>", row, re.S | re.I)]
                        continue
                    cells = []
                    for attrs, content in re.findall(
                            r"<td\b([^>]*)>(.*?)</td>", row, re.S | re.I):
                        span = re.search(r"colspan=[\"']?(\d+)", attrs, re.I)
                        cells.extend([visible(content)] * (int(span[1]) if span else 1))
                    if any(t["id"] in cells for t in tasks):
                        continue
                    result += [cells[i] for i, h in enumerate(headers)
                               if "тариф" in h and i < len(cells)]
                if result:
                    return " ".join(result), visible(html)
            self.fail("нет тарифного итога проекта с задачей " + anchor)

        def check(text, sums, population, medians, means):
            # Подписи отделяют статистики; порядок их расположения не важен.
            labels = r"сумм\w*|итого|медиан\w*|средн\w*|mean|median|n\s*="
            for label, expected in [(r"сумм\w*|итого", sums),
                                    (r"медиан\w*|median", medians),
                                    (r"средн\w*|mean", means)]:
                match = re.search(rf"(?:{label})\s*:?\s*(.*?)(?={labels}|$)", text, re.I)
                self.assertIsNotNone(match, text)
                self.assertEqual(re.findall(r"\$\s*(\d+\.\d+)", match[1]), expected, text)
                halves = match[1].split("/")
                self.assertEqual(len(halves), 2, text)
                for half, count in zip(halves, population):
                    if count == 0:
                        self.assertNotRegex(half, r"\$\s*\d", text)
                        self.assertRegex(half.lower(), r"нет|не измер|неизмер|—|–")
                    else:
                        self.assertRegex(half, r"\$\s*\d+\.\d+", text)
            n = re.search(r"\bn\s*=\s*(\d+)\s*/\s*(?:n\s*=\s*)?(\d+)", text, re.I)
            self.assertIsNotNone(n, text)
            self.assertEqual(tuple(map(int, n.groups())), population, text)

        current = "2026-12-20 00:00:00Z"
        # За границей действующего окна, без предположения о числе его дней.
        old = (datetime(2026, 12, 20) - timedelta(
            days=report.OPERATOR_WINDOW_DAYS + 2)).strftime("%Y-%m-%d 00:00:00Z")
        three = [task(name, "alpha", current) for name in ["A", "B", "C"]]
        events = [event("A", "analyst", "KNOWN", "1.2345"),
                  event("B", "analyst", "KNOWN", "3.2345"),
                  event("B", "analyst", "UNKNOWN", "")]
        text, explanation = totals(three, events, "A")
        check(text, ["4.4690", "4.4690"], (2, 2),
              ["2.2345", "2.2345"], ["2.2345", "2.2345"])
        self.assertRegex(explanation.lower(), r"неполн|частич")

        six = {name: task(name, "alpha", current) for name in ["A", "B", "C", "D", "E", "F"]}
        history = [event("A", "analyst", "KNOWN", "0.0000"),
                   event("B", "analyst", "KNOWN", "0.4000"),
                   event("B", "analyst", "KNOWN", "0.6000"),
                   event("C", "analyst", "KNOWN", "3.0000"),
                   event("C", "analyst", "UNKNOWN", ""),
                   event("D", "spec_auditor", "PARTIAL", "12.0000"),
                   event("E", "developer", "KNOWN", "9.0000")]
        for order in [["A", "B", "C", "D", "E", "F"], ["D", "A", "B", "C", "E", "F"]]:
            for outside in [False, True]:
                for old_events in [False, True]:
                    with self.subTest(order=order, outside=outside, old_events=old_events):
                        tasks = [six[name] for name in order]
                        events = [dict(e, ts=old if old_events and e["task_id"] == "B" else e["ts"])
                                  for e in history]
                        if outside:
                            tasks += [task("OTHER", "beta", current), task("OLD", "alpha", old)]
                            events += [event("OTHER", "analyst", "KNOWN", "100.0000"),
                                       event("OLD", "analyst", "KNOWN", "200.0000")]
                        text, explanation = totals(tasks, events, "A")
                        check(text, ["16.0000", "25.0000"], (4, 5),
                              ["2.0000", "3.0000"], ["4.0000", "5.0000"])
                        self.assertRegex(explanation.lower(), r"известн")
                        self.assertRegex(explanation.lower(), r"неполн|частич")
                        self.assertRegex(explanation.lower(), r"неизмер|без измер|нет измер|исключ")
                        self.assertRegex(explanation.lower(), r"4\s*(?:знак|десятич)|четыр[её].*знак|0\.0001")

        for rows, events, sums, ns, medians, means in [
            ([six["F"]], [], [], (0, 0), [], []),
            ([six["E"], six["F"]], [event("E", "developer", "KNOWN", "9.0000")],
             ["9.0000"], (0, 1), ["9.0000"], ["9.0000"]),
        ]:
            with self.subTest(ns=ns):
                text, _ = totals(rows, events, rows[0]["id"])
                check(text, sums, ns, medians, means)
                self.assertRegex(text.lower(), r"нет|не измер|неизмер|—|–")


class TileHtmlTest(unittest.TestCase):

    def test_non_escalated_task_has_no_escalation_marker(self):
        """Вход — карточка модели доски (SPEC 01M5TBFH5VZ7GSRXX7VNKHFCCQ).

        Ловит мутацию: `_tile_html` ставит маркер эскалации безусловно —
        у карточки без `escalated_from` вне `escalated` появляется
        «Эскалация»."""
        row = _row(task="T001", title="Задача", state="in_dev",
                   escalated_from=None, budget_usd=10.0, spent_usd=1.0,
                   review_iters=0)

        self.assertNotIn("Эскалация", report._tile_html(row))

    def test_escalated_task_names_the_source_step(self):
        """Вход — карточка модели доски (SPEC 01M5TBFH5VZ7GSRXX7VNKHFCCQ).

        Ловит мутацию: маркер эскалации не выводится или не называет
        `escalated_from` карточки — нет «Эскалация» или «review»."""
        row = _row(task="T002", title="Задача", state="escalated",
                   escalated_from="review", budget_usd=10.0, spent_usd=1.0,
                   review_iters=1)

        html = report._tile_html(row)

        self.assertIn("Эскалация", html)
        self.assertIn("review", html)

    def test_title_is_html_escaped(self):
        """Вход — карточка модели доски (SPEC 01M5TBFH5VZ7GSRXX7VNKHFCCQ).

        Ловит мутацию: название карточки идёт в плитку без `_esc` — в HTML
        живой `<script>`."""
        row = _row(task="T003", title="<script>alert(1)</script>",
                   state="in_dev", escalated_from=None, budget_usd=1.0,
                   spent_usd=0.0, review_iters=0)

        html = report._tile_html(row)

        self.assertNotIn("<script>", html)
        self.assertIn("&lt;script&gt;", html)


class BoardHtmlTest(unittest.TestCase):

    def test_known_states_follow_canonical_fsm_order(self):
        """Вход — карточки модели доски (SPEC 01M5TBFH5VZ7GSRXX7VNKHFCCQ).

        Ловит мутацию: колонки идут в порядке карточек, а не
        `STATE_ORDER` — `done` раньше `in_dev`."""
        tasks = [
            _row(task="T001", title="A", state="done", escalated_from=None,
                budget_usd=1.0, spent_usd=0.0, review_iters=0),
            _row(task="T002", title="B", state="in_dev", escalated_from=None,
                budget_usd=1.0, spent_usd=0.0, review_iters=0),
        ]

        html = report._board_html(tasks)

        self.assertLess(html.index("in_dev"), html.index("done"))

    def test_unknown_state_is_appended_sorted_not_dropped(self):
        """Вход — карточки модели доски (SPEC 01M5TBFH5VZ7GSRXX7VNKHFCCQ).

        Ловит мутацию: колонки строятся только из `STATE_ORDER` — карточка
        неизвестного состояния пропадает с доски."""
        tasks = [_row(task="T001", title="A", state="zzz_unknown",
                     escalated_from=None, budget_usd=1.0, spent_usd=0.0,
                     review_iters=0)]

        html = report._board_html(tasks)

        self.assertIn("zzz_unknown", html)
        self.assertIn("T001", html)

    def test_no_tasks_reports_empty_board(self):
        self.assertIn("Задач нет", report._board_html([]))


class EscUsdTest(unittest.TestCase):

    def test_esc_escapes_html_special_characters(self):
        self.assertEqual(report._esc("<a>&"), "&lt;a&gt;&amp;")

    def test_usd_formats_none_as_zero(self):
        self.assertEqual(report._usd(None), "$0.00")

    def test_usd_formats_value(self):
        self.assertEqual(report._usd(12.5), "$12.50")


class MapGrowthEstimateHtmlTest(unittest.TestCase):
    """`report._map_growth_estimate_html` — денежная оценка стоимости
    карты за шаг (SPEC 01M1RGQV4DG2FX1B90W4EEETTR, AC-4; цена — тариф
    МОДЕЛИ роли `developer`, SPEC 01M300A14KRHCFB0DQXVCBJEKF,
    требование 1).

    Тариф модели может не разрешиться (каталог без прейскуранта, роль без
    яруса) — тогда `map_growth_cost_estimate` отдаёт `cost_usd: None`, и
    это состояние обязано читаться как «считать не по чему», а не как
    «бесплатно»."""

    @staticmethod
    def _estimate(cost_usd, is_estimate=False) -> dict:
        return {"tokens": 120_000, "calls": 7, "cost_usd": cost_usd,
                "is_estimate": is_estimate}

    def test_unresolved_tariff_is_printed_in_words_not_as_zero_dollars(self):
        """Ловит мутацию: печать `cost_usd` идёт через `_usd` без
        условия — `_usd(None)` даёт «$0.00», и панель утверждает, что
        карта достаётся бесплатно, вместо признания «цену не по чему
        посчитать»."""
        html = report._map_growth_estimate_html(self._estimate(None))

        self.assertNotIn("$0.00", html)
        self.assertIn("не разрешён", html)
        self.assertIn("tokens=120000", html)

    def test_resolved_tariff_is_printed_as_a_sum(self):
        """Ловит мутацию: условие перевёрнуто (словами печатается
        разрешённый тариф) — панель теряет саму цифру оценки, ради
        которой строка и заведена."""
        html = report._map_growth_estimate_html(self._estimate(1.25))

        self.assertIn("$1.25", html)
        self.assertNotIn("не разрешён", html)


class CmdReportIntegrationTest(TmpRootTest):
    """Один сквозной прогон поверх настоящей БД — склейка store.py-чтений
    и рендера в файл; детальные критерии приёмки — в
    tasks/T092/acceptance_tests/, не дублируются здесь построчно."""

    def setUp(self):
        super().setUp()
        conn = store.db()
        store.create_schema(conn)
        store.insert_task(conn, "T001", "Интеграционная задача-фикстура",
                          "in_dev", branch="task/t001-x",
                          target=config.DEFAULT_TARGET, budget_usd=10.0)

    def test_writes_report_html_under_artel_dir_and_prints_its_path(self):
        out = self.capture(report.cmd_report)

        path = config.ROOT / ".artel" / "report.html"
        self.assertTrue(path.is_file())
        self.assertIn(str(path), out)
        self.assertIn("T001", path.read_text(encoding="utf-8"))

    def test_report_sums_the_upper_estimate_across_tasks(self):
        """Ловит мутацию: `cmd_report` считает панель метрик по
        `spent_usd` и забывает просуммировать `spent_estimate_usd` по
        задачам — тогда «$7.00» не появится в сгенерированном HTML."""
        store.update_task(store.db(), "T001", spent_estimate_usd=7.0)

        self.capture(report.cmd_report)

        path = config.ROOT / ".artel" / "report.html"
        self.assertIn("$7.00", path.read_text(encoding="utf-8"))

    def test_ac8_report_includes_feedback_from_shared_journal(self):
        """Команда report связывает общую выборку, чистые функции и HTML-файл.

        Группа: долгоживущий
        Красен до реализации: новые поверхности и блок report отсутствуют.
        Ловит мутацию: блок не подключён к cmd_report либо повторно читает
        steps по ID каждой задачи, добавляя SQL и нарушая общую выборку.
        """
        assert hasattr(report, "spec_feedback"), "нет spec_feedback"
        assert hasattr(report, "spec_feedback_html"), "нет spec_feedback_html"
        conn = store.db()
        decision = (
            "# Решение Оператора на гейте SPEC\n\n## Решения\n"
            "### Решение 1\nТекст: [spec:counterexample] уточнить\n"
            "Утверждения о коде и поведении: нет\n"
            "Чем проверяется: AC-8; не меняет файлов\n"
            "Существующие тесты: нет\nПрежние решения: первое решение\n"
            "Зоны: выполнимо в зонах SPEC\n")
        # Две фиксированные вымышленные задачи одного проекта; T001 из setUp не участвует.
        for task, code in [("T901", "empty_zones"), ("T902", "protected_direct")]:
            store.insert_task(conn, task, "Пример отчёта", "spec_writing", "task/" + task.lower(), "feedback-fixture", 10.0)
            store.journal(conn, task, "fsm", "state -> spec_gate", "")
            store.journal(conn, task, "operator", "state -> spec_writing", "возврат из spec_gate: " + decision)
            store.journal(conn, task, "fsm", "переход отклонён: зоны SPEC — оформление", json.dumps(dict(version=1, stage="analyst_submit", reason_code=code, spec_sha="a" * 64)))
        tasks = store.all_tasks(conn)
        steps = store.all_steps(conn)
        summary = report.spec_feedback(tasks, steps)
        self.assertEqual(summary["projects"]["feedback-fixture"]["returns"]["total"], 2)
        self.assertEqual(summary["projects"]["feedback-fixture"]["early"]["unique"], 2)
        expected = report.spec_feedback_html(summary)
        self.assertTrue(expected.strip())
        statements = []
        conn.set_trace_callback(statements.append)
        try:
            # Независимая калибровка курса уже читает task_steps для каждой задачи;
            # AC-8 ограничивает новые чтения, поэтому её изолируем публичной подменой.
            with mock.patch.object(store, "db", return_value=conn), mock.patch.object(report, "token_rate_divergence", return_value=None):
                self.capture(report.cmd_report)
        finally:
            conn.set_trace_callback(None)
        page = (self.root / ".artel" / "report.html").read_text(encoding="utf-8")
        self.assertIn(expected, page)
        # Полный журнал нужен один раз; выборки рядов других блоков по action допустимы.
        reads = [sql for sql in statements if re.search(r"\bfrom\s+steps\b", sql, re.I)]
        full_reads = [sql for sql in reads if not re.search(r"\bwhere\b", sql, re.I)]
        self.assertEqual(len(full_reads), 1, reads)
        for sql in reads:
            self.assertNotRegex(sql, r"(?i)\bwhere\b.*\btask_id\s*=\s*['\"]T90[12]")


class TaskStepLogsTest(TmpRootTest):
    """tasks/T095/SPEC.md — файлы логов задачи, доступные на диске."""

    def test_missing_logs_dir_is_an_empty_list(self):
        self.assertEqual(report._task_step_logs("T001"), [])

    def test_finds_only_logs_of_the_given_task(self):
        config.LOGS.mkdir(parents=True)
        (config.LOGS / "T001-developer-1.log").write_text("", encoding="utf-8")
        (config.LOGS / "T001-developer-2.log").write_text("", encoding="utf-8")
        (config.LOGS / "T002-developer-1.log").write_text("", encoding="utf-8")

        found = [p.name for p in report._task_step_logs("T001")]

        self.assertEqual(sorted(found),
                         ["T001-developer-1.log", "T001-developer-2.log"])


class TaskJournalFrictionTest(unittest.TestCase):
    """tasks/T095/SPEC.md, вариант 4б — трение, записанное `runner.py`
    в журнал `steps` (`agent_log.FRICTION_JOURNAL_ACTION`)."""

    def test_no_matching_rows_gives_empty_list(self):
        steps = [_row(task_id="T001", action="agent run finished", detail="rc=0")]

        self.assertEqual(report._task_journal_friction("T001", steps), [])

    def test_collects_only_this_tasks_friction_rows(self):
        steps = [
            _row(task_id="T001", action=agent_log.FRICTION_JOURNAL_ACTION,
                detail="0.5000"),
            _row(task_id="T002", action=agent_log.FRICTION_JOURNAL_ACTION,
                detail="0.9000"),
            _row(task_id="T001", action="agent run finished", detail="rc=0"),
        ]

        self.assertEqual(report._task_journal_friction("T001", steps), [0.5])

    def test_unparsable_detail_is_skipped_not_raised(self):
        steps = [_row(task_id="T001", action=agent_log.FRICTION_JOURNAL_ACTION,
                     detail="перекачка не завершилась")]

        self.assertEqual(report._task_journal_friction("T001", steps), [])


class TaskFrictionTest(TmpRootTest):
    """tasks/T095/SPEC.md, AC-2/AC-5 — среднее по шагам задачи: журнал
    (вариант 4б) в приоритете, файлы `.artel/logs/` — запасной путь,
    честный пропуск отсутствующих/нечитаемых."""

    def test_no_logs_and_no_journal_gives_no_average(self):
        self.assertEqual(report._task_friction("T001", []), (None, 0))

    def test_averages_over_every_available_log_when_journal_is_empty(self):
        config.LOGS.mkdir(parents=True)
        (config.LOGS / "T001-developer-1.log").write_text(
            _read_call("t1", "a.py") + _read_call("t2", "b.py"), encoding="utf-8")
        (config.LOGS / "T001-developer-2.log").write_text(
            _read_call("t1", "a.py") + _read_call("t2", "a.py"), encoding="utf-8")

        avg, n = report._task_friction("T001", [])

        self.assertEqual(n, 2)
        self.assertEqual(avg, 0.25)  # (0.0 + 0.5) / 2

    def test_a_log_that_disappears_before_reading_is_skipped_not_raised(self):
        config.LOGS.mkdir(parents=True)
        (config.LOGS / "T001-developer-1.log").write_text(
            _read_call("t1", "a.py"), encoding="utf-8")

        with mock.patch.object(agent_log, "step_friction",
                               side_effect=OSError("вычищено prune")):
            self.assertEqual(report._task_friction("T001", []), (None, 0))

    def test_journal_rows_take_priority_over_stale_log_files(self):
        """Реальный шаг: и журнальная запись, и рендер-лог существуют —
        лог несёт 0.0 (рендер, не сырой поток), журнал несёт настоящее
        число; должно победить журнальное значение, а не их смесь."""
        config.LOGS.mkdir(parents=True)
        (config.LOGS / "T001-developer-1.log").write_text(
            "· Read a.py\n· Read a.py\n", encoding="utf-8")
        steps = [_row(task_id="T001", action=agent_log.FRICTION_JOURNAL_ACTION,
                     detail="0.7500")]

        avg, n = report._task_friction("T001", steps)

        self.assertEqual((avg, n), (0.75, 1))


class FrictionByTaskTest(unittest.TestCase):
    """tasks/T095/SPEC.md, требование 3 — только последние задачи."""

    def test_limits_to_the_most_recent_tasks(self):
        tasks = [_row(id=f"T{i:03d}") for i in range(1, 15)]

        with mock.patch.object(report, "_task_friction", return_value=(0.0, 1)):
            by_task = report._friction_by_task(tasks, [])

        self.assertEqual(len(by_task), report.FRICTION_RECENT_TASKS)
        self.assertEqual(by_task[0][0], "T005")
        self.assertEqual(by_task[-1][0], "T014")


class FrictionTrendTest(unittest.TestCase):
    """tasks/T095/SPEC.md, требование 3 — направление, без median/порогов
    (AC-9/AC-10)."""

    def test_fewer_than_two_known_values_is_insufficient_data(self):
        self.assertEqual(report._friction_trend([]), "недостаточно данных")
        self.assertEqual(report._friction_trend([("T001", 0.1, 1)]),
                         "недостаточно данных")

    def test_rising_average_is_growth(self):
        by_task = [("T001", 0.0, 1), ("T002", 0.5, 1)]

        self.assertEqual(report._friction_trend(by_task), "рост")

    def test_falling_average_is_decline(self):
        by_task = [("T001", 0.5, 1), ("T002", 0.0, 1)]

        self.assertEqual(report._friction_trend(by_task), "снижение")

    def test_unchanged_average_is_stable(self):
        by_task = [("T001", 0.2, 1), ("T002", 0.2, 1)]

        self.assertEqual(report._friction_trend(by_task), "стабильно")

    def test_tasks_without_data_are_excluded_from_the_comparison(self):
        by_task = [("T001", None, 0), ("T002", 0.0, 1), ("T003", 0.5, 1)]

        self.assertEqual(report._friction_trend(by_task), "рост")


class FrictionHtmlTest(unittest.TestCase):
    """tasks/T095/SPEC.md, требование 3 — форма блока трения в report."""

    def test_no_tasks_says_so(self):
        self.assertIn("Задач нет", report._friction_html([], []))

    def test_mentions_the_trend(self):
        self.assertIn("Тренд", report._friction_html([], []))

    def test_task_without_data_is_named_not_a_number(self):
        with mock.patch.object(report, "_task_friction", return_value=(None, 0)):
            html = report._friction_html([_row(id="T001")], [])

        self.assertIn("T001", html)
        self.assertIn("трение не посчитано", html)

    def test_task_with_data_shows_its_percentage(self):
        with mock.patch.object(report, "_task_friction", return_value=(0.25, 2)):
            html = report._friction_html([_row(id="T001")], [])

        self.assertIn("25%", html)
        self.assertIn("шагов: 2", html)


class TokenCostHtmlTest(unittest.TestCase):
    """Панель «Токены и стоимость» (SPEC 01M31ZHWJWRSACYMRWTCPBC0DM,
    требования 4-5): разрез задач и разрез ролей — каждая строка несёт
    доллары и разбивку по видам, либо прочерк вместо нуля."""

    def steps(self, task_id: str, actor: str, usd: float,
              tokens: dict = None) -> list:
        rows = []
        if tokens is not None:
            rows.append(_row(task_id=task_id, actor=actor,
                             action="agent cost KNOWN",
                             detail=_known_cost_detail(usd, tokens)))
        rows.append(_row(task_id=task_id, actor=actor,
                         action="agent run finished",
                         detail=f"rc=0, попытка 1/1, стоимость ${usd:.4f}"))
        return rows

    def test_task_row_shows_dollars_and_every_price_kind(self):
        """Строка разреза задач несёт деньги задачи и все четыре вида со
        своими числами.

        Ловит мутацию: разрез печатает только суммарное число токенов
        без разбивки — ни один `assertIn` по виду не найдёт своего
        числа.
        """
        steps = self.steps("T001", "developer", 1.25, TOKENS)

        html = report._tokens_by_task([_row(id="T001", spent_usd=1.25)], steps)

        self.assertIn("$1.25", html)
        for kind, value in TOKENS.items():
            with self.subTest(kind=kind):
                self.assertIn(f"{kind}={value}", html)

    def test_task_row_sums_the_breakdown_across_every_step_of_the_task(self):
        """Два шага разных ролей одной задачи складываются в одну строку
        задачи по каждому виду.

        Ловит мутацию: разрез задач берёт разбивку первого (или
        последнего) шага вместо суммы — `input` окажется 11, а не 22, и
        проверка покраснеет.
        """
        steps = (self.steps("T001", "developer", 1.25, TOKENS)
                 + self.steps("T001", "reviewer", 2.5, TOKENS))

        html = report._tokens_by_task([_row(id="T001", spent_usd=3.75)], steps)

        self.assertIn(f"токенов {TOKENS_TOTAL * 2}", html)
        self.assertIn(f"input={TOKENS['input'] * 2}", html)

    def test_task_without_token_records_shows_a_dash_not_zero(self):
        """Задача, чей шаг завершился без разбивки usage, показана с
        деньгами и прочерком вместо суммы и вместо разбивки.

        Ловит мутацию: отсутствующая разбивка подставляется
        `.get(kind, 0)` — в строке появятся `input=0 … cache_read=0`
        («задача прошла бесплатно»), и `assertNotIn` по каждому виду
        покраснеет.
        """
        steps = self.steps("T002", "developer", 4.25)

        html = report._tokens_by_task([_row(id="T002", spent_usd=4.25)], steps)

        self.assertIn("$4.25", html)
        self.assertIn(f"токенов {DASH}", html)
        for kind in TOKEN_KINDS:
            with self.subTest(kind=kind):
                self.assertNotIn(f"{kind}=", html)

    def test_role_row_keeps_every_role_on_its_own_numbers(self):
        """Разрез ролей считает деньги и токены по КАЖДОЙ роли отдельно,
        складывая её шаги поперёк задач.

        Ловит мутацию: разрез складывает все строки «agent cost KNOWN»
        без группировки по actor — обе роли получат одну и ту же
        разбивку, и проверка «у reviewer свои числа» покраснеет.
        """
        triple = {kind: value * 3 for kind, value in TOKENS.items()}
        steps = (self.steps("T001", "developer", 1.25, TOKENS)
                 + self.steps("T002", "developer", 1.25, TOKENS)
                 + self.steps("T001", "reviewer", 2.5, triple))

        html = report._tokens_by_role(steps)

        rows = [row for row in html.split("</div>") if row.strip()]
        developer = next(r for r in rows if "developer" in r)
        reviewer = next(r for r in rows if "reviewer" in r)
        # developer — два шага в разных задачах, reviewer — один тройной:
        # суммы ролей (120 и 180) не совпадают ни между собой, ни с общей.
        self.assertIn("$2.50", developer)
        self.assertIn(f"токенов {TOKENS_TOTAL * 2}", developer)
        self.assertIn(f"input={TOKENS['input'] * 2}", developer)
        self.assertIn("$2.50", reviewer)
        self.assertIn(f"токенов {TOKENS_TOTAL * 3}", reviewer)
        self.assertIn(f"input={TOKENS['input'] * 3}", reviewer)

    def test_role_without_token_records_shows_a_dash_not_zero(self):
        """Роль, у которой нет ни одной записи с разбивкой, показана в
        разрезе ролей прочерком.

        Ловит мутацию: разрез ролей печатает нулевую разбивку вместо
        прочерка — `assertNotIn` по каждому виду покраснеет.
        """
        html = report._tokens_by_role(self.steps("T002", "analyst", 0.75))

        self.assertIn("$0.75", html)
        self.assertIn(f"токенов {DASH}", html)
        self.assertIn(f"разбивка по видам {DASH}", html)
        for kind in TOKEN_KINDS:
            with self.subTest(kind=kind):
                self.assertNotIn(f"{kind}=", html)

    def test_row_without_breakdown_shows_the_total_of_the_finished_row(self):
        """Задача, чьи шаги записаны прежним видом записи (сумма в строке
        завершения, разбивки по видам нет), показана своим числом рядом
        с прочерком разбивки.

        Ловит мутацию: сумма читается ТОЛЬКО из «agent cost KNOWN» —
        строка получит «токенов —» при известных 60 токенах в журнале
        (REVIEW.md итерации 1, R1-F1), и `assertIn` на числе покраснеет.
        """
        steps = [_row(task_id="T001", actor="developer",
                      action="agent run finished",
                      detail=(f"rc=0, попытка 1/1, стоимость $1.2500, "
                              f"токенов {TOKENS_TOTAL}"))]

        html = report._tokens_by_task([_row(id="T001", spent_usd=1.25)], steps)

        self.assertIn(f"токенов {TOKENS_TOTAL}", html)
        self.assertIn(f"разбивка по видам {DASH}", html)

    def test_partial_breakdown_names_its_own_sum_next_to_the_total(self):
        """Строка, где разбивка покрывает ЧАСТЬ шагов (первый шаг записан
        обоими носителями, второй — только суммой строки завершения),
        называет разбивочное число явно: «токенов 100 (с разбивкой 60:
        …)».

        Ловит мутацию: скобки печатаются как разложение суммы («токенов
        100 (input=11, …)») — четыре числа в них не складываются в
        показанное рядом 100, и на журнале пульта так врут все четыре
        строки разреза ролей (REVIEW.md итерации 2, R2-F1); `assertIn`
        на пометке «с разбивкой» покраснеет.
        """
        legacy_total = 40
        steps = [
            _row(task_id="T001", actor="developer", action="agent cost KNOWN",
                 detail=_known_cost_detail(1.25, TOKENS)),
            _row(task_id="T001", actor="developer",
                 action="agent run finished",
                 detail=(f"rc=0, попытка 1/2, стоимость $1.2500, "
                         f"токенов {TOKENS_TOTAL}")),
            _row(task_id="T001", actor="developer",
                 action="agent run finished",
                 detail=(f"rc=0, попытка 2/2, стоимость $0.5000, "
                         f"токенов {legacy_total}")),
        ]

        html = report._tokens_by_role(steps)

        self.assertIn(f"токенов {TOKENS_TOTAL + legacy_total} "
                      f"(с разбивкой {TOKENS_TOTAL}:", html)
        self.assertIn(f"input={TOKENS['input']}", html)

    def test_role_with_tokens_but_no_cost_row_stays_in_the_cut(self):
        """Роль, чьи токены журнал записал, а стоимость — нет, остаётся в
        разрезе ролей: со своими токенами и прочерком вместо денег.

        Ловит мутацию: список ролей строится только по «agent run
        finished» со стоимостью — роль исчезает из разреза целиком
        (REVIEW.md итерации 1, R1-F2), и `assertIn` на её имени
        покраснеет.
        """
        steps = [_row(task_id="T001", actor="test_author",
                      action="agent cost KNOWN",
                      detail=_known_cost_detail(1.25, TOKENS))]

        html = report._tokens_by_role(steps)

        self.assertIn("test_author", html)
        self.assertIn(f"test_author: {DASH}", html)
        self.assertIn(f"токенов {TOKENS_TOTAL}", html)

    def test_empty_report_says_so_instead_of_printing_zeroes(self):
        """Пульт без задач и без шагов не печатает ни нулевых денег, ни
        нулевой разбивки — обе подсекции говорят словами.

        Ловит мутацию: пустой разрез рендерится строкой-заглушкой с
        `$0.00` и нулями по видам — `assertNotIn` на «$» покраснеет.
        """
        html = report._token_cost_html([], [])

        self.assertIn("Задач нет", html)
        self.assertIn("Шагов с учтённой стоимостью нет", html)
        self.assertNotIn("$", html)


class _frozen_today:
    """Подмена «сегодня» для `report._operator_journal_by_day` (окно 14
    дней считается от `datetime.now`) — без неё тест был бы завязан на
    реальную дату запуска и требовал бы пересчёта смещений руками."""

    def __init__(self, iso_date: str):
        self.iso_date = iso_date
        self._patcher = None

    def __enter__(self):
        from datetime import datetime, timezone
        from unittest import mock

        fixed = datetime.fromisoformat(self.iso_date).replace(tzinfo=timezone.utc)

        class _FrozenDatetime(datetime):
            @classmethod
            def now(cls, tz=None):
                return fixed if tz is None else fixed.astimezone(tz)

        self._patcher = mock.patch.object(report, "datetime", _FrozenDatetime)
        self._patcher.start()
        return self

    def __exit__(self, *exc_info):
        self._patcher.stop()


def _bash_call(call_id: str, command: str) -> str:
    """Строка потока с одним вызовом Bash — тот же формат, что `_read_call`
    выше, инструмент другой (наблюдатель роста карты не различает
    инструменты, `_map_growth_tool_call_count` считает любой `tool_use`)."""
    return _event(type="assistant", message={"role": "assistant", "content": [
        {"type": "tool_use", "id": call_id, "name": "Bash",
         "input": {"command": command}}]})


class MapGrowthToolCallCountTest(TmpRootTest):
    """`report._map_growth_tool_call_count` — независимая копия разбора
    `--output-format stream-json` внутри report.py (зона задачи
    01M1RGQV4DG2FX1B90W4EEETTR не включает agent_log.py)."""

    def test_counts_tool_use_blocks_across_lines(self):
        """Ловит мутацию: `_map_growth_tool_call_count` перестаёт
        накапливать `count` по всем строкам файла (например, выходит из
        цикла после первой строки или переприсваивает `count` вместо
        `+=`) — тогда для двух строк с `tool_use` результат не будет 2."""
        log_path = config.LOGS / "T001-developer-1.log"
        config.LOGS.mkdir(parents=True, exist_ok=True)
        log_path.write_text(
            _bash_call("c1", "echo a") + _read_call("c2", "x.py"), encoding="utf-8")

        self.assertEqual(report._map_growth_tool_call_count(log_path), 2)

    def test_ignores_non_json_and_non_assistant_lines(self):
        """Ловит мутацию: `_map_growth_tool_call_count` перестаёт
        отбрасывать строку, не начинающуюся с `{` (падает
        `json.JSONDecodeError` на нераспознанном выводе CLI), либо
        начинает считать `tool_use` внутри событий с `role="user"` —
        тогда результат для одного реального вызова не будет равен 1."""
        log_path = config.LOGS / "T001-developer-1.log"
        config.LOGS.mkdir(parents=True, exist_ok=True)
        log_path.write_text(
            "не JSON, вывод CLI на stderr\n"
            + _event(type="user", message={"role": "user", "content": []})
            + _bash_call("c1", "echo a"),
            encoding="utf-8")

        self.assertEqual(report._map_growth_tool_call_count(log_path), 1)


class MapGrowthCallsEstimateTest(TmpRootTest):
    """`report._map_growth_calls_estimate` — фолбэк AC-3 без единого файла
    лога на диске вовсе (retention уже вычистил `.artel/logs/`)."""

    def test_missing_logs_dir_falls_back_to_named_constant(self):
        """Ловит мутацию: `_map_growth_calls_estimate` подставляет число
        прямо литералом вместо чтения `config.MAP_GROWTH_CALLS_ESTIMATE`
        (первый ассерт разойдётся при смене константы), либо возвращает
        `is_estimate=False` при пустой выборке (второй ассерт упадёт)."""
        conn = store.db()
        store.create_schema(conn)
        store.insert_task(conn, "T001", "Задача", "done", "task/t001",
                          config.DEFAULT_TARGET, 10.0)
        self.assertFalse(config.LOGS.exists())

        calls, is_estimate = report._map_growth_calls_estimate(conn)

        self.assertEqual(calls, config.MAP_GROWTH_CALLS_ESTIMATE)
        self.assertTrue(is_estimate)


class MapSizeEntriesTest(TmpRootTest):
    """`report._map_size_entries` — внутренний помощник, разбирающий
    JSON `detail` записей «карта: размер» этого target."""

    def setUp(self):
        super().setUp()
        conn = store.db()
        store.create_schema(conn)
        self.conn = conn
        store.insert_task(conn, "T001", "Задача", "done", "task/t001",
                          "alpha", 10.0)

    def test_unparsable_detail_json_is_skipped_not_raised(self):
        """Ловит мутацию: `_map_size_entries` перестаёт ловить
        `(TypeError, ValueError)` вокруг `json.loads(s["detail"])` —
        нераспознаваемый `detail` роняет функцию исключением вместо
        того, чтобы просто выпасть из выдачи, и `len(entries)` не будет
        равен 1."""
        store.journal(self.conn, "T001", "orchestrator", report.MAP_SIZE_ACTION,
                     "не JSON вовсе")
        store.journal(self.conn, "T001", "orchestrator", report.MAP_SIZE_ACTION,
                     json.dumps({"bytes_total": 1000, "sections_total": 2,
                               "bytes_by_dir": {}}))

        entries = report._map_size_entries(self.conn, "alpha")

        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["bytes_total"], 1000)

    def test_ignores_entries_of_other_actions(self):
        """Ловит мутацию: `_map_size_entries` ослабляет сравнение
        `s["action"] != MAP_SIZE_ACTION` (например, до проверки
        подстроки или отбрасывает фильтр вовсе) — тогда запись журнала
        постороннего action попадёт в `entries` и список не будет
        пустым."""
        store.journal(self.conn, "T001", "orchestrator", "не карта: размер",
                     json.dumps({"bytes_total": 999}))

        entries = report._map_size_entries(self.conn, "alpha")

        self.assertEqual(entries, [])


class MapGrowthHtmlTest(TmpRootTest):
    """`report._map_growth_html` — блок «Рост карты кодовой базы»: одна
    строка на каждый target, «измерений нет» без обращения к константам
    части 1, ещё не объявленным в config.py до её мержа."""

    def setUp(self):
        super().setUp()
        conn = store.db()
        store.create_schema(conn)
        self.conn = conn

    def test_no_tasks_at_all_reports_empty(self):
        """Ловит мутацию: `_map_growth_html` теряет короткое замыкание
        `if not targets: return ...` (падает на пустом множестве target
        внутри `_map_growth_target_html` или возвращает пустую строку) —
        тогда подстроки «Задач нет» не будет в результате."""
        html = report._map_growth_html(self.conn, [])

        self.assertIn("Задач нет", html)

    def test_target_without_a_single_record_shows_fixed_message(self):
        """Ловит мутацию: `_map_growth_target_html` перестаёт коротко
        замыкаться на пустом `rows` и пытается посчитать калибровку/
        оценку до мержа части 1 (падает `AttributeError` на отсутствующей
        `config.MAP_GROWTH_CALIBRATION_MERGES`) или теряет имя target в
        разметке — тогда `report.NO_MEASUREMENTS_TEXT`/«ghost» не
        появятся в выдаче."""
        store.insert_task(self.conn, "T001", "Задача", "done", "task/t001",
                          "ghost", 10.0)

        html = report._map_growth_html(self.conn, store.all_tasks(self.conn))

        self.assertIn(report.NO_MEASUREMENTS_TEXT, html)
        self.assertIn("ghost", html)


class _StepsQueries:
    """Счётчик SQL-запросов соединения, читающих `steps`
    (`sqlite3.Connection.set_trace_callback` — приём, названный
    требованием 6 SPEC 01M3GKJFN90ATK2KECNDZXPPP6)."""

    def __init__(self, conn):
        self.conn = conn
        self.statements = []

    def __enter__(self):
        self.conn.set_trace_callback(self._trace)
        return self

    def __exit__(self, *exc_info):
        self.conn.set_trace_callback(None)
        return False

    def _trace(self, statement) -> None:
        if statement and re.search(r"\bfrom\s+steps\b", str(statement), re.I):
            self.statements.append(str(statement))

    @property
    def count(self) -> int:
        return len(self.statements)


class _StepsRows:
    """Обёртка соединения, считающая СТРОКИ, отданные SQL по запросам к
    `steps`: предмет замечания R1-F2 ревью — не число запросов, а объём
    прочитанного. Читатели журнала принимают соединение параметром, так
    что подменять внутри них нечего."""

    def __init__(self, conn):
        self._conn = conn
        self.steps_rows = 0

    def execute(self, sql, parameters=()):
        cursor = self._conn.execute(sql, parameters)
        if not re.search(r"\bfrom\s+steps\b", str(sql), re.I):
            return cursor
        rows = cursor.fetchall()
        self.steps_rows += len(rows)
        return _FetchedRows(rows)

    def __getattr__(self, name):
        return getattr(self._conn, name)


class _FetchedRows:
    """Курсор поверх уже вычитанных строк — `_StepsRows` обязан узнать их
    число, то есть дочитать курсор сам."""

    def __init__(self, rows):
        self._rows = list(rows)

    def fetchall(self):
        return list(self._rows)

    def fetchone(self):
        return self._rows[0] if self._rows else None

    def __iter__(self):
        return iter(self._rows)


class JournalIsReadInOneSelectTest(TmpRootTest):
    """`report._all_steps`/`_map_size_entries` берут журнал ОДНОЙ выборкой
    (SPEC 01M3GKJFN90ATK2KECNDZXPPP6, требование 3): число запросов к
    `steps` не зависит от числа задач, а прочитанное — то же, что давала
    выборка на каждую задачу."""

    OTHER_TARGET = "vtoroy-target"

    def setUp(self):
        super().setUp()
        store.create_schema(store.db())
        self.conn = store.db()
        self.seeded = 0

    def seed(self, count: int) -> None:
        """Задачи двух target'ов с журналом каждая — включая запись «карта:
        размер», которую читает ряд роста карты."""
        for _ in range(count):
            self.seeded += 1
            task_id = f"T{self.seeded:03d}"
            target = config.DEFAULT_TARGET if self.seeded % 2 else self.OTHER_TARGET
            store.insert_task(self.conn, task_id, f"Задача {task_id}",
                              "in_dev", f"task/{task_id.lower()}", target, 25.0)
            store.journal(self.conn, task_id, "operator", "state -> merge_gate",
                          "гейт")
            store.journal(self.conn, task_id, "orchestrator",
                          report.MAP_SIZE_ACTION,
                          json.dumps({"bytes_total": 1000 * self.seeded,
                                      "sections_total": 3,
                                      "bytes_by_dir": {"orchestrator": 500}}))

    def old_all_steps(self) -> list:
        """Прежний способ: выборка на каждую задачу + сортировка в Python."""
        steps = []
        for row in store.all_tasks(self.conn):
            steps.extend(store.task_steps(self.conn, row["id"]))
        steps.sort(key=lambda r: r["id"])
        return steps

    def test_all_steps_reads_the_same_rows_as_the_per_task_selection(self):
        """Ловит мутацию: одна выборка отдана читателю в порядке `task_id`
        (или её состав разошёлся со склейкой по задачам) — журнал уехал бы
        из сквозной хронологии, а на ней стоят и доли гейтов, и журнал
        Оператора по дням, и метрика трения.

        Утрату `ORDER BY id` целиком этот тест не ловит и не заявляет:
        эталон рядом сам сортирует список в Python, а `steps` —
        rowid-таблица, где `SCAN` даёт сегодня тот же порядок. Это
        свойство закреплено на выполненном SQL — `tests/test_store_journal.
        py::BulkJournalReadsTest::
        test_all_steps_asks_sql_itself_for_the_chronological_order`."""
        self.seed(4)
        # Журнал пульта перемешан между задачами: `seed` пишет записи
        # задачи сразу за её заведением, и без этих двух строк порядок
        # `task_id` совпал бы с порядком `id` — тест не различил бы их.
        store.journal(self.conn, "T001", "operator", "state -> done", "закрытие")
        store.journal(self.conn, "T002", "operator", "state -> done", "закрытие")

        new = [(r["id"], r["task_id"], r["action"]) for r in
               report._all_steps(self.conn, store.all_tasks(self.conn))]
        old = [(r["id"], r["task_id"], r["action"]) for r in self.old_all_steps()]

        self.assertEqual(old, new)
        self.assertEqual(sorted(new), new, "журнал отдан не по возрастанию id")

    def test_all_steps_drops_journal_rows_of_pseudo_tasks(self):
        """Записи псевдозадач журнала (пин, пересев расхода) строки `tasks`
        не имеют, и прежняя склейка по задачам их не включала.

        Ловит мутацию: фильтр «только задачи из `tasks`» снят (одна
        выборка отдана читателю как есть) — запись `pin откатан` actor'а
        `operator` попала бы в журнал Оператора по дням, то есть вывод
        отчёта изменился бы, хотя требование 5 запрещает."""
        self.seed(1)
        store.journal(self.conn, config.PIN_UPDATE_JOURNAL_TASK_ID, "operator",
                      "pin откатан", "деталь")

        steps = report._all_steps(self.conn, store.all_tasks(self.conn))

        self.assertEqual(
            [], [r for r in steps
                 if r["task_id"] == config.PIN_UPDATE_JOURNAL_TASK_ID])

    def test_steps_queries_do_not_grow_with_the_number_of_tasks(self):
        """Ловит мутацию: одна выборка сделана только в `_all_steps`, а
        `_map_size_entries` оставлен с выборкой на каждую задачу — число
        запросов осталось бы пропорциональным числу задач, и равенство
        «при 3 и при 6» покраснело бы."""
        self.seed(3)
        with _StepsQueries(self.conn) as three:
            report._all_steps(self.conn, store.all_tasks(self.conn))
            report._map_growth_html(self.conn, store.all_tasks(self.conn))

        self.seed(3)
        with _StepsQueries(self.conn) as six:
            report._all_steps(self.conn, store.all_tasks(self.conn))
            report._map_growth_html(self.conn, store.all_tasks(self.conn))

        self.assertGreater(six.count, 0, "счётчик не увидел ни одного запроса")
        self.assertEqual(three.count, six.count,
                         f"запросов при 3 задачах {three.count}, при 6 — "
                         f"{six.count}: число растёт с числом задач")

    def test_map_size_entries_still_belong_to_the_asked_target(self):
        """Ряд роста карты одного target не должен показывать записи
        другого: принадлежность берётся у каталога задач, а одна выборка
        журнала сама по себе несёт записи всех задач пульта.

        Ловит мутацию: отбор по target при переходе к одной выборке
        потерян — ряд каждого target показал бы записи обоих, и число
        записей ряда удвоилось бы."""
        self.seed(4)

        first = report._map_size_entries(self.conn, config.DEFAULT_TARGET)
        second = report._map_size_entries(self.conn, self.OTHER_TARGET)

        self.assertEqual(2, len(first))
        self.assertEqual(2, len(second))
        self.assertEqual([1000, 3000], [e["bytes_total"] for e in first])
        self.assertEqual([2000, 4000], [e["bytes_total"] for e in second])

    def test_map_size_entries_reads_only_the_rows_of_its_own_action(self):
        """Ряд роста карты собирается тремя вызовами на КАЖДЫЙ target
        (`map_size_table_rows`, `map_growth_calibration_median`,
        `map_growth_cost_estimate`), поэтому весь журнал пульта на вызов —
        это `3 × T` полных проходов на один отчёт (REVIEW.md итерации 1,
        R1-F2). Из SQL приходят только записи «карта: размер».

        Ловит мутацию: выборка вернулась к журналу целиком
        (`store.all_steps`), а отбор действия считается в Python — число
        прочитанных строк стало бы равно длине ВСЕГО журнала и росло бы и
        с числом задач, и с числом target'ов."""
        self.seed(4)
        counting = _StepsRows(self.conn)

        entries = report._map_size_entries(counting, config.DEFAULT_TARGET)

        journal_rows = len(store.all_steps(self.conn))
        self.assertEqual(2, len(entries))
        self.assertEqual(
            4, counting.steps_rows,
            f"SQL отдал {counting.steps_rows} строк при {journal_rows} "
            f"записях журнала: прочитан весь журнал, а не ряд «карта: "
            f"размер»")
        self.assertGreater(journal_rows, counting.steps_rows,
                           "фикстура не различает «весь журнал» и «ряд»")


if __name__ == "__main__":
    unittest.main()
