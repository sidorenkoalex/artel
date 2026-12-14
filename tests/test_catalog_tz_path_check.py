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


if __name__ == "__main__":
    unittest.main()
