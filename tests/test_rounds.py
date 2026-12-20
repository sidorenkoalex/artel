"""`orchestrator/rounds.py` — свойства подсчёта «кругов до кода», не
покрытые долгоживущим файлом задачи
(`tests/test_01m59dp2gv3san54m562cqy42r_rounds.py`): проект внешней задачи
как target оповещения и блок отчёта без задач окна.
"""
from orchestrator import config, report, rounds, store
from tests.sandbox import InitializedTmpRootTest


class RoundsRaiseOnceTest(InitializedTmpRootTest):

    def setUp(self):
        super().setUp()
        self.conn = store.db()

    def test_alert_target_is_external_project_of_task(self):
        """Оповещение задачи внешнего проекта заведено на её проект.

        Ловит мутацию: target оповещения — константа `config.DEFAULT_TARGET`
        (или id задачи) вместо `store.task_target` — у задачи проекта
        `sled` target оповещения не `sled`.
        """
        store.insert_task(self.conn, "R0001", "Круги", "spec_gate",
                          "task/r0001-krugi", "sled", 25.0)
        for _ in range(config.ROUNDS_ALERT_SPEC_AUDITS):
            store.journal(self.conn, "R0001", "fsm", rounds.AUDIT_ACTION, "")
        self.assertTrue(rounds.raise_once(self.conn, "R0001"))
        found = [r for r in store.open_alerts(self.conn)
                 if r["source"] == rounds.ALERT_SOURCE]
        self.assertEqual([r["target"] for r in found], ["sled"])

    def test_report_block_without_window_tasks_says_so(self):
        """Без задач окна блок «Круги до кода» есть и говорит, что задач нет.

        Ловит мутацию: нет ветки «задач окна нет» — тело блока пустое (а
        при задачах пульта вне окна таблица итога по пустому набору роняет
        `statistics.median([])`).
        """
        html = report._rounds_html([], [])
        self.assertIn("нет", html)
        self.assertNotIn("<table", html)

    def test_ac1_return_explanation_snapshot(self):
        """Снимок отделяет подтверждённые возвраты от входов и неизвестности.

        Группа: долгоживущий
        Красен до реализации: публичных explain и explanation_limit ещё нет.
        Связка: чистый разбор синтетических записей — raise_once — хвост
        записи оповещения в изолированной БД класса. Формулировки вывода
        проверяются без привязки к разметке строк и порядку меток решения.
        Ловит мутацию: потеря второго решения или второй метки меняет
        тройки событие/решение/пара; повтор внутри одного возврата даёт
        лишний повтор; сортировка по ts меняет порядок 41/43; чужой или
        будущий шаг меняет сумму 5; слияние равных цен даёт 2 вместо 4,
        двойной учёт носителей — 8; неполная разметка теряет известную
        причину; знакомый код без согласованной формы даёт ложный отказ;
        копирование прозы раскрывает маркеры; усечение без отметки либо
        предел по строкам нарушает контракт L; ошибка D4 срывает сигнал.
        """
        assert callable(getattr(rounds, "explain", None)), "нет rounds.explain"
        assert callable(getattr(rounds, "explanation_limit", None)), "нет границы L"
        import contextlib
        import io
        import json
        import re
        from decimal import Decimal
        from unittest import mock

        limit = rounds.explanation_limit()
        assert type(limit) is int and limit > 0
        task = "R0041"  # фиксированная выбранная задача, соседняя — R0042.
        secret = "SYNTHETIC_SECRET_QZX"
        prose = ("требование 919, исполнитель Иван, полномочия одобрены "
                 + secret + " /private/operator/qzx TZ_MARK_QZX \x1b[31m\x00")
        # Только стандартная форма D4; содержание ожидаемых троек ниже
        # задаётся литералами, а не результатом разбора реализации.
        forms = {}
        for texts in [
            ("[spec:scope] проверка",), ("[spec:proof] проверка",),
            ("[operator:scope] проверка",),
            ("[spec:scope] проверка", "[spec:scope] проверка"),
            ("[spec:scope] проверка", "[spec:proof] проверка"),
            ("[spec:proof] проверка", "[spec:scope] проверка"),
            ("[spec:scope] [operator:scope] проверка",),
            ("[operator:scope] [spec:scope] проверка",),
            ("[spec:scope] [operator:scope] [spec:scope] проверка",),
            ("без метки",), ("[spec:proof] [broken] проверка",),
            ("проза [spec:scope] проверка",),
            ("[spec:scope] " + prose + "x" * (limit + 1),),
            ("[spec:" + "a" * (limit + 1) + "] проверка",),
        ]:
            text = "# Решение Оператора на гейте SPEC\n\n## Решения\n"
            for number, value in enumerate(texts, 1):
                text += (f"\n### Решение {number}\nТекст: {value}\n"
                         "Утверждения о коде и поведении: нет\n"
                         "Чем проверяется: AC-1; временный дублёр\n"
                         "Существующие тесты: нет\n"
                         "Прежние решения: первое решение\n"
                         "Зоны: выполнимо в зонах SPEC\n")
            forms[texts] = "возврат из spec_gate: " + text
        scope = forms[("[spec:scope] проверка",)]
        proof = forms[("[spec:proof] проверка",)]
        operator = forms[("[operator:scope] проверка",)]
        writing = "state -> spec_writing"
        # Имя, записи, граница, подтверждённые события, тройки, повторы,
        # обязательные признаки и известная сумма (None — суммы нет).
        cases = [
            ("третий вход без вердикта", [
                (10, "fsm", "state -> spec_audit", ""),
                (11, "operator", writing, scope),
                (12, "fsm", "state -> spec_audit", ""),
                (13, "operator", writing, proof),
                (14, "fsm", "state -> spec_audit", "")], 14,
             [(11, "возврат с гейта"), (13, "возврат с гейта")],
             {(11, 1, "spec/scope"), (13, 1, "spec/proof")}, set(), [], None),
            ("два решения не повтор", [(51, "operator", writing,
                forms[("[spec:scope] проверка", "[spec:scope] проверка")])], 51,
             [(51, "возврат с гейта")],
             {(51, 1, "spec/scope"), (51, 2, "spec/scope")}, set(), [], None),
            ("дубликат метки", [(51, "operator", writing, forms[(
                "[spec:scope] [operator:scope] [spec:scope] проверка",)])], 51,
             [(51, "возврат с гейта")],
             {(51, 1, "spec/scope"), (51, 1, "operator/scope")}, set(), [], None),
            ("повтор между событиями", [(51, "operator", writing, scope),
                (53, "operator", writing, scope)], 53,
             [(51, "возврат с гейта"), (53, "возврат с гейта")],
             {(51, 1, "spec/scope"), (53, 1, "spec/scope")}, {"spec/scope"}, [], None),
            ("разные пары", [(51, "operator", writing, scope),
                (53, "operator", writing, operator), (55, "operator", writing, proof)], 55,
             [(51, "возврат с гейта"), (53, "возврат с гейта"), (55, "возврат с гейта")],
             {(51, 1, "spec/scope"), (53, 1, "operator/scope"), (55, 1, "spec/proof")},
             set(), [], None),
            ("неполная разметка не отменяет метку", [
                (71, "operator", writing, forms[("[spec:proof] [broken] проверка",)]),
                (73, "operator", writing, proof)], 73,
             [(71, "возврат с гейта"), (73, "возврат с гейта")],
             {(71, 1, "spec/proof"), (73, 1, "spec/proof")}, {"spec/proof"},
             ["разметка неполна"], None),
            ("неизвестные причины", [(71, "operator", writing, scope),
                (72, "operator", writing, forms[("без метки",)]),
                (73, "operator", writing, "возврат из spec_gate: ### Решение 1\nТекст:"),
                (74, "operator", writing, "возврат из spec_gate: старая свободная форма")], 74,
             [(71, "возврат с гейта"), (72, "возврат с гейта"),
              (73, "возврат с гейта"), (74, "возврат с гейта")],
             {(71, 1, "spec/scope")}, set(), ["разметка неполна", "причина неизвестна"], None),
            ("метка вне начала не причина", [(51, "operator", writing,
                forms[("проза [spec:scope] проверка",)])], 51,
             [(51, "возврат с гейта")], set(), set(), ["причина неизвестна"], None),
            ("проза и длинный свободный текст", [(51, "operator", writing,
                forms[("[spec:scope] " + prose + "x" * (limit + 1),)])], 51,
             [(51, "возврат с гейта")], {(51, 1, "spec/scope")}, set(), [], None),
            ("стоимость 2+3", [(61, "analyst", "agent run finished",
                "rc=0, попытка 1/3, стоимость $2.0000"),
                (62, "analyst", "agent run finished", "rc=0, попытка 2/3, стоимость $3.0000"),
                (63, "analyst", "agent run finished", "rc=0, попытка 3/3, стоимость $7.0000")],
             62, [], set(), set(), [], Decimal("5")),
            ("равные завершения и два носителя", [
                (61, "analyst", "agent cost KNOWN", "попытка 1/3: стоимость $2.0000, токенов 60"),
                (62, "analyst", "agent run finished", "rc=0, попытка 1/3, стоимость $2.0000"),
                (63, "analyst", "agent cost KNOWN", "попытка 2/3: стоимость $2.0000, токенов 60"),
                (64, "analyst", "agent run finished", "rc=0, попытка 2/3, стоимость $2.0000")],
             64, [], set(), set(), [], Decimal("4")),
            ("частичная стоимость", [
                (61, "analyst", "agent cost KNOWN", "попытка 1/3: стоимость $2.0000, токенов 60"),
                (62, "analyst", "agent run finished", "rc=0, попытка 1/3, стоимость $2.0000"),
                (63, "analyst", "agent run finished", "rc=0, попытка 2/3, стоимость неизвестна"),
                (64, "analyst", "agent cost PARTIAL", "попытка 3/3: стоимость $8.0000")],
             64, [], set(), set(), ["стоимость неполна"], Decimal("2")),
        ]
        for order, labels in [
            ("обычный", ("[spec:scope] проверка", "[spec:proof] проверка")),
            ("обратный", ("[spec:proof] проверка", "[spec:scope] проверка")),
        ]:
            triples = ({(51, 1, "spec/scope"), (51, 2, "spec/proof"), (53, 1, "spec/proof")}
                       if order == "обычный" else
                       {(51, 2, "spec/scope"), (51, 1, "spec/proof"), (53, 1, "spec/proof")})
            cases.append(("перестановка решений " + order,
                [(51, "operator", writing, forms[labels]), (53, "operator", writing, proof)],
                53, [(51, "возврат с гейта"), (53, "возврат с гейта")],
                triples, {"spec/proof"}, [], None))
        for labels in ["[spec:scope] [operator:scope] проверка",
                       "[operator:scope] [spec:scope] проверка"]:
            cases.append(("перестановка меток " + labels,
                [(51, "operator", writing, forms[(labels,)]), (53, "operator", writing, operator)],
                53, [(51, "возврат с гейта"), (53, "возврат с гейта")],
                {(51, 1, "spec/scope"), (51, 1, "operator/scope"), (53, 1, "operator/scope")},
                {"operator/scope"}, [], None))
        for order in [False, True]:
            entries = [(41, "operator", writing, scope), (43, "operator", writing, proof),
                       (44, "operator", writing, operator)]
            cases.append(("порядок id " + str(order), entries[::-1] if order else entries,
                43, [(41, "возврат с гейта"), (43, "возврат с гейта")],
                {(41, 1, "spec/scope"), (43, 1, "spec/proof")}, set(), [], None))

        early = {"version": 1, "stage": "spec_approve",
                 "reason_code": "route_unavailable", "spec_sha": None}
        for stage, actor, action in [
            ("spec_approve", "operator", "approve отклонён"),
            ("analyst_submit", "fsm", "переход отклонён: зоны SPEC — решение Оператора"),
            ("operator_submit", "fsm", "переход отклонён: зоны SPEC — решение Оператора"),
            ("manual_audit", "operator", "spec-audit отклонён"),
            ("audit_return", "operator", "approve возврата в аудит отклонён"),
        ]:
            cases.append(("ранний " + stage, [(81, actor, action,
                json.dumps(dict(early, stage=stage)))], 81,
                [(81, "ранний отказ")], set(), set(), ["версия SPEC неизвестна"], None))
        cases.append(("четыре категории", [
            (81, "operator", writing, scope),
            (82, "fsm", "аудит SPEC: возврат аналитику по fail", "[operator:scope] " + prose),
            (83, "analyst", "state -> escalated", "[spec:proof] " + prose),
            (84, "operator", "approve отклонён", json.dumps(early))], 84,
            [(81, "возврат с гейта"), (82, "возврат аудита"),
             (83, "эскалация"), (84, "ранний отказ")],
            {(81, 1, "spec/scope")}, set(), ["версия SPEC неизвестна"], None))
        for field, value in [
            ("actor", "analyst"), ("actor", "fsm"), ("action", "agent run finished"),
            ("version", 2), ("version", True), ("stage", "manual_audit"),
            ("stage", "future_stage"), ("reason_code", "future_code"),
            ("missing", "version"), ("missing", "stage"), ("missing", "reason_code"),
            ("detail", "[]"), ("detail", "{broken"),
            ("detail", "ранний отказ route_unavailable " + prose),
        ]:
            payload = dict(early)
            actor, action = "operator", "approve отклонён"
            if field == "actor":
                actor = value
            elif field == "action":
                action = value
            elif field == "missing":
                payload.pop(value)
            elif field != "detail":
                payload[field] = value
            detail = value if field == "detail" else json.dumps(payload)
            cases.append((f"неподтверждённый {field}={value}", [(81, actor, action, detail)],
                          81, [], set(), set(), ["атрибуция неизвестна"], None))
        for detail in ["rc=0, стоимость неизвестна", "rc=0, стоимость $not-a-number", None]:
            cases.append((f"нет надёжной суммы {detail}",
                [(61, "analyst", "agent run finished", detail)], 61,
                [], set(), set(), ["стоимость неполна"], None))

        event_re = re.compile(r"\bсобытие\s+(\d+)\s*:\s*"
                              r"(возврат с гейта|возврат аудита|эскалация|ранний отказ|вход в аудит)\b", re.I)
        label_re = re.compile(r"\bрешение\s+(\d+)\s*—\s*([a-z]+/[a-z][a-z0-9_-]*)(?![\w/-])", re.I)
        repeat_re = re.compile(r"\bповтор\s*:\s*([a-z]+/[a-z][a-z0-9_-]*)(?![\w/-])", re.I)
        cost_re = re.compile(r"сумма завершений\s*:\s*\$([0-9]+(?:\.[0-9]+)?)(?![\w.])", re.I)
        for name, entries, cutoff, expected_events, expected_links, repeats, required, cost in cases:
            with self.subTest(snapshot=name):
                rows = [dict(id=n, task_id=task, actor=actor, action=action, detail=detail,
                             ts="2026-01-02" if n == 41 else "2026-01-01",
                             session_id=secret, target=secret, extra=prose)
                        for n, actor, action, detail in entries]
                rows.append(dict(id=40, task_id="R0042", actor="operator", action=writing,
                                 detail=operator, ts="2026-01-01"))
                rows.append(dict(id=60, task_id="R0042", actor="analyst",
                                 action="agent run finished", detail="rc=0, стоимость $11.0000"))
                text = rounds.explain(task, rows, cutoff)
                assert isinstance(text, str) and 0 < len(text) <= limit
                assert rounds.explanation_limit() == limit
                normalized = " ".join(text.lower().split())
                if name.startswith("нет надёжной суммы") and "разбор недоступен" in normalized:
                    assert not cost_re.search(text), "недоступная стоимость выдана за достоверную"
                    assert secret not in text and "/private/operator/qzx" not in text
                    continue
                assert re.search(r"\bзадача\s+" + task.lower() + r"\b", normalized)
                for phrase in ["требование: неизвестно", "исполнитель: неизвестно",
                               "полномочия: неизвестно", "сверить с оператором",
                               "способ подтверждения", "маршрут", "история неполна", *required]:
                    assert phrase.lower() in normalized, (name, phrase, text)
                assert "перечень усечён и неполон" not in normalized
                assert "разбор недоступен" not in normalized
                events = list(event_re.finditer(normalized))
                actual_events = [(int(m[1]), m[2].lower()) for m in events
                                 if m[2].lower() != "вход в аудит"]
                assert actual_events == expected_events, text
                links = set()
                bound_labels = 0
                for index, match in enumerate(events):
                    end = events[index + 1].start() if index + 1 < len(events) else len(normalized)
                    bound_labels += len(list(label_re.finditer(normalized[match.end():end])))
                    links.update((int(match[1]), int(m[1]), m[2].lower())
                                 for m in label_re.finditer(normalized[match.end():end]))
                assert links == expected_links, text
                assert len(list(label_re.finditer(normalized))) == bound_labels, "причина вне своего события"
                assert {m[1].lower() for m in repeat_re.finditer(text)} == repeats, text
                minimum = min(r["id"] for r in rows if r["task_id"] == task and r["id"] <= cutoff)
                assert re.search(rf"\bинтервал\s+{minimum}\s*–\s*{cutoff}(?!\d)", normalized)
                amounts = [Decimal(m[1]) for m in cost_re.finditer(text)]
                assert amounts == ([] if cost is None else [cost]), text
                for forbidden in [secret, "/private/operator/qzx", "TZ_MARK_QZX", "\x1b", "\x00",
                                  "Иван", "919", "future_stage", "future_code", "R0042"]:
                    assert forbidden not in text
                if name == "равные завершения и два носителя":
                    assert "стоимость неполна" not in normalized

        # Граница выбирается реализацией; оба входа заведомо длиннее L.
        large_inputs = [
            [dict(id=n, task_id=task, actor="operator", action=writing,
                  detail=scope, ts="2026-01-01") for n in range(1, limit + 2)],
            [dict(id=1, task_id=task, actor="operator", action=writing, ts="2026-01-01",
                  detail=forms[("[spec:" + "a" * (limit + 1) + "] проверка",)])],
        ]
        for rows in large_inputs:
            with self.subTest(bound="много событий" if len(rows) > 1 else "длинная метка"):
                text = rounds.explain(task, rows, max(r["id"] for r in rows))
                assert 0 < len(text) <= limit
                assert "перечень усечён и неполон" in text.lower()
                for phrase in ["сверить с оператором", "требование", "способ подтверждения", "маршрут"]:
                    assert phrase in " ".join(text.lower().split())
                assert rounds.explanation_limit() == limit

        # Сохранение именно результата поверхности на реальном снимке БД.
        # Несколько фиксированных видов данных, один сценарий команды.
        for index, source in enumerate([
            [dict(actor="operator", action=writing,
                  detail=forms[("[spec:scope] " + prose + "x" * (limit + 1),)])],
            large_inputs[0], large_inputs[1],
            [dict(actor="operator", action=writing, detail=proof)],
        ]):
            with self.subTest(delivery=index):
                stored_task = f"R010{index}"
                store.insert_task(self.conn, stored_task, "Снимок", "spec_gate",
                                  f"task/{stored_task.lower()}-snapshot", "sled", 25.0)
                for row in source:
                    store.journal(self.conn, stored_task, row["actor"], row["action"], row["detail"])
                for _ in range(config.ROUNDS_ALERT_SPEC_AUDITS):
                    store.journal(self.conn, stored_task, "fsm", "state -> spec_audit", "")
                snapshot = [dict(r) for r in store.task_steps(self.conn, stored_task)]
                cutoff = max(r["id"] for r in snapshot)
                original = rounds.alert_text(stored_task, rounds.count(snapshot, 0))
                # Ошибка публичного D4 имитирует отказ извлечения только
                # данных пояснения; старый подсчёт/сигнал остаётся настоящим.
                with contextlib.ExitStack() as stack:
                    if index == 3:
                        stack.enter_context(mock.patch.object(report, "spec_decision_labels",
                            side_effect=ValueError(secret + " /private/operator/qzx")))
                    expected = rounds.explain(stored_task, snapshot, cutoff)
                    output = io.StringIO()
                    with contextlib.redirect_stdout(output):
                        assert rounds.raise_once(self.conn, stored_task)
                marks = [r for r in store.task_steps(self.conn, stored_task)
                         if r["action"] == "круги до кода: оповещение"]
                assert len(marks) == 1
                detail = marks[0]["detail"]
                assert detail.startswith(original)
                tail = detail[len(original):].strip()
                assert tail == expected.strip() and tail
                assert detail[len(original):].count(expected) == 1
                assert len(expected) <= limit and len(tail) <= limit
                assert output.getvalue().count(expected) == 1
                assert secret not in tail and "/private/operator/qzx" not in tail
                if index in (1, 2):
                    assert "перечень усечён и неполон" in tail.lower()
                elif index == 3:
                    assert "разбор недоступен" in tail.lower()
                assert rounds.explanation_limit() == limit

    def test_ac1_atomic_delivery_after_write_failure(self):
        """Отказ каждой вставки не публикует половину пары и допускает повтор.

        Группа: долгоживущий
        Красен до реализации: commit сигнала оставляет 1/0 внутри отказа отметки.
        Связка: raise_once — файловая SQLite — наблюдение в триггере —
        посторонний commit — повторное открытие — доставка — ack/рост.
        Ловит мутацию: отдельный commit первой записи виден читателю
        внутри отказа второй даже при последующей компенсации; забытый
        rollback оставляет половину на исходном соединении и публикует
        её посторонним commit. Ложный успех даёт True или пояснение;
        потеря повтора оставляет 0/0, дедуп по открытости/тексту даёт
        дубль после ack/роста, старая сессия меняет session_id отметки.
        """
        import contextlib
        import io
        import os
        import sqlite3
        from unittest import mock
        from orchestrator import alerts

        # Полная конечная матрица: две точки отказа × рост × ack.
        cases = [
            ("alerts", False, False), ("alerts", False, True),
            ("alerts", True, False), ("alerts", True, True),
            ("steps", False, False), ("steps", False, True),
            ("steps", True, False), ("steps", True, True),
        ]
        for index, (table, grow, acknowledge) in enumerate(cases):
            with self.subTest(table=table, grow=grow, ack=acknowledge):
                with contextlib.ExitStack() as stack:
                    # Каждый вариант получает отдельный файл с готовой схемой.
                    path = self.root / f"atomic-{index}.sqlite"
                    conn = stack.enter_context(contextlib.closing(
                        sqlite3.connect(path, timeout=1)))
                    self.conn.backup(conn)
                    conn.row_factory = sqlite3.Row
                    task = "R0201"  # Одна задача в отдельном файле каждого варианта.
                    current_session = "rounds-delivery-session"
                    stack.enter_context(mock.patch.dict(
                        os.environ, {"ARTEL_SESSION_ID": current_session}))
                    store.insert_task(conn, task, "Повтор доставки", "spec_gate",
                                      "task/r0201-delivery", "sled", 25.0)
                    for _ in range(config.ROUNDS_ALERT_SPEC_AUDITS):
                        store.journal(conn, task, "fsm", rounds.AUDIT_ACTION,
                                      "сохранённый аудит", session_id="previous-session")
                    prepared_task = dict(store.get_task(conn, task))
                    prepared_steps = [dict(r) for r in store.task_steps(conn, task)]
                    explanation = rounds.explain(
                        task, prepared_steps, max(r["id"] for r in prepared_steps))
                    mark_query = "SELECT * FROM steps WHERE task_id=? AND action=? ORDER BY id"
                    mark_args = (task, "круги до кода: оповещение")
                    observed = []

                    def observe_failure():
                        # Новое соединение на каждое чтение: старого снимка нет.
                        with contextlib.closing(sqlite3.connect(path, timeout=1)) as reader:
                            observed.append((
                                reader.execute("SELECT COUNT(*) FROM alerts").fetchone()[0],
                                len(reader.execute(mark_query, mark_args).fetchall())))
                        return 0

                    conn.create_function("observe_failure", 0, observe_failure)
                    condition = (
                        "NEW.source='rounds' AND NEW.message LIKE 'задача R0201:%'"
                        if table == "alerts" else
                        "NEW.task_id='R0201' AND NEW.action='круги до кода: оповещение'"
                    )
                    conn.execute(f"""CREATE TRIGGER fail_delivery BEFORE INSERT ON {table}
                        WHEN {condition}
                        BEGIN
                            SELECT observe_failure();
                            SELECT RAISE(ABORT, 'injected write failure');
                        END""")
                    conn.commit()
                    output = io.StringIO()
                    result = None
                    with contextlib.redirect_stdout(output):
                        try:
                            result = rounds.raise_once(conn, task)
                        except Exception:
                            # AC допускает исключение любого класса либо отказ возвратом.
                            pass
                    assert result is not True, "отказ объявлен успешной доставкой"
                    assert explanation not in output.getvalue(), "пояснение напечатано при отказе"
                    assert observed, "триггер не наблюдал отказавшую вставку"
                    assert all(pair == (0, 0) for pair in observed), observed
                    # До close/rollback: непубликации недостаточно, остатка быть не должно.
                    assert conn.execute("SELECT COUNT(*) FROM alerts").fetchone()[0] == 0
                    assert conn.execute(mark_query, mark_args).fetchall() == []
                    with contextlib.closing(sqlite3.connect(path, timeout=1)) as reader:
                        assert reader.execute("SELECT COUNT(*) FROM alerts").fetchone()[0] == 0
                        assert reader.execute(mark_query, mark_args).fetchall() == []

                    # Штатная независимая запись сама делает commit; тест не откатывает.
                    store.journal(conn, task, "operator", "контрольная запись",
                                  "после отказа rounds")
                    control = dict(store.task_steps(conn, task)[-1])
                    with contextlib.closing(sqlite3.connect(path, timeout=1)) as reader:
                        reader.row_factory = sqlite3.Row
                        assert dict(reader.execute("SELECT * FROM steps WHERE id=?",
                                                   (control["id"],)).fetchone()) == control
                        assert reader.execute("SELECT COUNT(*) FROM alerts").fetchone()[0] == 0
                        assert reader.execute(mark_query, mark_args).fetchall() == []

                    conn.close()
                    conn = stack.enter_context(contextlib.closing(
                        sqlite3.connect(path, timeout=1)))
                    conn.row_factory = sqlite3.Row
                    assert conn.execute("SELECT COUNT(*) FROM alerts").fetchone()[0] == 0
                    assert conn.execute(mark_query, mark_args).fetchall() == []
                    assert dict(store.get_task(conn, task)) == prepared_task
                    assert [dict(r) for r in store.task_steps(conn, task)] == prepared_steps + [control]
                    conn.execute("DROP TRIGGER fail_delivery")
                    conn.commit()
                    if grow:
                        store.journal(conn, task, "fsm", rounds.AUDIT_ACTION, "рост до повтора")
                    snapshot = [dict(r) for r in store.task_steps(conn, task)]
                    message = rounds.alert_text(task, rounds.count(snapshot, 0))
                    expected = rounds.explain(task, snapshot, max(r["id"] for r in snapshot))
                    output = io.StringIO()
                    with contextlib.redirect_stdout(output):
                        assert rounds.raise_once(conn, task) is True
                    assert output.getvalue().count(expected) == 1
                    delivered = [dict(r) for r in conn.execute("SELECT * FROM alerts ORDER BY id")]
                    marks = [dict(r) for r in conn.execute(mark_query, mark_args)]
                    assert len(delivered) == len(marks) == 1
                    assert (delivered[0]["target"], delivered[0]["kind"],
                            delivered[0]["source"], delivered[0]["message"]) == (
                                "sled", "warning", "rounds", message)
                    assert delivered[0]["ack_ts"] is None
                    assert marks[0]["session_id"] == current_session
                    assert marks[0]["detail"] == message + "\n" + expected

                    conn.close()
                    conn = stack.enter_context(contextlib.closing(
                        sqlite3.connect(path, timeout=1)))
                    conn.row_factory = sqlite3.Row
                    assert [dict(r) for r in conn.execute("SELECT * FROM alerts ORDER BY id")] == delivered
                    assert [dict(r) for r in conn.execute(mark_query, mark_args)] == marks
                    if acknowledge:
                        assert alerts.ack(conn, delivered[0]["id"], "operator", "увидел") is None
                        acknowledged = dict(store.get_alert(conn, delivered[0]["id"]))
                        assert acknowledged["ack_ts"] is not None
                        for key, value in delivered[0].items():
                            if key not in ("ack_ts", "ack_by", "ack_resolution"):
                                assert acknowledged[key] == value
                        delivered = [acknowledged]
                    if grow:
                        store.journal(conn, task, "fsm", rounds.AUDIT_ACTION, "рост после доставки")
                    for repeat in (1, 2):
                        with self.subTest(repeat=repeat):
                            output = io.StringIO()
                            with contextlib.redirect_stdout(output):
                                assert rounds.raise_once(conn, task) is False
                            assert output.getvalue() == ""
                            # Все сигналы, включая ack; сравнение полных строк запрещает замену.
                            assert [dict(r) for r in conn.execute("SELECT * FROM alerts ORDER BY id")] == delivered
                            assert [dict(r) for r in conn.execute(mark_query, mark_args)] == marks

    def test_ac2_restore_mark_for_open_identical_alert(self):
        """Открытый сигнал восстанавливает отметку только при точном ключе.

        Группа: долгоживущий
        Связка: подготовленный сигнал — raise_once — файловая SQLite —
        повторное открытие — две сверки без изменения сохранённых строк.
        Ловит мутацию: безусловная вставка дублирует идентичный сигнал,
        ранний выход оставляет его без отметки. Пропуск любого из четырёх
        полей ключа подавляет новый rounds рядом с посторонним сигналом;
        замена прежнего сигнала меняет его id или содержимое.
        """
        import contextlib
        import io
        import sqlite3

        # Контроль и ровно одно отличающееся поле ключа в каждом варианте.
        for variant in ("identical", "target", "kind", "source", "message"):
            with self.subTest(variant=variant):
                with contextlib.ExitStack() as stack:
                    path = self.root / f"restore-{variant}.sqlite"
                    conn = stack.enter_context(contextlib.closing(
                        sqlite3.connect(path, timeout=1)))
                    self.conn.backup(conn)
                    conn.row_factory = sqlite3.Row
                    task = "R0301"  # Фиксированная задача; R0302 — иной текст того же проекта.
                    store.insert_task(conn, task, "Восстановление", "spec_gate",
                                      "task/r0301-restore", "sled", 25.0)
                    for _ in range(config.ROUNDS_ALERT_SPEC_AUDITS):
                        store.journal(conn, task, "fsm", rounds.AUDIT_ACTION, "")
                    snapshot = [dict(r) for r in store.task_steps(conn, task)]
                    counts = rounds.count(snapshot, 0)
                    message = rounds.alert_text(task, counts)
                    expected = rounds.explain(task, snapshot, max(r["id"] for r in snapshot))
                    key = dict(target="sled", kind="warning", source="rounds", message=message)
                    alternatives = dict(target="other-project", kind="incident", source="doctor",
                                        message=rounds.alert_text("R0302", counts))
                    if variant != "identical":
                        key[variant] = alternatives[variant]
                    store.insert_alert(conn, **key)
                    prior = [dict(r) for r in conn.execute("SELECT * FROM alerts ORDER BY id")]
                    assert len(prior) == 1
                    assert prior[0]["ack_ts"] is None
                    mark_query = "SELECT * FROM steps WHERE task_id=? AND action=? ORDER BY id"
                    mark_args = (task, "круги до кода: оповещение")
                    assert conn.execute(mark_query, mark_args).fetchall() == []
                    output = io.StringIO()
                    with contextlib.redirect_stdout(output):
                        assert rounds.raise_once(conn, task) is True
                    assert output.getvalue().count(expected) == 1
                    delivered = [dict(r) for r in conn.execute("SELECT * FROM alerts ORDER BY id")]
                    marks = [dict(r) for r in conn.execute(mark_query, mark_args)]
                    assert len(marks) == 1
                    assert marks[0]["detail"] == message + "\n" + expected
                    assert prior[0] in delivered
                    if variant == "identical":
                        assert delivered == prior
                    else:
                        assert len(delivered) == 2
                        new = [r for r in delivered if r["id"] != prior[0]["id"]]
                        assert len(new) == 1
                        assert (new[0]["target"], new[0]["kind"], new[0]["source"], new[0]["message"]) == (
                            "sled", "warning", "rounds", message)
                        assert new[0]["ack_ts"] is None
                    conn.close()
                    conn = stack.enter_context(contextlib.closing(
                        sqlite3.connect(path, timeout=1)))
                    conn.row_factory = sqlite3.Row
                    assert [dict(r) for r in conn.execute("SELECT * FROM alerts ORDER BY id")] == delivered
                    assert [dict(r) for r in conn.execute(mark_query, mark_args)] == marks
                    for repeat in (1, 2):
                        with self.subTest(repeat=repeat):
                            output = io.StringIO()
                            with contextlib.redirect_stdout(output):
                                assert rounds.raise_once(conn, task) is False
                            assert output.getvalue() == ""
                            assert [dict(r) for r in conn.execute("SELECT * FROM alerts ORDER BY id")] == delivered
                            assert [dict(r) for r in conn.execute(mark_query, mark_args)] == marks
