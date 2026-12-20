"""Аудит SPEC (SPEC 01M4MQAGRWMWR0GFDM9086P3TD) — свойства журнала визита,
не покрытые долгоживущими файлами задачи: подсказка остановки `auto` на
гейте при вердикте `fail`, сброс «последнего вердикта» новым входом в
аудит, счёт возвратов только по записям возврата, запись входа при
возврате задачи из эскалации в `spec_audit`.

Песочница — `tests.sandbox.InitializedTmpRootTest`: БД во временном каталоге, строки
задач и записи журнала заводятся публичными `store.insert_task`/
`store.journal`, git не нужен.
"""
import unittest

from orchestrator import auto, config, fsm, store
from orchestrator.advance_gates import spec_audit
from tests.sandbox import InitializedTmpRootTest, capture

TASK = "01M4MQAGRWMWR0GFDM9086P3TE"


class _AuditJournalTest(InitializedTmpRootTest):

    def setUp(self):
        super().setUp()
        self.conn = store.db()
        store.insert_task(self.conn, TASK, "Аудит фикстуры", "spec_gate",
                          f"task/{TASK.lower()}-x", config.DEFAULT_TARGET,
                          config.DEFAULT_BUDGET_USD)

    def journal(self, action: str, detail: str = "", actor: str = "fsm") -> None:
        store.journal(self.conn, TASK, actor, action, detail)

    def verdict(self, verdict: str) -> None:
        self.journal(spec_audit.VERDICT_ACTION, f"вердикт {verdict}; сигналы: нет")


class AutoStopVerdictTest(_AuditJournalTest):

    def test_gate_stop_names_fail_verdict_and_the_flag(self):
        """Остановка `auto` на гейте SPEC при последнем вердикте fail называет
        вердикт в причине и флаг `--accept-audit-fail` в подсказке; при pass
        — вердикт без флага.

        Ловит мутацию: `auto_stop_advice` не читает вердикт журнала (причина
        без «вердикт fail») или подсказка не называет флаг — Оператор,
        нажав подсказанный `approve`, получает отказ без объяснения, что
        принять fail можно только флагом.
        """
        self.verdict("fail")
        reason, hint = auto.auto_stop_advice(self.conn, TASK, "spec_gate")
        self.assertIn("вердикт fail", reason)
        self.assertIn(f'{spec_audit.ACCEPT_FAIL_FLAG} "<основание>"', hint)

        self.verdict("pass")
        reason, hint = auto.auto_stop_advice(self.conn, TASK, "spec_gate")
        self.assertIn("вердикт pass", reason)
        self.assertNotIn(spec_audit.ACCEPT_FAIL_FLAG, hint)


class LastVerdictTest(_AuditJournalTest):

    def test_new_entry_into_audit_clears_the_last_verdict(self):
        """Вердикт, после которого задача снова вошла в `spec_audit`, уже не
        «последний»: `last_verdict` — `None`, пока не записан новый.

        Ловит мутацию: `last_verdict` берёт последнюю запись вердикта без
        сверки со входами — fail прошлого визита держал бы `approve` после
        повторного аудита, ещё не вынесшего вердикт.
        """
        self.verdict("fail")
        self.assertEqual(spec_audit.last_verdict(self.conn, TASK), "fail")
        self.journal("state -> spec_audit")
        self.assertIsNone(spec_audit.last_verdict(self.conn, TASK))
        self.verdict("concerns")
        self.assertEqual(spec_audit.last_verdict(self.conn, TASK), "concerns")

    def test_return_count_counts_only_return_records(self):
        """Счётчик возвратов — число записей возврата аналитику по fail;
        вердикт на гейт, `reject` (вход в `spec_writing`) и новый вход в
        аудит его не меняют и не сбрасывают.

        Ловит мутацию: счётчик ведётся от последнего входа в `spec_writing`
        или считает все записи вердикта — после `reject` третий fail снова
        вернул бы задачу аналитику сверх лимита.
        """
        for _ in range(2):
            self.journal(spec_audit.RETURN_ACTION, "вердикт fail; возврат")
        self.verdict("pass")
        self.journal("state -> spec_writing", "возврат из spec_gate: причина")
        self.journal("state -> spec_audit")
        self.assertEqual(spec_audit.return_count(self.conn, TASK), 2)


class EscalationReturnEntryTest(_AuditJournalTest):

    def test_return_from_escalation_into_audit_records_a_new_entry(self):
        """`approve` из `escalated` с `escalated_from = spec_audit` возвращает
        задачу в аудит и пишет новую запись входа (sha SPEC и сигналы на
        момент возврата).

        Ловит мутацию: отсутствующий SPEC разрешает возврат; возврат с
        доступным SPEC не пишет запись входа — вердикт
        сверяется с sha SPEC до эскалации, и правка SPEC Оператором за
        эскалацию дала бы вечный отказ «SPEC сменился за визит аудита».
        """
        from unittest import mock
        from orchestrator import artifact_source

        spec_path = config.TASKS / TASK / "SPEC.md"
        spec_path.parent.mkdir(parents=True, exist_ok=True)
        spec_path.write_text(
            "---\ntype: spec\nstatus: ready\nschema_version: 5\n"
            "zones: app/core.py\nbudget_usd: 30\n---\n# SPEC\n",
            encoding="utf-8")
        self.journal(spec_audit.ENTRY_ACTION, "прежний визит")
        store.update_task(self.conn, TASK, state="escalated",
                          escalated_from=spec_audit.STATE)
        before = [r["id"] for r in store.task_steps(self.conn, TASK)
                  if r["action"] == spec_audit.ENTRY_ACTION]

        with mock.patch.object(artifact_source, "resolve",
                               return_value=(f"refs/artifacts/{TASK}", False)):
            capture(fsm.cmd_approve, TASK)

        self.assertEqual(store.get_task(self.conn, TASK)["state"],
                         spec_audit.STATE)
        after = [r["id"] for r in store.task_steps(self.conn, TASK)
                 if r["action"] == spec_audit.ENTRY_ACTION]
        self.assertEqual(len(after), len(before) + 1)

        spec_path.unlink()
        store.update_task(self.conn, TASK, state="escalated",
                          escalated_from=spec_audit.STATE)
        with mock.patch.object(artifact_source, "resolve",
                               return_value=(f"refs/artifacts/{TASK}", False)):
            capture(fsm.cmd_approve, TASK)
        self.assertEqual(store.get_task(self.conn, TASK)["state"], "escalated")
        self.assertEqual(store.get_task(self.conn, TASK)["escalated_from"], spec_audit.STATE)
        self.assertEqual([r["id"] for r in store.task_steps(self.conn, TASK)
                          if r["action"] == spec_audit.ENTRY_ACTION], after)


    def test_ac1_spec_snapshot_identity(self):
        """Проверенный SPEC сохраняет свою версию во всех трёх входах аудита.

        Группа: долгоживущий
        Связка: выбранный диск/ссылка — команда FSM — настоящий Git blob
        — журнал. Формы строк и гонка бюджета проверяются независимо;
        недоступный выбранный источник не заменяется доступной копией.
        Ловит мутацию: нормализация CRLF/CR или добавление последнего LF
        меняет SHA записи; перечитывание после проверки записывает SHA
        либо бюджетный сигнал новой версии, отказ чтения разрешает вход.
        """
        import os
        import signal
        import subprocess
        from pathlib import Path
        from unittest import mock
        from orchestrator import artifact_source, runner, workspace
        from tests.sandbox import (RealGitSandbox, network_guarded_real_run,
                                   _REAL_POPEN)

        processes = []

        def popen(*args, **kwargs):
            kwargs["start_new_session"] = True
            proc = _REAL_POPEN(*args, **kwargs)
            processes.append(proc)
            return proc

        def real_run(cmd, *args, **kwargs):
            kwargs["timeout"] = 8
            start = len(processes)
            try:
                return network_guarded_real_run(cmd, *args, **kwargs)
            except subprocess.TimeoutExpired:
                for proc in processes[start:]:
                    try:
                        os.killpg(proc.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                raise

        with mock.patch.object(subprocess, "Popen", popen), \
                mock.patch.object(subprocess, "run", real_run), \
                mock.patch.object(runner, "step_role", return_value="analyst"):
            sb = RealGitSandbox()
            try:
                sb.setUp()
                sb.use_role_map()
                sb.add_synced_origin()
                conn = store.db()
                branch = f"task/{TASK.lower()}-snapshot"
                store.insert_task(conn, TASK, "Снимок", "spec_gate", branch,
                                  config.DEFAULT_TARGET, 25.0)
                wt, error = workspace.ensure(TASK, branch)
                self.assertIsNone(error)
                ref = f"refs/artifacts/{TASK}"
                rel = (Path("tasks") / TASK / "SPEC.md").as_posix()
                tz_rel = (Path("tasks") / TASK / "TZ.md").as_posix()
                disk = sb.root / "tasks" / TASK / "SPEC.md"
                disk.parent.mkdir(parents=True, exist_ok=True)
                (disk.parent / "TZ.md").write_text("ТЗ снимка.\n", encoding="utf-8")
                payload = sb.root / ".artel" / "blob-input"
                index = sb.root / ".artel" / "fixture-index"
                threshold = config.SPEC_AUDIT_BUDGET_SIGNAL_USD
                # Фиксированные 25/85 из AC остаются по разные стороны
                # сигнала даже после штатного изменения порога Оператором.
                low = 25 if threshold > 25 else threshold / 2
                high = max(85, threshold + 1)

                def spec(amount):
                    return (f"---\ntask: {TASK}\ntype: spec\nauthor_role: analyst\n"
                            "status: ready\nschema_version: 5\nzones: app/core.py\n"
                            f"budget_usd: {amount:g}\n---\n# SPEC: Точный снимок\n"
                            "\n## Контекст\nТочный снимок.\n"
                            "\n## Требования\n1. Сохранить снимок.\n"
                            "\n## Критерии приёмки\nAC-1. Снимок сохранён.\n"
                            "\n## Оценка объёма и деление\n"
                            "Один снимок: раздельное сохранение байтов и SHA нарушает его целостность.\n"
                            "\n## Не входит\nДругие изменения.\n").encode()

                def blob(data):
                    payload.write_bytes(data)
                    return sb.git("hash-object", "-w", "--no-filters",
                                  str(payload)).strip()

                def commit(data):
                    sha = blob(data)
                    with mock.patch.dict(os.environ, {"GIT_INDEX_FILE": str(index)}):
                        sb.git("read-tree", "--empty")
                        sb.git("update-index", "--add", "--cacheinfo",
                               f"100644,{sha},{rel}")
                        sb.git("update-index", "--add", "--cacheinfo",
                               "100644,{},{}".format(blob(b"TZ fixture\n"), tz_rel))
                        tree = sb.git("write-tree").strip()
                    revision = sb.git("commit-tree", tree, "-m", "Снимок фикстуры").strip()
                    sb.git("update-ref", ref, revision)
                    return revision, sha

                def prepare(command, data, foreign, other):
                    revision, sha = commit(data if foreign else other)
                    disk.write_bytes(other if foreign else data)
                    store.update_task(conn, TASK, state=command,
                                      escalated_from="spec_audit" if command == "escalated" else None)
                    store.record_fixation(conn, TASK)
                    return revision, sha if foreign else blob(data)

                commands = [("spec_writing", fsm.cmd_advance),
                            ("escalated", fsm.cmd_approve),
                            ("spec_gate", fsm.cmd_spec_audit)]
                forms = [("LF", b"\n", True), ("CRLF", b"\r\n", True),
                         ("CR", b"\r", True), ("без конца", b"\n", False)]
                for state, command in commands:
                    for foreign in (True, False):
                        for label, separator, final in forms:
                            with self.subTest(command=state, source=foreign, form=label):
                                data = spec(low).replace(b"\n", separator)
                                if not final:
                                    data = data[:-len(separator)]
                                # Диск CR и ссылка CRLF имеют одинаковый текст,
                                # но разные исходные blob: сравнения текстов мало.
                                other = spec(low).replace(b"\n", b"\r\n") if not foreign and label == "CR" else spec(high)
                                revision, expected = prepare(state, data, foreign, other)
                                self.assertNotEqual(expected, revision)
                                before = sum(r["action"] == spec_audit.ENTRY_ACTION
                                             for r in store.task_steps(conn, TASK))
                                with mock.patch.object(artifact_source, "resolve",
                                                       return_value=(ref, foreign)):
                                    output = capture(command, TASK)
                                self.assertEqual(store.get_task(conn, TASK)["state"],
                                                 "spec_audit", output)
                                self.assertEqual(sum(r["action"] == spec_audit.ENTRY_ACTION
                                                     for r in store.task_steps(conn, TASK)), before + 1)
                                recorded = spec_audit.entry(conn, TASK)
                                self.assertIsNotNone(recorded)
                                self.assertEqual(recorded["sha"], expected, output)
                                self.assertEqual(recorded["signals"], "нет")
                                self.assertFalse(recorded["full"])

                # Обе стороны порога: исключает всегда краткий разбор
                # и пересчёт сигналов по версии B при сохранённом SHA A.
                for state, command in commands:
                    for foreign in (True, False):
                        for a_budget, b_budget in ((low, high), (high, low)):
                            with self.subTest(race=state, source=foreign, budget=a_budget):
                                data = spec(a_budget).replace(b"\n", b"\r\n")
                                replacement = spec(b_budget)
                                _, expected = prepare(state, data, foreign, spec(b_budget))
                                original_set_state = store.set_state
                                switched = []

                                def switch(conn_arg, task_arg, new_state, actor, **kwargs):
                                    result = original_set_state(conn_arg, task_arg, new_state, actor, **kwargs)
                                    if task_arg == TASK and new_state == "spec_audit" and not switched:
                                        if foreign:
                                            commit(replacement)
                                        else:
                                            disk.write_bytes(replacement)
                                        switched.append(True)
                                    return result

                                with mock.patch.object(artifact_source, "resolve", return_value=(ref, foreign)), \
                                        mock.patch.object(store, "set_state", side_effect=switch):
                                    output = capture(command, TASK)
                                self.assertTrue(switched, output)
                                self.assertEqual(store.get_task(conn, TASK)["state"], "spec_audit", output)
                                recorded = spec_audit.entry(conn, TASK)
                                self.assertIsNotNone(recorded)
                                self.assertEqual(recorded["sha"], expected)
                                self.assertEqual(recorded["full"], a_budget == high)
                                if a_budget == high:
                                    self.assertIn(f"budget_usd {high:g}", recorded["signals"])
                                else:
                                    self.assertEqual(recorded["signals"], "нет")

                for state, command in commands:
                    for foreign in (True, False):
                        with self.subTest(unreadable=state, source=foreign):
                            _, expected = prepare(state, spec(low).replace(b"\n", b"\r\n"),
                                                  foreign, spec(high))
                            before_row = dict(store.get_task(conn, TASK))
                            before_ref = sb.git("rev-parse", ref)
                            before_entries = [r["id"] for r in store.task_steps(conn, TASK)
                                              if r["action"] == spec_audit.ENTRY_ACTION]
                            opened = Path.open
                            blocked = []

                            def deny_open(path, *args, **kwargs):
                                mode = args[0] if args else kwargs.get("mode", "r")
                                if path == disk and "r" in mode:
                                    blocked.append("disk")
                                    raise OSError("выбранный SPEC недоступен")
                                return opened(path, *args, **kwargs)

                            def deny_content(cmd, *args, **kwargs):
                                words = [str(part) for part in cmd]
                                data = kwargs.get("input", b"")
                                data = data.decode() if isinstance(data, bytes) else str(data)
                                content_read = ("show" in words and any(rel in word for word in words)) or (
                                    "cat-file" in words and (rel in data or expected in data or
                                                            any(rel in word or word == expected for word in words)))
                                if content_read:
                                    blocked.append("git")
                                    empty = "" if kwargs.get("text") or kwargs.get("encoding") else b""
                                    return subprocess.CompletedProcess(cmd, 1, empty, empty)
                                return real_run(cmd, *args, **kwargs)

                            with mock.patch.object(artifact_source, "resolve", return_value=(ref, foreign)), \
                                    mock.patch.object(subprocess, "run", side_effect=deny_content if foreign else real_run), \
                                    mock.patch.object(Path, "open", deny_open if not foreign else opened):
                                output = capture(command, TASK)
                            self.assertTrue(blocked, output)
                            self.assertEqual(dict(store.get_task(conn, TASK)), before_row, output)
                            self.assertEqual(sb.git("rev-parse", ref), before_ref)
                            self.assertEqual([r["id"] for r in store.task_steps(conn, TASK)
                                              if r["action"] == spec_audit.ENTRY_ACTION], before_entries)
            finally:
                sb.doCleanups()


    def test_ac2_spec_bytes_survive_document_cycle(self):
        """Байты SPEC переживают выкладку, соседнюю правку и проверку вердикта.

        Группа: долгоживущий
        Связка: настоящий Git — выкладка и её резерв — baseline — сбор
        двух копий — автокоммит — advance с обычной/резервной привязкой.
        Сосед TZ хранится с LF: политика прочих документов не проверяется.
        Ловит мутацию: нормализация SPEC меняет blob при выкладке или
        автокоммите, принимает старый LF-вердикт для CRLF, затирает новую
        голову нетронутым baseline либо теряет настоящую LF-правку роли;
        ошибочный выбор копии меняет blob и наличие события конфликта.
        """
        import os
        import signal
        import subprocess
        from pathlib import Path
        from unittest import mock
        from orchestrator import checkpoint, runner, workspace
        from tests.sandbox import (RealGitSandbox, network_guarded_real_run,
                                   _REAL_POPEN)

        processes = []

        def popen(*args, **kwargs):
            kwargs["start_new_session"] = True
            proc = _REAL_POPEN(*args, **kwargs)
            processes.append(proc)
            return proc

        def real_run(cmd, *args, **kwargs):
            kwargs["timeout"] = 8
            start = len(processes)
            try:
                return network_guarded_real_run(cmd, *args, **kwargs)
            except subprocess.TimeoutExpired:
                for proc in processes[start:]:
                    try:
                        os.killpg(proc.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                raise

        with mock.patch.object(subprocess, "Popen", popen), \
                mock.patch.object(subprocess, "run", real_run):
            sb = RealGitSandbox()
            try:
                sb.setUp()
                sb.use_role_map()
                sb.add_synced_origin()
                conn = store.db()
                branch = f"task/{TASK.lower()}-cycle"
                store.insert_task(conn, TASK, "Цикл документов", "spec_audit", branch,
                                  config.DEFAULT_TARGET, 25.0)
                wt, error = workspace.ensure(TASK, branch)
                self.assertIsNone(error)
                ref = f"refs/artifacts/{TASK}"
                root_rel = Path("tasks") / TASK
                rel = (root_rel / "SPEC.md").as_posix()
                audit_rel = (root_rel / "SPEC-AUDIT.md").as_posix()
                neighbor_rel = (root_rel / "TZ.md").as_posix()
                docs = sb.root / ".artel" / "projects" / config.DEFAULT_TARGET / "tasks" / TASK
                payload = sb.root / ".artel" / "blob-input"
                index = sb.root / ".artel" / "fixture-index"
                lf = (f"---\ntask: {TASK}\ntype: spec\nauthor_role: analyst\n"
                      "status: ready\nschema_version: 5\nzones: app/core.py\n"
                      "budget_usd: 25\n---\n# SPEC: Точный снимок\n"
                      "\n## Контекст\nТочный снимок.\n"
                      "\n## Требования\n1. Сохранить снимок.\n"
                      "\n## Критерии приёмки\nAC-1. Снимок сохранён.\n"
                      "\n## Не входит\nДругие изменения.\n").encode()
                crlf = lf.replace(b"\n", b"\r\n")
                changed = crlf.replace("Точный снимок".encode(), "Новая редакция".encode())
                neighbor = "Контрольный сосед с LF.\n".encode()

                def blob(data):
                    payload.write_bytes(data)
                    return sb.git("hash-object", "-w", "--no-filters", str(payload)).strip()

                def head():
                    return sb.git("rev-parse", ref).strip()

                def at(name):
                    return sb.git("rev-parse", f"{ref}:{name}").strip()

                def commit(data, parent):
                    with mock.patch.dict(os.environ, {"GIT_INDEX_FILE": str(index)}):
                        sb.git("read-tree", parent if parent else "--empty")
                        for name, content in ((rel, data), (neighbor_rel, neighbor)):
                            sb.git("update-index", "--add", "--cacheinfo",
                                   f"100644,{blob(content)},{name}")
                        tree = sb.git("write-tree").strip()
                    args = ["commit-tree", tree, "-m", "Версия документов фикстуры"]
                    if parent:
                        args += ["-p", parent]
                    revision = sb.git(*args).strip()
                    sb.git("update-ref", ref, revision)
                    store.record_fixation(conn, TASK)
                    return revision

                def fresh_visit(data):
                    for alert in store.open_alerts(conn):
                        if alert["target"] == TASK:
                            store.ack_alert(conn, alert["id"], "test", "Независимый следующий визит")
                    revision = commit(data, None)
                    store.update_task(conn, TASK, state="spec_audit", materialized_artifact_sha=None)
                    store.journal(conn, TASK, "fsm", "state -> spec_audit", "Визит фикстуры")
                    store.journal(conn, TASK, "fsm", spec_audit.ENTRY_ACTION,
                                  f"SPEC.md {blob(data)} — сигналы: нет; разбор: краткий")
                    return revision

                def verdict(sha):
                    sections = ("ТЗ и SPEC", "Факты против кода", "Проверяемость критериев",
                                "Зоны", "Матрица неослабления", "Пути обхода гейтов", "Вердикт")
                    matrix = (
                        "| Что меняется | Какое свойство сейчас держит (тест, гейт, лимит, "
                        "проверка — файл:строка) | Остаётся ли свойство после изменения | Чем "
                        "покрыто после (тест файл:строка) или «не покрыто» | Решение |\n"
                        "|---|---|---|---|---|\n"
                        "| Фикстура | Фикстура | Да | Фикстура | Фикстура |\n")
                    body = "".join(f"## {name}\n\n{matrix if name == 'Матрица неослабления' else 'Отклонений нет.'}\n\n"
                                   for name in sections)
                    return (f"---\ntask: {TASK}\ntype: spec_audit\nauthor_role: spec_auditor\n"
                            f"status: ready\nverdict: pass\nsignals: нет\nspec_sha: {sha}\n---\n"
                            f"# SPEC-AUDIT: проверка снимка\n\n{body}").encode()

                def missing_batch(cmd, *args, **kwargs):
                    words = [str(part) for part in cmd]
                    if "cat-file" in words and "--batch" in words:
                        blocked.append("batch")
                        empty = "" if kwargs.get("text") or kwargs.get("encoding") else b""
                        return subprocess.CompletedProcess(cmd, 1, empty, empty)
                    return real_run(cmd, *args, **kwargs)

                # Все формы через основной и резервный пути. Отдельные
                # subTest дают увидеть каждый дефект даже на красной базе.
                for label, data in (("LF", lf), ("CRLF", crlf),
                                    ("CR", lf.replace(b"\n", b"\r")),
                                    ("без конца", lf[:-1])):
                    for fallback in (False, True):
                        with self.subTest(materialize=label, fallback=fallback):
                            original = fresh_visit(data)
                            expected = at(rel)
                            self.assertEqual(expected, blob(data))
                            self.assertNotEqual(expected, original)
                            blocked = []
                            with mock.patch.object(subprocess, "run", side_effect=missing_batch if fallback else real_run):
                                runner.role_cwd(conn, TASK, config.DEFAULT_TARGET, role="spec_auditor")
                            if fallback:
                                self.assertTrue(blocked)
                            self.assertEqual((docs / "SPEC.md").read_bytes(), data)
                            self.assertEqual((docs / "TZ.md").read_bytes(), neighbor)
                            checkpoint.commit_step_artifacts(conn, TASK, "spec_auditor")
                            self.assertEqual(head(), original)
                            runner.role_cwd(conn, TASK, config.DEFAULT_TARGET, role="spec_auditor")
                            audit = verdict(expected)
                            (docs / "SPEC-AUDIT.md").write_bytes(audit)
                            checkpoint.commit_step_artifacts(conn, TASK, "spec_auditor")
                            self.assertNotEqual(head(), original)
                            self.assertEqual(at(rel), expected)
                            self.assertEqual(at(neighbor_rel), blob(neighbor))
                            self.assertEqual(at(audit_rel), blob(audit))

                for edit in (False, True):
                    with self.subTest(verdict_after_crlf_edit=edit):
                        fresh_visit(crlf)
                        old_sha = at(rel)
                        runner.role_cwd(conn, TASK, config.DEFAULT_TARGET, role="spec_auditor")
                        if edit:
                            # Именно байтовая правка без изменения строк.
                            (docs / "SPEC.md").write_bytes(lf)
                        (docs / "SPEC-AUDIT.md").write_bytes(verdict(old_sha))
                        checkpoint.commit_step_artifacts(conn, TASK, "spec_auditor")
                        self.assertEqual(at(rel), blob(lf if edit else crlf))
                        before = head()
                        accepted = [r["id"] for r in store.task_steps(conn, TASK)
                                    if r["action"] == spec_audit.VERDICT_ACTION]
                        output = capture(fsm.cmd_advance, TASK)
                        self.assertEqual(store.get_task(conn, TASK)["state"],
                                         "spec_audit" if edit else "spec_gate", output)
                        if edit:
                            self.assertIn(old_sha, output)
                            self.assertIn(blob(lf), output)
                            self.assertEqual(head(), before)
                            self.assertEqual([r["id"] for r in store.task_steps(conn, TASK)
                                              if r["action"] == spec_audit.VERDICT_ACTION], accepted)
                        else:
                            self.assertEqual(spec_audit.last_verdict(conn, TASK), "pass")

                for content_available in (True, False):
                    with self.subTest(binding_fallback=content_available):
                        fresh_visit(lf)
                        entry_sha = at(rel)
                        runner.role_cwd(conn, TASK, config.DEFAULT_TARGET, role="spec_auditor")
                        (docs / "SPEC.md").write_bytes(crlf)
                        (docs / "SPEC-AUDIT.md").write_bytes(verdict(entry_sha))
                        checkpoint.commit_step_artifacts(conn, TASK, "spec_auditor")
                        current_sha = at(rel)
                        self.assertEqual(current_sha, blob(crlf))
                        before = head()
                        before_row = dict(store.get_task(conn, TASK))
                        accepted = [r["id"] for r in store.task_steps(conn, TASK)
                                    if r["action"] == spec_audit.VERDICT_ACTION]
                        denied = []

                        def missing_identity(cmd, *args, **kwargs):
                            words = [str(part) for part in cmd]
                            data = kwargs.get("input", b"")
                            data = data.decode() if isinstance(data, bytes) else str(data)
                            identity = "rev-parse" in words and any(word.endswith(":" + rel) for word in words)
                            content = ("show" in words and any(word.endswith(":" + rel) for word in words)) or (
                                "cat-file" in words and (rel in data or current_sha in data or
                                                        any(word.endswith(":" + rel) or word == current_sha for word in words)))
                            if identity or (content and not content_available):
                                denied.append("identity" if identity else "content")
                                empty = "" if kwargs.get("text") or kwargs.get("encoding") else b""
                                return subprocess.CompletedProcess(cmd, 1, empty, empty)
                            return real_run(cmd, *args, **kwargs)

                        with mock.patch.object(subprocess, "run", side_effect=missing_identity):
                            output = capture(fsm.cmd_advance, TASK)
                        self.assertIn("identity", denied)
                        if not content_available:
                            self.assertIn("content", denied)
                        self.assertEqual(dict(store.get_task(conn, TASK)), before_row, output)
                        self.assertEqual(head(), before)
                        self.assertEqual([r["id"] for r in store.task_steps(conn, TASK)
                                          if r["action"] == spec_audit.VERDICT_ACTION], accepted)
                        self.assertIn(entry_sha, output)
                        if content_available:
                            self.assertTrue(current_sha in output or "не прочитан" in output, output)
                        else:
                            self.assertIn("не прочитан", output)

                # Дочерняя зарегистрированная C: изменения слов и только
                # переводов строк. Собственная LF-правка роли — отдельная пара.
                for label, baseline, newer, own, conflict in (
                        ("новые слова", crlf, changed, crlf, True),
                        ("своя LF-правка", crlf, changed, lf, False),
                        ("только новые CRLF", lf, crlf, lf, True)):
                    with self.subTest(new_head=label):
                        a = fresh_visit(baseline)
                        runner.role_cwd(conn, TASK, config.DEFAULT_TARGET, role="spec_auditor")
                        # Независимый сценарий baseline задаёт исходный диск
                        # явно; потерю байтов самой выкладки проверяет цикл выше.
                        (docs / "SPEC.md").write_bytes(own)
                        c = commit(newer, a)
                        self.assertEqual(store.get_task(conn, TASK)["materialized_artifact_sha"], a)
                        self.assertEqual(store.get_task(conn, TASK)["fixed_sha"], c)
                        before_alerts = {r["id"] for r in store.open_alerts(conn)}
                        audit = verdict(blob(baseline))
                        (docs / "SPEC-AUDIT.md").write_bytes(audit)
                        checkpoint.commit_step_artifacts(conn, TASK, "spec_auditor")
                        self.assertEqual(at(rel), blob(newer if conflict else own))
                        self.assertEqual(at(audit_rel), blob(audit))
                        self.assertEqual(at(neighbor_rel), blob(neighbor))
                        alerts = [r for r in store.open_alerts(conn) if r["id"] not in before_alerts
                                  and r["target"] == TASK and "конфликт артефактов" in r["message"]
                                  and rel in r["message"]]
                        self.assertEqual(len(alerts), 1 if conflict else 0)

                for own_edit in (False, True):
                    with self.subTest(two_copies=own_edit):
                        a = fresh_visit(crlf)
                        # C — действительный дочерний коммит, но текущая
                        # ссылка и baseline возвращаются на A для сбора копий.
                        c = commit(changed, a)
                        expected_c = at(rel)
                        sb.git("update-ref", ref, a)
                        store.record_fixation(conn, TASK)
                        runner.role_cwd(conn, TASK, config.DEFAULT_TARGET, role="spec_auditor")
                        (docs / "SPEC.md").write_bytes(lf if own_edit else crlf)
                        code_doc = wt / root_rel / "SPEC.md"
                        code_doc.parent.mkdir(parents=True, exist_ok=True)
                        code_doc.write_bytes(changed)
                        before_events = {r["id"] for r in store.task_steps(conn, TASK)}
                        checkpoint.commit_step_artifacts(conn, TASK, "spec_auditor")
                        self.assertEqual(at(rel), blob(lf) if own_edit else expected_c)
                        self.assertEqual(at(neighbor_rel), blob(neighbor))
                        events = [r for r in store.task_steps(conn, TASK) if r["id"] not in before_events
                                  and "правлены и в каталоге документов, и в рабочей копии кода" in r["detail"]
                                  and rel in r["detail"]]
                        self.assertEqual(len(events), 1 if own_edit else 0)
            finally:
                sb.doCleanups()


if __name__ == "__main__":
    unittest.main()
