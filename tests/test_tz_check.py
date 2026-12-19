"""Юнит-тесты разбора `orchestrator.tz_check` (SPEC 01M598KY8V2P2GRD5Q67DRAZNA)
на свойства, которых не касается долгоживущий файл задачи: форма ссылки
у URL, пустая строка внутри тела функции, нетекстовый файл по ссылке,
согласование числа в заголовке вывода."""
import unittest

from orchestrator import tz_check


class _FakeTree:
    """Дерево из словаря {путь: байты} — без git."""

    def __init__(self, files: dict):
        self.sha = "a" * 40
        self.blobs = files
        self.files = list(files)
        self.file_set = set(files)
        self.by_name = {}
        for path in files:
            self.by_name.setdefault(path.rsplit("/", 1)[-1], []).append(path)
        self.extensions = {n.rsplit(".", 1)[1] for n in self.by_name if "." in n}

    def blob(self, path: str) -> bytes:
        return self.blobs[path]


class RefGrammarTest(unittest.TestCase):

    def test_url_with_port_is_not_a_ref(self):
        """Адрес с портом и схемой ссылкой `файл:строка` не считается.

        Ловит мутацию: левая граница ссылки допускает начало после `/` —
        `127.0.0.1:8443` из адреса со схемой становится ссылкой на файл
        `127.0.0.1` и уходит в отказ «файла нет»."""
        self.assertEqual(tz_check._refs("см. https://127.0.0.1:8443/a и "
                                        "http://127.0.0.1:80"), [])

    def test_ref_inside_sentence_keeps_range_bounds(self):
        """Диапазон в конце предложения разобран с обеими границами.

        Ловит мутацию: точка конца предложения или дефис диапазона рвут
        разбор — `b` теряется, и граница за концом файла не ловится."""
        [ref] = tz_check._refs("Смотри docs/x.md:12-40.")
        self.assertEqual((ref.path, ref.first, ref.last), ("docs/x.md", 12, 40))


class EnclosingTest(unittest.TestCase):

    def test_blank_line_in_function_body_gives_the_function(self):
        """Пустая строка внутри тела функции берёт отступ следующей строки.

        Ловит мутацию: пустая строка считается строкой уровня модуля
        (отступ 0) — ссылка на неё внутри функции кандидата не даёт."""
        lines = ["def outer():", "    a = 1", "", "    return a", ""]
        self.assertEqual(tz_check._enclosing(lines, 3), "outer")
        self.assertIsNone(tz_check._enclosing(lines, 5))


class NearNameTest(unittest.TestCase):

    def test_binary_file_window_not_checked(self):
        """Нетекстовый файл по ссылке окно «имени рядом» не сверяет.

        Ловит мутацию: окно сверяется и у бинарного файла — имя, которого
        в байтах нет, даёт ложное предупреждение."""
        tree = _FakeTree({"data/blob.bin": b"\x00\x01\n" * 10})
        report = tz_check.Report()
        tz = "См. data/blob.bin:5 `someName`."
        tz_check._check_refs(tree, tz, tz_check._refs(tz), report)
        self.assertEqual((report.refusals, report.warnings), ([], []))


class HeaderTest(unittest.TestCase):

    def test_header_counts_agree_in_number(self):
        """Заголовок согласует число с существительным и несёт sha.

        Ловит мутацию: окончание не зависит от числа («1 отказов»,
        «2 предупреждений»); sha дерева не попадает в заголовок."""
        report = tz_check.Report(sha="b" * 40, refusals=["x"],
                                 warnings=["y", "z"])
        header = report.lines()[0]
        self.assertTrue(header.startswith(
            "проверка ТЗ: 1 отказ, 2 предупреждения"), header)
        self.assertIn("b" * 40, header)
        self.assertTrue(tz_check.Report(warnings=["y"] * 11).lines()[0]
                        .startswith("проверка ТЗ: 0 отказов, 11 предупреждений"))


    def test_ac1_feasibility_facts_physical_lines_and_validation(self):
        """Добровольные поля принимаются целиком либо отвергаются без чтения ресурсов.

        Группа: долгоживущий
        Красен до реализации: feasibility_facts отсутствует, падает проверка наличия.
        Ловит мутацию: принятие повторного декодированного ключа или первого
        маркера превращает invalid в valid; bool становится номером строки,
        неверный SHA принимается, либо верхний регистр не нормализуется.
        """
        assert hasattr(tz_check, "feasibility_facts"), "функции ещё нет"
        import builtins
        import io
        import json
        import os
        import socket
        import sqlite3
        import subprocess
        from contextlib import ExitStack
        from unittest import mock

        # Три физические строки: допустимы обе границы 1 и 3, но не 4.
        prefix = "Требование: СЕКРЕТ_НЕ_ПЕЧАТАТЬ\nОснование полномочий\n"
        cases = [("", False, "absent", {}),
                 ("В тексте Исполнимость: {}", False, "absent", {}),
                 (" Исполнимость: {}", False, "absent", {}),
                 ("\tИсполнимость: {}", False, "absent", {}),
                 ("Исполнимость: {}", True, "valid", {}),
                 ('Исполнимость: {"authority":"absent"}', True, "valid",
                  {"authority": "absent"})]
        enums = {
            "source": ["tz", "operator"],
            "executor": ["operator", "operator-session", "analyst", "developer",
                         "test-author", "reviewer", "unknown"],
            "authority": ["declared", "absent", "unknown"],
            "experience": ["required", "not-applicable", "unknown"],
        }
        for key, choices in enums.items():
            for value in choices:
                cases.append(("Исполнимость: " + json.dumps({key: value}),
                              True, "valid", {key: value}))
            for value in ["other", "", 1, None, [], {}, True]:
                cases.append(("Исполнимость: " + json.dumps({key: value}),
                              True, "invalid", {}))
        for key in ["requirement", "authority_ref", "basis", "proof"]:
            for value in [1, 3]:
                cases.append(("Исполнимость: " + json.dumps({key: value}),
                              True, "valid", {key: value}))
            for value in [True, False, 0, -1, 4, 1.0, "1", None, [], {}]:
                cases.append(("Исполнимость: " + json.dumps({key: value}),
                              True, "invalid", {}))
        for key in ["tree_sha", "proof_pin_sha"]:
            for value in ["A" * 40, "0123456789ABCDEF" * 2 + "abcdef01"]:
                cases.append(("Исполнимость: " + json.dumps({key: value}),
                              True, "valid", {key: value.lower()}))
            for value in ["z" * 40, "a" * 39, "a" * 41, "", None, 12, True]:
                cases.append(("Исполнимость: " + json.dumps({key: value}),
                              True, "invalid", {}))
        # Дубликат сравнивается после JSON-декодирования, в обоих порядках.
        for raw in [
            '{}\nИсполнимость: {}', '{"authority":"absent"', '[]', 'null',
            '{} trailing', '{"extra":"СЕКРЕТ_НЕ_ПЕЧАТАТЬ"}',
            '{"executor":"operator","authority":"https://localhost/СЕКРЕТ_АДРЕС"}',
            '{"proof":"$(touch /tmp/НЕ_ВЫПОЛНЯТЬ)"}',
            '{"proof_pin_sha":"' + "a" * 40 + '","proof_pin_sha":"' + "b" * 40 + '"}',
            r'{"authority":"absent","\u0061uthority":"declared"}',
            r'{"\u0061uthority":"declared","authority":"absent"}',
        ]:
            cases.append(("Исполнимость: " + raw, True, "invalid", {}))
        all_fields = {"source": "operator", "requirement": 1,
                      "tree_sha": "A" * 40, "executor": "operator-session",
                      "authority": "declared", "authority_ref": 2,
                      "experience": "required", "basis": 2, "proof": 3,
                      "proof_pin_sha": "B" * 40}
        cases.append(("Исполнимость: " + json.dumps(all_fields), True, "valid",
                      dict(all_fields, tree_sha="a" * 40, proof_pin_sha="b" * 40)))
        with ExitStack() as stack:
            for owner, name in [(builtins, "open"), (io, "open"), (os, "open"),
                                (socket, "socket"), (sqlite3, "connect"),
                                (subprocess, "Popen"), (os, "system")]:
                stack.enter_context(mock.patch.object(
                    owner, name, side_effect=AssertionError("разбор обратился к ресурсу")))
            for text, requested, state, values in cases:
                with self.subTest(text=text):
                    assert tz_check.feasibility_facts(prefix + text) == {
                        "requested": requested, "state": state, "values": values}

    def test_ac2_feasibility_visibility_and_no_resource_or_secret_echo(self):
        """Основания вывода независимы, ограничения подавляют даже явный запрос.

        Группа: долгоживущий
        Красен до реализации: feasibility_lines отсутствует, падает проверка наличия.
        Ловит мутацию: AND вместо OR теряет подсказку пустого объекта;
        известный SHA ошибочно заменяет summary_present; сырой echo раскрывает секрет.
        """
        assert hasattr(tz_check, "feasibility_lines"), "функции ещё нет"
        import builtins
        import io
        import os
        import socket
        import sqlite3
        import subprocess
        from contextlib import ExitStack
        from itertools import product
        from unittest import mock

        # Полный конечный перебор независимых условий, SHA сам не основание.
        with ExitStack() as stack:
            for owner, name in [(builtins, "open"), (io, "open"), (os, "open"),
                                (socket, "socket"), (sqlite3, "connect"),
                                (subprocess, "Popen"), (os, "system")]:
                stack.enter_context(mock.patch.object(
                    owner, name, side_effect=AssertionError("форматирование читает ресурс")))
            for target, canary, has_tz, summary, state, refusal, route_refusal in product(
                    ["artel", "external-demo"], [False, True], [False, True],
                    [False, True], ["absent", "valid", "invalid"],
                    [None, "СЕКРЕТ_ОТКАЗ"], [None, "СЕКРЕТ_МАРШРУТ"]):
                facts = {"requested": state != "absent", "state": state, "values": {}}
                context = dict(target=target, canary=canary, has_tz=has_tz,
                               summary_present=summary, strict=False, refusal=refusal,
                               tree_sha="a" * 40, pin_sha="b" * 40,
                               route={"form": "mixed", "refusal": route_refusal})
                with self.subTest(context=context, state=state):
                    lines = tz_check.feasibility_lines(facts, context)
                    assert isinstance(lines, list)
                    assert all(isinstance(line, str) for line in lines)
                    assert lines == tz_check.feasibility_lines(facts, dict(context, strict=True))
                    visible = (target == "artel" and not canary and has_tz
                               and refusal is None and route_refusal is None
                               and (summary or state != "absent"))
                    if not visible:
                        assert lines == []
                        continue
                    assert lines[0] == "Исполнимость:"
                    assert lines.count("Исполнимость:") == 1
                    if state == "invalid":
                        assert "ошибка формата" in "\n".join(lines)
                    assert "СЕКРЕТ" not in "\n".join(lines)
            # Ошибка отбрасывает даже корректное соседнее поле; текст строки не выводится.
            assert hasattr(tz_check, "feasibility_facts"), "функции разбора ещё нет"
            raw = ('СЕКРЕТ_ТЕКСТ\nИсполнимость: '
                   '{"requirement":1,"executor":"СЕКРЕТ_ЗНАЧЕНИЕ",'
                   '"СЕКРЕТ_КЛЮЧ":"https://localhost/СЕКРЕТ_АДРЕС"}')
            facts = tz_check.feasibility_facts(raw)
            context = dict(target="artel", canary=False, has_tz=True,
                           summary_present=False, strict=False, refusal=None,
                           tree_sha=None, pin_sha=None, route=None)
            output = "\n".join(tz_check.feasibility_lines(facts, context))
            assert "ошибка формата" in output
            assert "СЕКРЕТ" not in output and "https://localhost/" not in output
            assert output == "\n".join(tz_check.feasibility_lines(
                {"requested": True, "state": "invalid", "values": {}}, context))

    def test_ac3_feasibility_sha_pairs_remain_independent(self):
        """Дерево и пин имеют разные SHA, отсутствующая сторона не достраивается.

        Группа: долгоживущий
        Красен до реализации: feasibility_lines отсутствует, падает проверка наличия.
        Ловит мутацию: proof_pin_sha сравнивается с деревом, короткий префикс
        принимается за совпадение либо смена наблюдённого пина игнорируется.
        """
        assert hasattr(tz_check, "feasibility_lines"), "функции ещё нет"
        # A/B намеренно различны; четыре полных пары исключают перестановку статусов.
        a, b = "a" * 40, "b" * 40
        for claimed_tree, claimed_pin, tree, pin, tree_status, pin_status in [
            (a, a, a, b, "SHA совпадает", "SHA устарел"),
            (b, b, a, b, "SHA устарел", "SHA совпадает"),
            (a, b, a, b, "SHA совпадает", "SHA совпадает"),
            (b, a, a, b, "SHA устарел", "SHA устарел"),
            (a, a, a, a, "SHA совпадает", "SHA совпадает"),
            (None, b, a, b, "не проверено", "SHA совпадает"),
            (a, None, a, b, "SHA совпадает", "не проверено"),
            (a, b, None, b, "не проверено", "SHA совпадает"),
            (a, a, a, None, "SHA совпадает", "не проверено"),
            (a, b, "a" * 8, b, "не проверено", "SHA совпадает"),
            (a, b, a, "b" * 8, "SHA совпадает", "не проверено"),
            (a, b, "z" * 40, "z" * 40, "не проверено", "не проверено"),
        ]:
            values = {"executor": "operator"}
            if claimed_tree is not None:
                values["tree_sha"] = claimed_tree
            if claimed_pin is not None:
                values["proof_pin_sha"] = claimed_pin
            context = dict(target="artel", canary=False, has_tz=True,
                           summary_present=False, strict=False, refusal=None,
                           tree_sha=tree, pin_sha=pin, route=None)
            with self.subTest(values=values, tree=tree, pin=pin):
                lines = tz_check.feasibility_lines(
                    {"requested": True, "state": "valid", "values": values}, context)
                output = "\n".join(lines)
                assert "Дерево ТЗ: " + tree_status in output
                assert "Доказательство D1 (пин): " + pin_status in output
                assert "Совпадение SHA не подтверждает полномочия и полноту D1" in output
                if tree in [a, b]:
                    assert "Источник дерева: HEAD главной копии артели" in output
                    assert any(tree in line and "дерев" in line.lower() for line in lines)
                else:
                    assert any("источник дерева:" in line.lower() and
                               "не проверен" in line.lower() for line in lines)
                assert "Пин исполнения: " + (pin if pin in [a, b] else "не проверено") in output

    def test_ac4_feasibility_claims_do_not_grant_authority(self):
        """Совпавшие SHA не заменяют полномочия, основание опыта и его доказательство.

        Группа: долгоживущий
        Красен до реализации: feasibility_lines отсутствует, падает проверка наличия.
        Ловит мутацию: declared разрешает пробу аналитику, unknown становится
        запретом, not-applicable без basis считается доказанной неприменимостью,
        либо совпавший SHA скрывает отсутствие proof.
        """
        assert hasattr(tz_check, "feasibility_lines"), "функции ещё нет"
        from itertools import product
        import json
        import re

        context = dict(target="artel", canary=False, has_tz=True,
                       summary_present=True, strict=False, refusal=None,
                       tree_sha="a" * 40, pin_sha="b" * 40, route=None)
        # Восемь физических строк с секретом позволяют отличить номер от echo строки.
        body = "СЕКРЕТ_СТРОКИ\n" * 7
        for executor, authority, experience, pointers in product(
                ["analyst", "developer", "test-author", "reviewer", "operator",
                 "operator-session", "unknown", None],
                ["declared", "absent", "unknown", None],
                ["required", "not-applicable", "unknown", None], [False, True]):
            values = {"tree_sha": "a" * 40, "proof_pin_sha": "b" * 40}
            for key, value in [("executor", executor), ("authority", authority),
                               ("experience", experience)]:
                if value is not None:
                    values[key] = value
            if pointers:
                values.update(source="operator", requirement=1, authority_ref=3, basis=5, proof=7)
            with self.subTest(values=values):
                facts = tz_check.feasibility_facts(body + "Исполнимость: " + json.dumps(values))
                lines = tz_check.feasibility_lines(facts, context)
                output = "\n".join(lines)
                for label in ["Требование:", "Источник требования:", "Исполнитель:",
                              "Полномочия:", "Предварительный опыт D1:",
                              "Доказательство:", "Ручная сверка:"]:
                    assert label in output
                assert "СЕКРЕТ" not in output
                assert "Совпадение SHA не подтверждает полномочия и полноту D1" in output
                if executor and executor != "unknown":
                    assert executor in next(line for line in lines if "Исполнитель:" in line)
                else:
                    assert "не проверено" in next(line for line in lines if "Исполнитель:" in line)
                if authority == "declared":
                    assert "заявлен" in next(line for line in lines if "Полномочия:" in line)
                    assert "основан" in output.lower()
                    if not pointers:
                        assert re.search(r"основан[^.\n]*(?:не указан|отсутств)|(?:не указан|отсутств)[^.\n]*основан", output.lower())
                elif authority == "absent":
                    assert "требуется отдельное решение Оператора" in output
                else:
                    assert "не проверено" in next(line for line in lines if "Полномочия:" in line)
                    assert "исполнитель и основание полномочий" in output
                if experience == "required":
                    assert "требуется" in next(line for line in lines if "Предварительный опыт D1:" in line)
                    if executor == "analyst":
                        assert "аналитик не вправе выполнять пробную правку" in output
                        assert "Оператор" in output
                    if executor in ["developer", "test-author", "reviewer"]:
                        assert any(re.search(r"не (?:подтвержда|да[её]т|вправе)|не означа", line)
                                   and ("D1" in line or "пробн" in line)
                                   and "Совпадение SHA" not in line for line in lines)
                    if executor == "operator-session":
                        assert "Оператор" in output and "разрешен" in output.lower()
                    if not pointers:
                        assert "доказательство не указано" in output
                elif experience == "not-applicable":
                    assert "явно заявлена неприменимость" in output
                    assert ("основание неприменимости не указано" in output) == (not pointers)
                else:
                    assert "не проверено" in next(line for line in lines if "Предварительный опыт D1:" in line)
                    assert "меняет ли требование общий путь" in output
                if pointers:
                    assert "operator" in next(line for line in lines if "Источник требования:" in line)
                    for label, number in [("Требование:", 1), ("Доказательство:", 7)]:
                        assert re.search(r"\b" + str(number) + r"\b", next(
                            line for line in lines if label in line))
                    for number in [3, 5]:
                        assert any(re.search(r"\b" + str(number) + r"\b", line)
                                   and ("основан" in line.lower() or "строк" in line.lower())
                                   for line in lines)
                else:
                    assert "источник и строк" in output.lower()
                    for label in ["Источник требования:", "Требование:"]:
                        assert "не проверено" in next(line for line in lines if label in line)
        for source in ["tz", "operator"]:
            # Источник — нормализованное поле, а не угадывание текста указателя.
            facts = tz_check.feasibility_facts(body + "Исполнимость: " + json.dumps(
                {"source": source, "requirement": 1, "experience": "required", "proof": 7}))
            lines = tz_check.feasibility_lines(facts, context)
            assert source in next(line for line in lines if "Источник требования:" in line)
            assert "Доказательство D1 (пин): не проверено" in "\n".join(lines)
        facts = tz_check.feasibility_facts("аналитик допущен, опыт не нужен")
        output = "\n".join(tz_check.feasibility_lines(facts, context))
        assert "меняет ли требование общий путь" in output
        assert "исполнитель и основание полномочий" in output

    def test_ac5_feasibility_uses_given_route_without_mutation(self):
        """Одинаковые факты с разными готовыми решениями меняют форму и основание.

        Группа: долгоживущий
        Красен до реализации: feasibility_lines отсутствует, падает проверка наличия.
        Ловит мутацию: повторная классификация теряет mixed, неизвестная форма
        заменяется direct, отказ приложения игнорируется или входы изменяются.
        """
        assert hasattr(tz_check, "feasibility_lines"), "функции ещё нет"
        from copy import deepcopy

        facts = {"requested": True, "state": "valid", "values": {"authority": "unknown"}}
        for route, form, basis in [
            ({"form": "direct", "refusal": None}, "direct", "прямые зоны"),
            ({"form": "mixed", "refusal": None}, "mixed", "прямые зоны и непустое приложение"),
            ({"form": "unspecified", "refusal": None}, "unspecified", "форма не задана"),
            (None, "не проверено", None),
            ({"form": "appendix_only", "refusal": "маршрут недоступен"}, None, None),
        ]:
            context = dict(target="artel", canary=False, has_tz=True,
                           summary_present=False, strict=False, refusal=None,
                           tree_sha=None, pin_sha=None, route=route)
            before = deepcopy((facts, context))
            with self.subTest(route=route):
                lines = tz_check.feasibility_lines(facts, context)
                assert (facts, context) == before
                if form is None:
                    assert lines == []
                    continue
                output = "\n".join(lines)
                assert "Маршрут: " + form in output
                if basis is not None:
                    assert "Основание маршрута: " + basis in output
                else:
                    assert "форма и доступность маршрута" in output
                assert "Ручная сверка:" in output and "полномочий" in output


if __name__ == "__main__":
    unittest.main()
