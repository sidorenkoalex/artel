"""Юнит-тесты сверки путей ТЗ с зонами в `orchestrator/catalog.py`
(SPEC 01M2XJKQNFTWHYAY4KBBQ1NVY7, требования 2-4): `_tz_sections`,
`_tz_path_check`, `_tz_path_refusal` и отказ `cmd_new` ДО заведения.

Приёмочная планка задачи закрывает сквозные сценарии AC-2..AC-7; здесь
— разбор разделов ТЗ в формате сегодняшних ТЗ Оператора (образец —
`tasks/01M2XFSE8G3MBRHHQR38H53J1M/TZ.md`): многословная метка «Только
чтение (не менять):» как граница раздела «Зоны:», перенос строки зон,
две причины отказа одним текстом, отсутствие расхода id/строки/ветки.
"""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from orchestrator import catalog, config  # noqa: E402
from scripts import guard  # noqa: E402
from tests.sandbox import InitializedTmpRootTest, resilient_tmp_cleanup  # noqa: E402

EXISTING = ("orchestrator/catalog.py", "orchestrator/fsm.py",
            "orchestrator/zone_lock.py", "scripts/guard.py",
            "templates/SPEC.md", "tests/test_foo.py")


def seed(root: Path) -> None:
    for rel in EXISTING:
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("# фикстура\n", encoding="utf-8")


TZ_REAL_FORMAT = """Источник: копилка.

Требуется:
1. Починить orchestrator/fsm.py и scripts/guard.py.
2. Учесть orchestrator/zone_lock.py.

Зоны: orchestrator/catalog.py, scripts/guard.py,
tests/.
Только чтение (не менять): orchestrator/zone_lock.py (`_covered_by` —
переиспользовать), templates/SPEC.md (формат не меняется).

Не входит: изменение orchestrator/fsm.py.

Рамка: $45.
"""


class TzSectionsTest(unittest.TestCase):

    def test_multiword_label_ends_the_zones_section_without_blank_line(self):
        """«Только чтение (не менять):» сразу за перенесённой строкой
        «Зоны:» (без пустой строки) закрывает раздел зон: тело зон —
        два физических ряда, без текста «Только чтение».

        Ловит мутацию: граница раздела — однословный `_TZ_LABEL_LINE`
        (не `_TZ_ANY_LABEL_LINE`) — раздел «Зоны:» поглотил бы «Только
        чтение…», и защищённый `templates/SPEC.md` оттуда считался бы
        зоной."""
        body, spans = catalog._tz_sections(TZ_REAL_FORMAT, (catalog._TZ_ZONES_LABEL,))

        self.assertIn("tests/.", body)
        self.assertNotIn("Только чтение", body)
        self.assertEqual(len(spans), 1)

    def test_declaring_sections_are_collected_with_the_parenthesised_label(self):
        """Тела «Только чтение (не менять):» и «Не входит:» собираются
        вместе; их диапазоны не пересекаются с телом «Зоны:».

        Ловит мутацию: метка «Только чтение» ищется без хвоста
        `[^:\\n]*` — раздел со скобками не распознан, путь из него
        остался бы неклассифицированным."""
        body, spans = catalog._tz_sections(TZ_REAL_FORMAT,
                                           catalog._TZ_DECLARING_LABELS)

        self.assertIn("orchestrator/zone_lock.py", body)
        self.assertIn("templates/SPEC.md", body)
        self.assertIn("orchestrator/fsm.py", body)
        self.assertEqual(len(spans), 2)


    def test_ac1_plan_route_forms_are_pure(self):
        """Наличие зон и приложений определяет форму независимо от профиля.

        Группа: долгоживущий
        Красен до реализации: модуль plan_route ещё отсутствует — падает проверка его наличия.
        Ловит мутацию: пустые списки дают appendix_only, смешанная форма
        даёт direct или общая зона исчезает из классификации; результат
        и неизменность входов проверяются для всех профилей и доступностей.
        """
        import importlib.util
        assert importlib.util.find_spec("orchestrator.plan_route") is not None, "модуля ещё нет"
        from orchestrator import plan_route, repo_context, store
        import builtins
        import io
        import os
        import sqlite3
        import subprocess
        from contextlib import ExitStack
        from copy import deepcopy

        assert hasattr(plan_route, "evaluate"), "функции ещё нет"
        cases = [
            (["orchestrator/catalog.py"], [], "direct"),
            (["orchestrator/catalog.py"], ["правка"], "mixed"),
            ([], ["правка"], "appendix_only"),
            ([], [], "unspecified"),
            (["orchestrator/config.py"], [], "direct"),
            (["orchestrator/config.py"], ["правка"], "mixed"),
        ]
        with ExitStack() as stack:
            for owner, name in [(builtins, "open"), (io, "open"), (os, "open"),
                                (sqlite3, "connect"), (store, "db"),
                                (subprocess, "Popen"), (os, "system"),
                                (repo_context, "resolve")]:
                stack.enter_context(mock.patch.object(
                    owner, name, side_effect=AssertionError("чистая проверка обратилась к ресурсу")))
            for zones, appendices, form in cases:
                for target in ["artel", "external-demo"]:
                    for canary in [False, True]:
                        for available in [False, True]:
                            with self.subTest(zones=zones, appendices=appendices,
                                              target=target, canary=canary, available=available):
                                profile = {"target": target, "canary": canary}
                                before = deepcopy((zones, appendices, profile))
                                result = plan_route.evaluate(zones, appendices, profile, available)
                                assert isinstance(result, dict)
                                assert result["form"] == form
                                assert "refusal" in result
                                assert (zones, appendices, profile) == before

    def test_ac2_plan_route_refusal_matrix(self):
        """Отказ относится только к обычной неподдерживаемой форме приложения.

        Группа: долгоживущий
        Красен до реализации: модуль plan_route ещё отсутствует — падает проверка его наличия.
        Ловит мутацию: отказ смешанной или учебной задаче, игнорирование
        доступности либо имени внешнего проекта меняет матрицу; пропуск
        объяснения или совет фиктивной зоны меняет проверяемый текст.
        """
        import importlib.util
        assert importlib.util.find_spec("orchestrator.plan_route") is not None, "модуля ещё нет"
        from orchestrator import plan_route
        import re

        assert hasattr(plan_route, "evaluate"), "функции ещё нет"
        for zones, appendices, form in [
            (["orchestrator/catalog.py"], [], "direct"),
            (["orchestrator/catalog.py"], ["правка"], "mixed"),
            ([], ["правка"], "appendix_only"),
            ([], [], "unspecified"),
        ]:
            for target in ["artel", "external-demo"]:
                for canary in [False, True]:
                    for available in [False, True]:
                        with self.subTest(form=form, target=target,
                                          canary=canary, available=available):
                            result = plan_route.evaluate(
                                zones, appendices, {"target": target, "canary": canary}, available)
                            refusal = result["refusal"]
                            if form == "appendix_only" and not canary and not available:
                                assert isinstance(refusal, str) and refusal.strip()
                                text = refusal.lower()
                                assert "только приложением" in text
                                assert "маршрут" in text
                                assert re.search(r"не поддерж|неподдерж|нет поддержки|недоступ|не доступ|не подготов", text)
                                assert re.search(r"задача\s+не\s+(?:заведена|создана)", text)
                                assert "фиктивн" in text and "прям" in text and "зон" in text
                                assert re.search(
                                    r"(?:нельзя|запрещ|не следует|не добавля|не допуска|недопуст)[^.\n]*фиктив|"
                                    r"фиктив[^.\n]*(?:нельзя|запрещ|недопуст)", text)
                            else:
                                assert refusal is None

    def test_ac3_plan_route_input_preserves_sections_and_paths(self):
        """Разделы разбираются без потери порядка тел и продолжений зон.

        Группа: долгоживущий
        Красен до реализации: plan_route_input ещё отсутствует — падает проверка её наличия.
        Ловит мутацию: склейка или перестановка приложений, чтение лишь
        первого тела, поглощение следующей метки либо потеря продолжения
        зон изменяет полный ожидаемый кортеж новой поверхности.
        """
        assert hasattr(catalog, "plan_route_input"), "функции ещё нет"
        import builtins
        import io
        import os
        import sqlite3
        import subprocess
        from contextlib import ExitStack
        from orchestrator import repo_context, store

        cases = [
            ("Приложением: первый текст\n\nПриложением: второй текст\n",
             ([], ["первый текст", "второй текст"])),
            ("Приложением: второй текст\n\nПриложением: первый текст\n",
             ([], ["второй текст", "первый текст"])),
            ("Зоны: orchestrator/plan_route.py, orchestrator/catalog.py\nПриложением: правка\n",
             (["orchestrator/catalog.py", "orchestrator/plan_route.py"], ["правка"])),
            ("Зоны: orchestrator/catalog.py,\norchestrator/plan_route.py\nПриложением: правка\n",
             (["orchestrator/catalog.py", "orchestrator/plan_route.py"], ["правка"])),
            ("Зоны: orchestrator/catalog.py\n\nЗоны: orchestrator/plan_route.py\nПриложением: правка\n",
             (["orchestrator/catalog.py", "orchestrator/plan_route.py"], ["правка"])),
            ("Зоны: orchestrator/\nplan_\nroute.py, orchestrator/catalog.py\n"
             "Только чтение (не менять): справка\nПриложением: правка\n",
             (["orchestrator/catalog.py", "orchestrator/plan_route.py"], ["правка"])),
            ("Зоны: src/long-\nname.py, src/long-name.py\n", (["src/long-name.py"], [])),
            ("Зоны: orchestrator/config.py\n", (["orchestrator/config.py"], [])),
            ("Зоны: orchestrator/config.py, orchestrator/config.py\nПриложением: правка\n",
             (["orchestrator/config.py"], ["правка"])),
            ("Только чтение: справка\n", ([], [])),
            ("Только чтение (не менять): справка\n", ([], [])),
            ("Не входит: правка\n", ([], [])),
            ("Приложением:\nТолько чтение: справка\n", ([], [])),
            ("Приложением:  \t\nТолько чтение (не менять): справка\n", ([], [])),
            ("Приложением:\nНе входит: правка\n", ([], [])),
            ("В прозе Приложением: это не раздел.\n", ([], [])),
            ("В прозе Зоны: orchestrator/catalog.py\n", ([], [])),
            ("Старое ТЗ без разделов.\n", ([], [])),
            ("", ([], [])),
            ("Приложением:", ([], [])),
            ("Приложением:  \t\n  \t", ([], [])),
            ("Приложением: \n\nПриложением:  второй текст  \n", ([], ["второй текст"])),
            ("Приложением:  первая строка\nвторая строка  \n"
             "Только чтение (не менять): справка\n", ([], ["первая строка\nвторая строка"])),
        ]
        with ExitStack() as stack:
            for owner, name in [(builtins, "open"), (io, "open"), (os, "open"),
                                (sqlite3, "connect"), (store, "db"),
                                (subprocess, "Popen"), (os, "system"),
                                (repo_context, "resolve")]:
                stack.enter_context(mock.patch.object(
                    owner, name, side_effect=AssertionError("разбор обратилась к ресурсу")))
            for raw, expected in cases:
                with self.subTest(raw=raw):
                    before = raw
                    assert catalog.plan_route_input(raw) == expected
                    assert raw == before

    def test_ac4_new_refuses_appendix_before_id_and_changes(self):
        """Связка new — решение — БД и git отказывает до расхода ID.

        Группа: долгоживущий
        Красен до реализации: plan_route_input ещё отсутствует — падает проверка её наличия.
        Единственный сценарий отказа использует временную БД, клон и
        локальный origin; снимок всех ссылок включает ссылки документов.
        Ловит мутацию: отсутствие подключения разрешает создание, а
        поздний отказ расходует ID либо меняет БД или ссылки клона/origin.
        """
        assert hasattr(catalog, "plan_route_input"), "функции ещё нет"
        import importlib.util
        assert importlib.util.find_spec("orchestrator.plan_route") is not None, "модуля ещё нет"
        from orchestrator import plan_route, store, idgen, runner
        from tests.sandbox import RealGitSandbox

        assert hasattr(plan_route, "evaluate"), "функции ещё нет"
        sandbox = RealGitSandbox()
        self.addCleanup(sandbox.doCleanups)
        sandbox.setUp()
        sandbox.use_role_map()
        origin = sandbox.add_synced_origin()
        raw = "Приложением: изменение регламента.\n"  # без зон: единственный отказной сценарий
        profile = {"target": config.DEFAULT_TARGET, "canary": False}
        zones, appendices = catalog.plan_route_input(raw)
        refusal = plan_route.evaluate(zones, appendices, profile, False)["refusal"]
        assert isinstance(refusal, str) and refusal
        conn = store.db()
        before_db = tuple(conn.iterdump())
        before_refs = sandbox.git("for-each-ref", "--format=%(refname) %(objectname)")
        before_origin = sandbox.git("-C", str(origin), "for-each-ref", "--format=%(refname) %(objectname)")
        with mock.patch.object(idgen, "new_task_id", wraps=idgen.new_task_id) as new_id, \
                mock.patch.object(runner, "cmd_run", side_effect=AssertionError("запуск роли")) as run_role:
            with self.assertRaises(SystemExit) as caught:
                catalog.cmd_new("Отказ приложения", "fixture.txt", tz_text=raw)
            assert caught.exception.code == refusal
            new_id.assert_not_called()
            run_role.assert_not_called()
        assert tuple(conn.iterdump()) == before_db
        assert sandbox.git("for-each-ref", "--format=%(refname) %(objectname)") == before_refs
        assert sandbox.git("-C", str(origin), "for-each-ref", "--format=%(refname) %(objectname)") == before_origin

    def test_ac5_new_creates_mixed_task_with_common_zone(self):
        """Связка new — форма mixed — БД и клон сохраняет общую прямую зону.

        Группа: долгоживущий
        Красен до реализации: plan_route_input ещё отсутствует — падает проверка её наличия.
        Ловит мутацию: фильтрация общих зон перед решением либо отказ
        любому приложению мешает созданию строки и ветки смешанной задачи.
        """
        assert hasattr(catalog, "plan_route_input"), "функции ещё нет"
        import importlib.util
        assert importlib.util.find_spec("orchestrator.plan_route") is not None, "модуля ещё нет"
        from orchestrator import plan_route, store, runner
        from tests.sandbox import RealGitSandbox

        assert hasattr(plan_route, "evaluate"), "функции ещё нет"
        sandbox = RealGitSandbox()
        self.addCleanup(sandbox.doCleanups)
        sandbox.setUp()
        sandbox.use_role_map()
        path = sandbox.root / "orchestrator" / "config.py"
        path.parent.mkdir()
        path.write_text("VALUE = 1\n", encoding="utf-8")
        sandbox.git("add", "orchestrator/config.py")
        sandbox.git("commit", "-qm", "fixture")
        sandbox.add_synced_origin()
        raw = "Зоны: orchestrator/config.py\nПриложением: изменение регламента.\n"
        # Единственная прямая зона — общая; блокировки не определяют форму.
        zones, appendices = catalog.plan_route_input(raw)
        assert (zones, appendices) == (["orchestrator/config.py"], ["изменение регламента."])
        decision = plan_route.evaluate(
            zones, appendices, {"target": config.DEFAULT_TARGET, "canary": False}, False)
        assert decision == {"form": "mixed", "refusal": None}
        with mock.patch.object(runner, "cmd_run", side_effect=AssertionError("запуск роли")) as run_role:
            task_id = catalog.cmd_new("Смешанная форма", "fixture.txt", tz_text=raw)
            run_role.assert_not_called()
        row = store.get_task(store.db(), task_id)
        assert row["title"] == "Смешанная форма"
        assert row["target"] == config.DEFAULT_TARGET
        assert sandbox.git("show-ref", "--verify", "refs/heads/" + row["branch"]).strip()
        assert sandbox.git("show-ref", "--verify", "refs/artifacts/" + task_id).strip()



class TzPathCheckTest(unittest.TestCase):

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(resilient_tmp_cleanup, tmp)
        self.root = Path(tmp.name)
        seed(self.root)
        patcher = mock.patch.object(config, "ROOT", self.root)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_real_format_tz_is_fully_classified(self):
        """ТЗ в формате Оператора: `orchestrator/fsm.py` — в «Не входит»,
        `orchestrator/zone_lock.py`/`templates/SPEC.md` — в «Только
        чтение», `scripts/guard.py` — в «Зоны:», защищённых зон нет.

        Ловит мутацию: классифицирующие разделы вычитаются из
        проверяемого текста не все (или защищённость сверяется по всему
        ТЗ, а не по «Зоны:») — `_tz_path_check` вернул бы непустой
        список."""
        self.assertEqual(catalog._tz_path_check(TZ_REAL_FORMAT), ([], []))

    def test_unclassified_and_protected_are_reported_together(self):
        """Путь в «Требуется» вне зон и защищённый путь в «Зоны:» — обе
        причины в одном тексте `_tz_path_refusal`, каждая со своим
        адресом.

        Ловит мутацию: отказ возвращает первую найденную причину —
        Оператор чинил бы ТЗ в два захода."""
        tz = ("Требуется:\n1. Починить orchestrator/fsm.py.\n\n"
              "Зоны: orchestrator/catalog.py, templates/SPEC.md.\n")

        text = catalog._tz_path_refusal("TZ.md", tz)

        self.assertIn("orchestrator/fsm.py", text)
        self.assertIn(guard.UNCLASSIFIED_PATH_HINT, text)
        self.assertIn("templates/SPEC.md", text)
        self.assertIn(guard.PROTECTED_ZONE_REFUSAL, text)

    def test_clean_tz_gives_no_refusal(self):
        """ТЗ без нарушений — `None`.

        Ловит мутацию: `_tz_path_refusal` возвращает пустую строку вместо
        `None` — `cmd_new` (`if refusal is not None`) отказал бы пустым
        текстом каждому ТЗ."""
        self.assertIsNone(catalog._tz_path_refusal(
            "TZ.md", "Требуется:\n1. Ничего.\n\nЗоны: tests/.\n"))


class CmdNewRefusesBeforeSideEffectsTest(InitializedTmpRootTest):

    def setUp(self):
        super().setUp()
        seed(self.root)
        self.tz_file = self.root / "TZ.md"

    def test_refusal_happens_before_id_row_and_branch(self):
        """Отказавший `new --tz` не зовёт ни `idgen.new_task_id`, ни
        `_new_task_row`: id не расходуется, строки и ветки нет; текст
        отказа — `SystemExit` с именем файла и подсказкой.

        Ловит мутацию: сверка перенесена ниже по `cmd_new` (например, к
        подсказке калибровки) — `_new_task_row` уже отработал бы."""
        self.tz_file.write_text(
            "Требуется:\n1. Починить orchestrator/fsm.py.\n\n"
            "Зоны: orchestrator/catalog.py.\n", encoding="utf-8")

        with mock.patch.object(catalog, "_new_task_row") as row, \
                mock.patch.object(catalog.idgen, "new_task_id") as new_id, \
                self.assertRaises(SystemExit) as ctx:
            catalog.cmd_new("Фикстура", str(self.tz_file))

        row.assert_not_called()
        new_id.assert_not_called()
        self.assertIn("orchestrator/fsm.py", str(ctx.exception.code))
        self.assertIn(guard.UNCLASSIFIED_PATH_HINT, str(ctx.exception.code))

    def test_classified_tz_reaches_task_creation(self):
        """ТЗ, где тот же путь назван в «Не входит:», доходит до
        `_new_task_row`.

        Ловит мутацию: разбор «Не входит:» не подключён — честное ТЗ
        отказало бы до заведения."""
        self.tz_file.write_text(
            "Требуется:\n1. Учесть orchestrator/fsm.py.\n\n"
            "Зоны: orchestrator/catalog.py.\n\n"
            "Не входит: правка orchestrator/fsm.py.\n", encoding="utf-8")

        with mock.patch.object(catalog, "_new_task_row") as row, \
                mock.patch.object(catalog, "_warn_pin_divergence"):
            self.capture(catalog.cmd_new, "Фикстура", str(self.tz_file))

        row.assert_called_once()


    def test_ac6_new_feasibility_before_id_preserves_creation_and_report(self):
        """Новый mixed проходит проверку один раз и печатает подсказку до выдачи ID.

        Группа: долгоживущий
        Красен до реализации: команда не печатает Исполнимость до ID на явном запросе и сводке.
        Ловит мутацию: вывод после ID, потеря SHA пустого отчёта, bool(report)
        вместо непустой сводки, повторное открытие дерева или включение
        подсказки в журнал меняют stdout, счётчики и запись изолированной БД.
        Связка: cmd_new — проверка дерева — маршрут — ID — БД и документы.
        """
        import io
        import json
        import sqlite3
        import subprocess
        from contextlib import ExitStack, redirect_stdout
        from orchestrator import doctor, idgen, plan_route, runner, store, tz_check, workspace
        from tests.sandbox import SpyRun, strip_dash_c

        a, b = "a" * 40, "b" * 40  # дерево и исполняемый код намеренно различаются.
        task_id = "01J000000000000000000000001"  # один начальный ID в каждой свежей БД.
        sections = "\nЗоны: orchestrator/catalog.py\nПриложением: изменение регламента.\n"
        explicit = {"executor": "analyst", "authority": "unknown", "experience": "required",
                    "tree_sha": a, "proof_pin_sha": a}
        cases = [
            ("Проверить `mod.main`.", explicit, "marks"),
            ("Проверить `mod.main`.", None, "marks"),
            ("Проверить `mod.py:1`.", None, "empty"),
            ("Проверить `mod.py:1`.", {"tree_sha": a, "proof_pin_sha": a}, "empty"),
            ("Проверить поведение.", explicit, "none"),
            ("Проверить поведение.", None, "none"),
        ]
        (self.root / ".git").mkdir(exist_ok=True)
        for strict in [False, True]:
            for first, values, report_kind in cases:
                with self.subTest(strict=strict, first=first, values=values):
                    raw = first + sections
                    if values is not None:
                        raw += "Исполнимость: " + json.dumps(values) + "\n"
                    conn = sqlite3.connect(":memory:")
                    conn.row_factory = sqlite3.Row
                    source = store.db()
                    source.backup(conn)
                    source.close()
                    output, before_id, reports, decisions, tree_reads, blobs = io.StringIO(), [], [], [], [], []
                    spy = SpyRun()
                    real_check, real_route = tz_check.check, plan_route.evaluate

                    def observe_check(*args, **kwargs):
                        report = real_check(*args, **kwargs)
                        reports.append(report)
                        return report

                    def observe_route(*args, **kwargs):
                        decision = real_route(*args, **kwargs)
                        decisions.append(decision.copy())
                        return decision

                    def issue_id():
                        before_id.append(output.getvalue())
                        return task_id

                    def resource(cmd, *args, **kwargs):
                        parts = strip_dash_c(cmd[1:])
                        cwd = Path(cmd[2]) if len(cmd) > 2 and cmd[1] == "-C" else Path(kwargs.get("cwd", self.root))
                        out, code = None, 0
                        if parts and parts[0] == "rev-parse" and parts[-1] in ["HEAD", "HEAD^{commit}"]:
                            out = a if cwd == self.root else b
                        elif parts and parts[0] == "ls-tree" and a in parts:
                            tree_reads.append(tuple(parts))
                            out = "mod.py\0"
                        elif parts and parts[0] == "show" and parts[-1] == a + ":mod.py":
                            out = "STATUS = 1\ndef main():\n    return STATUS\n"
                        elif parts and parts[0] == "hash-object":
                            blobs.append(kwargs.get("input", b""))
                        if out is None:
                            return spy(cmd, *args, **kwargs)
                        if not kwargs.get("text") and not kwargs.get("encoding"):
                            out = out.encode()
                        return subprocess.CompletedProcess(cmd, code, out, "" if isinstance(out, str) else b"")

                    try:
                        with ExitStack() as stack, redirect_stdout(output):
                            stack.enter_context(mock.patch.object(store, "db", return_value=conn))
                            stack.enter_context(mock.patch.object(subprocess, "run", side_effect=resource))
                            stack.enter_context(mock.patch.object(subprocess, "Popen", side_effect=AssertionError("неимитированный процесс")))
                            stack.enter_context(mock.patch.object(doctor, "fetch_origin_main_sha", return_value=("", "имитация")))
                            ensure = stack.enter_context(mock.patch.object(workspace, "ensure", return_value=(self.root / "work", None)))
                            run = stack.enter_context(mock.patch.object(runner, "cmd_run"))
                            check = stack.enter_context(mock.patch.object(tz_check, "check", side_effect=observe_check))
                            route = stack.enter_context(mock.patch.object(plan_route, "evaluate", side_effect=observe_route))
                            new_id = stack.enter_context(mock.patch.object(idgen, "new_task_id", side_effect=issue_id))
                            result = catalog.cmd_new("Проверка исполнимости", "fixture.txt", tz_text=raw, strict_tz=strict)
                        new_id.assert_called_once_with()
                        check.assert_called_once()
                        route.assert_called_once()
                        assert decisions == [{"form": "mixed", "refusal": None}]
                        assert len(tree_reads) == (0 if report_kind == "none" else 1)
                        assert len(reports) == 1
                        report = reports[0]
                        if report_kind == "none":
                            assert report is None
                            summary = ""
                        else:
                            assert report.sha == a
                            assert report.warnings == report.refusals == []
                            assert report.marks == (["общее имя — не проверено: `main`"] if report_kind == "marks" else [])
                            summary = "\n".join(report.lines()) if report_kind == "marks" else ""
                        visible = values is not None or report_kind == "marks"
                        assert len(before_id) == 1
                        if visible:
                            assert "Исполнимость:\n" in before_id[0], "подсказки до выдачи ID ещё нет"
                        else:
                            assert before_id[0] == ""
                        assert hasattr(tz_check, "feasibility_facts"), "функции разбора ещё нет"
                        assert hasattr(tz_check, "feasibility_lines"), "функции подсказки ещё нет"
                        facts = tz_check.feasibility_facts(raw)
                        context = dict(target="artel", canary=False, has_tz=True,
                                       summary_present=bool(summary), strict=strict, refusal=None,
                                       tree_sha=a if report is not None else None,
                                       pin_sha=b, route=decisions[0])
                        lines = tz_check.feasibility_lines(facts, context)
                        expected = (summary + "\n" if summary else "") + ("\n".join(lines) + "\n" if lines else "")
                        assert before_id[0] == expected
                        if visible:
                            assert "Пин исполнения: " + b in before_id[0]
                            assert "Маршрут: mixed" in before_id[0]
                            assert "Совпадение SHA не подтверждает полномочия и полноту D1" in before_id[0]
                            if report is not None:
                                assert any(a in line and "дерев" in line.lower() for line in lines)
                            if values is not None:
                                assert "Доказательство D1 (пин): SHA устарел" in before_id[0]
                                assert "Дерево ТЗ: " + ("не проверено" if report is None else "SHA совпадает") in before_id[0]
                            else:
                                assert "Дерево ТЗ: не проверено" in before_id[0]
                                assert "Доказательство D1 (пин): не проверено" in before_id[0]
                        assert output.getvalue().startswith(expected + "[" + task_id + "]")
                        assert result == task_id
                        row = store.get_task(conn, task_id)
                        assert row["state"] == "spec_writing" and row["target"] == "artel"
                        assert row["branch"].startswith("task/" + task_id.lower() + "-")
                        ensure.assert_called_once_with(task_id, row["branch"])
                        run.assert_not_called()
                        details = [r["detail"] for r in store.task_steps(conn, task_id)
                                   if r["action"] == tz_check.ACTION]
                        assert details == ([summary] if summary else [])
                        assert any(raw in (blob.decode() if isinstance(blob, bytes) else blob) for blob in blobs)
                        assert any("update-ref" in call and any(str(part).endswith(task_id) for part in call)
                                   for call in spy.calls)
                    finally:
                        conn.close()

    def test_ac7_explicit_feasibility_keeps_prior_refusals_and_no_effects(self):
        """Явный запрос не печатается при прежних отказах и не расходует ID.

        Группа: долгоживущий
        Зелёный с рождения: прежние ранние отказы уже не создают задачу, новая строка пока игнорируется.
        Ловит мутацию: подсказка печатается до отказа, форма проверяется раньше
        содержания или выдача ID и запись переносятся выше отказа.
        Связка: cmd_new — прежний отказ — неизменная БД и имитированные записи.
        """
        import io
        import sqlite3
        import subprocess
        from contextlib import ExitStack, redirect_stdout
        from orchestrator import idgen, plan_route, store, tz_check, workspace
        from tests.sandbox import SpyRun

        # Разные основания и их пересечения: путь раньше содержания, содержание раньше формы.
        for raw, strict, kind, expected_checks, expected_routes in [
            ("Зоны: templates/SPEC.md\n", False, "refusal", 0, 0),
            ("Приложением: изменение регламента.\n", False, "empty", 1, 1),
            ("Приложением: изменение регламента.\n", False, "refusal", 1, 0),
            ("Зоны: orchestrator/catalog.py\n", False, "refusal", 1, 0),
            ("Приложением: изменение регламента.\n", True, "warning", 1, 0),
        ]:
            reports = {
                "empty": tz_check.Report(),
                "refusal": tz_check.Report(sha="a" * 40, refusals=["mod.py:12 — за концом файла"]),
                "warning": tz_check.Report(sha="a" * 40, warnings=["вызывающий вне зон"]),
            }
            outcomes = []
            for marker in ["", "Исполнимость: {}\n"]:
                with self.subTest(raw=raw, strict=strict, kind=kind, marker=marker):
                    conn = sqlite3.connect(":memory:")
                    conn.row_factory = sqlite3.Row
                    source = store.db()
                    source.backup(conn)
                    source.close()
                    before = list(conn.iterdump())
                    output = io.StringIO()
                    spy = SpyRun()
                    try:
                        with ExitStack() as stack, redirect_stdout(output):
                            stack.enter_context(mock.patch.object(store, "db", return_value=conn))
                            stack.enter_context(mock.patch.object(subprocess, "run", side_effect=spy))
                            stack.enter_context(mock.patch.object(subprocess, "Popen", side_effect=AssertionError("неимитированный процесс")))
                            new_id = stack.enter_context(mock.patch.object(idgen, "new_task_id"))
                            insert = stack.enter_context(mock.patch.object(store, "insert_task"))
                            ensure = stack.enter_context(mock.patch.object(workspace, "ensure"))
                            check = stack.enter_context(mock.patch.object(tz_check, "check", return_value=reports[kind]))
                            route = stack.enter_context(mock.patch.object(plan_route, "evaluate", wraps=plan_route.evaluate))
                            with self.assertRaises(SystemExit) as refused:
                                catalog.cmd_new("Отказ", "fixture.txt", tz_text=raw + marker, strict_tz=strict)
                        text = str(refused.exception.code)
                        outcomes.append((text, output.getvalue()))
                        assert "Исполнимость" not in text + output.getvalue()
                        assert check.call_count == expected_checks
                        assert route.call_count == expected_routes
                        if expected_checks == 0:
                            assert guard.PROTECTED_ZONE_REFUSAL in text
                        elif kind == "refusal":
                            assert text == "\n".join(reports[kind].lines()) + "\nnew: ссылки ТЗ не сходятся с деревом проекта — задача не заведена"
                        elif kind == "warning":
                            assert text == "\n".join(reports[kind].lines()) + "\nnew: --strict-tz — предупреждения проверки ТЗ отказывают, задача не заведена"
                        else:
                            assert "форма «только приложением»" in text
                        new_id.assert_not_called()
                        insert.assert_not_called()
                        ensure.assert_not_called()
                        assert list(conn.iterdump()) == before
                        assert not any(command in call for call in spy.calls for command in
                                       ["update-ref", "commit-tree", "hash-object", "branch", "worktree"])
                    finally:
                        conn.close()
            assert outcomes[0] == outcomes[1]


if __name__ == "__main__":
    unittest.main()
