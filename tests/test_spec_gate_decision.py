"""Разбор файла решения на гейте SPEC (`orchestrator/spec_gate_decision.py`) — края, не покрытые сквозными тестами задачи 01M6KB0SJHDA4D4GNEM7PGZ40P: ведущие нули номеров, голый маркер мандата, нечитаемые ANSWER-n, нумерация записи возврата."""
import unittest

from orchestrator import spec_gate_decision as decision
from orchestrator.advance_gates import mandate


def render(number: str = "1", **values) -> str:
    fields = {
        decision.FIELD_TEXT: "решено",
        decision.FIELD_CLAIMS: "нет",
        decision.FIELD_CHECK: "AC-1; не меняет файлов",
        decision.FIELD_TESTS: "нет",
        decision.FIELD_PRIOR: "первое решение",
        decision.FIELD_ZONES: "выполнимо в зонах SPEC",
    }
    fields.update(values)
    body = "\n".join(f"{name}: {value}" for name, value in fields.items())
    return f"{decision.HEADER}\n\n## Решения\n\n### Решение {number}\n{body}\n"


class ParseEdgesTest(unittest.TestCase):

    def test_subsection_number_with_leading_zero_refused(self):
        """«### Решение 01» — номер не подряд с 1: отказ разбора.

        Ловит мутацию: номер сверяется как `int(number) == i` без сверки
        записи — «01» проходит за «1».
        """
        with self.assertRaises(decision.DecisionError) as caught:
            decision.parse(render("01"))
        self.assertIn("01", str(caught.exception))
        self.assertEqual(decision.parse(render("1"))[0]["number"], 1)

    def test_numbered_returns_none_for_text_reason(self):
        """Причина текстом и запись с заголовком не по форме нумеруются «k» (`None`), запись по форме — решениями «n» с текстом поля «Текст».

        Ловит мутацию: `numbered` проверяет только заголовок — запись с
        заголовком без раздела получает номера «k.n».
        """
        self.assertIsNone(decision.numbered("причина текстом"))
        self.assertIsNone(decision.numbered(f"{decision.HEADER}\n\nтекст"))
        self.assertEqual(decision.numbered(render(**{decision.FIELD_TEXT: "итог"})),
                         [("1", "итог")])

    def test_ac6_reject_without_arguments_refuses_with_syntax(self):
        """`artel.py reject` без аргументов — отказ `SystemExit` с синтаксисом команды, без трассировки.

        Группа: долгоживущий

        Сценарий: песочница `TmpRootTest` (пути `config` во временном
        каталоге — признак рабочей копии снят; признак окружения роли
        снят), `sys.argv = ["artel.py", "reject"]`, вызов `artel.main()`.
        Текст отказа называет «reject: не передан id задачи» и синтаксис
        «reject <id>».

        Ловит мутацию: №49 `orchestrator/artel.py:2713`, вызов удалён —
        `sys.exit` при пустом `rest` снят, `rest[0]` роняет `IndexError`
        вместо отказа с синтаксисом.
        """
        from unittest import mock
        import sys

        from orchestrator import artel
        from tests.sandbox import TmpRootTest

        sandbox = TmpRootTest()
        sandbox.setUp()
        self.addCleanup(sandbox.doCleanups)
        with mock.patch.object(sys, "argv", ["artel.py", "reject"]):
            with self.assertRaises(SystemExit) as caught:
                artel.main()
        text = str(caught.exception.code)
        self.assertIn("reject: не передан id задачи", text)
        self.assertIn("reject <id>", text)

    def test_ac7_template_stub_in_each_field_refused_as_stub(self):
        """Дословная заглушка шаблона в любом из шести полей — отказ разбора именно по заглушке, а не по форме.

        Группа: долгоживущий

        Сценарий: для каждого поля — файл решения из одного решения, все
        поля по форме, а значение этого поля — строка поля шаблона
        `templates/SPEC-GATE-DECISION.md` (строки 8–13, всё после
        «<Поле>: »), переписанная сюда литералом. `parse` бросает
        `DecisionError` с «Решение 1», именем поля и «оставлена заглушка
        шаблона», без «не по форме». Литералы держат и совпадение
        заглушек кода со строками шаблона.

        Ловит мутацию: снята проверка заглушки (`STUBS[field] in value`,
        `orchestrator/spec_gate_decision.py:221`) — поле «Существующие
        тесты» с заглушкой проходит разбор («мандат:» проходит форму), а
        «Текст» с заглушкой принимается; либо заглушка в `STUBS` разошлась
        с шаблоном на символ — поле получает отказ «не по форме» или
        принимается.
        """
        template_stubs = {
            "Текст": "<что решено — одной-тремя фразами>",
            "Утверждения о коде и поведении": (
                "<`файл:строка`; или «опыт: <что сделано и что увидено>»; "
                "или «нет»>"),
            "Чем проверяется": (
                "<критерий AC-n и тест; против чего — «временный дублёр» "
                "или «не меняет файлов»>"),
            "Существующие тесты": (
                "<тесты, вызывающие изменяемые функции, с решением "
                "«не ломаются»; или «мандат: <строка мандата>»; или «нет»>"),
            "Прежние решения": (
                "<номера k.n, с которыми сверено, и «противоречий нет»; "
                "или «первое решение»>"),
            "Зоны": "<«выполнимо в зонах SPEC» или пути для расширения>",
        }
        for field, stub in template_stubs.items():
            with self.subTest(field=field):
                with self.assertRaises(decision.DecisionError) as caught:
                    decision.parse(render(**{field: stub}))
                text = str(caught.exception)
                self.assertIn("Решение 1", text)
                self.assertIn(field, text)
                self.assertIn("оставлена заглушка шаблона", text)
                self.assertNotIn("не по форме", text)

    def test_ac9_line_range_in_claims_accepted(self):
        """Диапазон строк «файл:1863–1865» в «Утверждениях о коде и поведении» принимается разбором как есть.

        Группа: долгоживущий

        Сценарий: файл решения из одного решения по форме, где
        «Утверждения о коде и поведении: orchestrator/fsm.py:1863–1865»;
        `parse` возвращает одно решение со значением поля, равным
        поданному.

        Ловит мутацию: диапазон «–<число>» снят из `_FILE_LINE_RE`
        (`orchestrator/spec_gate_decision.py:68`) — токен целиком не
        совпадает с `файл:строка`, разбор отказывает «не по форме».
        """
        value = "orchestrator/fsm.py:1863–1865"

        decisions = decision.parse(render(**{"Утверждения о коде и поведении": value}))

        self.assertEqual(1, len(decisions))
        self.assertEqual(value,
                         decisions[0]["fields"]["Утверждения о коде и поведении"])

    def test_ac10_check_field_not_in_form_refused(self):
        """«Чем проверяется» без `AC-<n>` либо без пометки «временный дублёр»/«не меняет файлов» — отказ «не по форме».

        Группа: долгоживущий

        Сценарий: два файла решения из одного решения, все поля по форме,
        кроме «Чем проверяется»: «тестом test_reject; не меняет файлов»
        (нет AC-<n>) и «AC-3 тестом test_reject» (нет пометки). На каждом
        `parse` бросает `DecisionError` с «Решение 1», «Чем проверяется» и
        «не по форме».

        Ловит мутацию: «возврат None» на
        `orchestrator/spec_gate_decision.py:122` (ветка поля всегда «по
        форме») либо условие строки 120 без одной из двух частей
        (`_AC_RE.search` или перебора пометок) — разбор принимает решение,
        исключения нет.
        """
        for value in ("тестом test_reject; не меняет файлов",
                      "AC-3 тестом test_reject"):
            with self.subTest(value=value):
                with self.assertRaises(decision.DecisionError) as caught:
                    decision.parse(render(**{"Чем проверяется": value}))
                text = str(caught.exception)
                self.assertIn("Решение 1", text)
                self.assertIn("Чем проверяется", text)
                self.assertIn("не по форме", text)

    def test_ac11_backquoted_tests_path_counts(self):
        """Путь `tests/…` в обратных кавычках в «Существующие тесты» засчитывается — решение принято.

        Группа: долгоживущий

        Сценарий: файл решения из одного решения по форме, где
        «Существующие тесты: `tests/test_fsm_spec_gate_reject.py` не
        ломаются»; `parse` возвращает одно решение со значением поля,
        равным поданному.

        Ловит мутацию: токен не освобождается от обрамления (`_tokens`,
        `orchestrator/spec_gate_decision.py:93`, без `lstrip(_LEAD)`) —
        путь начинается с «`», `startswith("tests/")` ложно, разбор
        отказывает «не по форме».
        """
        value = "`tests/test_fsm_spec_gate_reject.py` не ломаются"

        decisions = decision.parse(render(**{"Существующие тесты": value}))

        self.assertEqual(1, len(decisions))
        self.assertEqual(value, decisions[0]["fields"]["Существующие тесты"])

    def test_ac12_file_line_by_extension_and_in_backquotes_counts(self):
        """`файл:строка` без «/» засчитывается по расширению с запятой после, и `файл:строка` в обратных кавычках засчитывается.

        Группа: долгоживущий

        Сценарий: два файла решения из одного решения по форме:
        «Утверждения о коде и поведении: см. fsm.py:1863, там проверка» и
        «Утверждения о коде и поведении: `orchestrator/fsm.py:1863`». На
        каждом `parse` возвращает одно решение со значением поля, равным
        поданному.

        Ловит мутацию: снята ветка расширения
        (`_EXTENSION_RE.search`, `orchestrator/spec_gate_decision.py:100`)
        — «fsm.py:1863» без «/» не засчитан; снято отделение знака
        препинания и обрамления у токена (строка 98) — «fsm.py:1863,» и
        «`orchestrator/fsm.py:1863`» не совпадают с `файл:строка`; в обоих
        случаях разбор отказывает «не по форме».
        """
        for value in ("см. fsm.py:1863, там проверка",
                      "`orchestrator/fsm.py:1863`"):
            with self.subTest(value=value):
                decisions = decision.parse(
                    render(**{"Утверждения о коде и поведении": value}))

                self.assertEqual(1, len(decisions))
                self.assertEqual(
                    value,
                    decisions[0]["fields"]["Утверждения о коде и поведении"])

    def test_ac13_nested_fragment_and_angle_brackets_not_a_stub(self):
        """Вложенный фрагмент шаблона и прочие угловые скобки заглушкой не считаются — решение принято.

        Группа: долгоживущий

        Сценарий: три файла решения из одного решения по форме, в каждом
        изменено одно поле: «Утверждения о коде и поведении: опыт: <что
        сделано и что увидено>»; «Текст: решено: reject <id> --decision
        файл»; «Существующие тесты: мандат: <строка мандата>». На каждом
        `parse` возвращает одно решение со значением изменённого поля,
        равным поданному.

        Ловит мутацию: заглушкой считается любая пара «<…>» в поле вместо
        `STUBS[поле]` целиком (`orchestrator/spec_gate_decision.py:221`) —
        разбор отказывает «оставлена заглушка шаблона».
        """
        for field, value in (
                ("Утверждения о коде и поведении",
                 "опыт: <что сделано и что увидено>"),
                ("Текст", "решено: reject <id> --decision файл"),
                ("Существующие тесты", "мандат: <строка мандата>")):
            with self.subTest(field=field):
                decisions = decision.parse(render(**{field: value}))

                self.assertEqual(1, len(decisions))
                self.assertEqual(value, decisions[0]["fields"][field])

    def test_ac16_blank_lines_and_spaces_around_header_pass(self):
        """Пустые строки и пробелы до заголовка и пробелы после него не мешают ни `starts_with_header`, ни `parse`.

        Группа: долгоживущий

        Сценарий: текст — две пустые строки, два пробела, заголовок «#
        Решение Оператора на гейте SPEC» с двумя пробелами после, затем
        раздел и одно решение с шестью полями по форме. `parse`
        возвращает одно решение с номером 1; `starts_with_header` от того
        же текста — `True`.

        Ловит мутацию: условие `line.strip()` строки 86 или сравнение
        строки 87 `orchestrator/spec_gate_decision.py` наоборот (либо
        сравнение без `strip`) — `starts_with_header` ложно, `parse`
        отказывает «не заголовок» (строка 164).
        """
        header = "# Решение Оператора на гейте SPEC"
        body = render().split("\n", 1)[1]
        text = f"\n\n  {header}  \n{body}"

        self.assertTrue(decision.starts_with_header(text))
        decisions = decision.parse(text)
        self.assertEqual(1, len(decisions))
        self.assertEqual(1, decisions[0]["number"])


class PriorRefusalTest(unittest.TestCase):

    def test_leading_zero_reference_is_nonexistent(self):
        """«№01» при прежнем «1» — ссылка на несуществующий номер.

        Ловит мутацию: номер ссылки приводится к `int` — «№01» засчитан
        ссылкой на «1».
        """
        problem = decision.prior_refusal("№1, №01: противоречий нет", ["1"])
        self.assertIsNotNone(problem)
        self.assertIn("№01", problem)
        self.assertIsNone(decision.prior_refusal("№1: противоречий нет", ["1"]))

    def test_ac8_references_with_noise_and_punctuation_count(self):
        """Ссылки «№k» среди дат, «AC-3» и id задачи и ссылки со знаком препинания после засчитываются — отказа нет.

        Группа: долгоживущий

        Сценарий: прежние номера `["1", "2", "3.1"]`; значения «сверено
        (<id задачи>, 04.11, 2026-11-04, AC-3) с №1, №2, №3.1:
        противоречий нет» и «№1, №2, №3.1. противоречий нет» — на каждом
        `prior_refusal` возвращает `None`.

        Ловит мутацию: знак препинания входит в номер ссылки (`_REF_RE`
        `orchestrator/spec_gate_decision.py:71` захватывает «3.1.») либо
        числа без «№» (даты, AC-3) считаются ссылками — результат
        «ссылка на несуществующий номер».
        """
        numbers = ["1", "2", "3.1"]
        for value in (
                "сверено (01K0ZZZZZZZZZZZZZZZZZZZZZZ, 04.11, 2026-11-04, AC-3) "
                "с №1, №2, №3.1: противоречий нет",
                "№1, №2, №3.1. противоречий нет"):
            with self.subTest(value=value):
                self.assertIsNone(decision.prior_refusal(value, numbers))


class MandateRefusalTest(unittest.TestCase):

    def test_bare_marker_refused_without_reading_answers(self):
        """Голый маркер мандата тестов — отказ; поле без «мандат:» ANSWER-n не читает.

        Ловит мутацию: голый маркер даёт пустой список элементов и
        проходит молча («проверять нечего»).
        """
        line = f"мандат: {mandate.TEST_WEAKENING_MANDATE_MARKER}"
        self.assertIn("без элементов",
                      decision.mandate_refusal(line, lambda: ["x"]) or "")

        def unread():
            raise AssertionError("ANSWER-n прочитаны без строки мандата")

        self.assertIsNone(decision.mandate_refusal("нет", unread))

    def test_unread_answers_refused(self):
        """ANSWER-n не прочитаны (`None`) — отказ, а не проход.

        Ловит мутацию: `None` от чтения схлопывается в пустой список — отказ
        говорит «не подан answer», а не о непрочитанных ANSWER-n; либо
        исключение `TypeError` вместо отказа.
        """
        line = f"мандат: {mandate.TEST_WEAKENING_MANDATE_MARKER} tests/a.py"
        self.assertIn("не прочитаны",
                      decision.mandate_refusal(line, lambda: None) or "")
        answer = f"{mandate.TEST_WEAKENING_MANDATE_MARKER} tests/a.py\n"
        self.assertIsNone(decision.mandate_refusal(line, lambda: [answer]))

    def test_ac14_text_after_mandate_line_is_part_of_it(self):
        """Текст после строки мандата в той же физической строке входит в неё, и элемент с хвостом сверяется с поданными в ответе целиком.

        Группа: долгоживущий

        Сценарий: значение «мандат: Ослабление тестов разрешено:
        tests/test_x.py; tests/a.py не ломаются». `mandate_lines` даёт одну
        строку — весь остаток после «мандат:». `mandate_refusal` того же
        значения при ответе с «Ослабление тестов разрешено:
        tests/test_x.py» отказывает: «не подан answer» с полным элементом
        «tests/test_x.py; tests/a.py не ломаются».

        Ловит мутацию: строка мандата обрезается по «;» или по первому
        пробелу после элемента (`mandate_lines`,
        `orchestrator/spec_gate_decision.py:269`) — результат короче
        поданного, элемент «tests/test_x.py» найден в ответе, и отказа нет.
        """
        value = "мандат: Ослабление тестов разрешено: tests/test_x.py; tests/a.py не ломаются"

        self.assertEqual(
            ["Ослабление тестов разрешено: tests/test_x.py; tests/a.py не ломаются"],
            decision.mandate_lines(value))
        refusal = decision.mandate_refusal(
            value, lambda: ["Ослабление тестов разрешено: tests/test_x.py"])
        self.assertIsNotNone(refusal)
        self.assertIn("не подан answer", refusal)
        self.assertIn("tests/test_x.py; tests/a.py не ломаются", refusal)

    def test_ac17_mandate_without_any_answer_refused(self):
        """Ни одного ANSWER-n (пустой список) — мандат по идентификатору и мандат на путь файла отклоняются «не подан answer».

        Группа: долгоживущий

        Сценарий: функция чтения ответов возвращает `[]`; два значения —
        «мандат: » с маркером `mandate.TEST_ID_MANDATE_MARKER` и
        идентификатором теста и «мандат: » с маркером
        `mandate.TEST_WEAKENING_MANDATE_MARKER` и путём `tests/…`. На
        каждом `mandate_refusal` возвращает отказ с «не подан answer».

        Ловит мутацию: условие `if missing` строки 302–303
        `orchestrator/spec_gate_decision.py` наоборот либо пустой список
        ответов принят за «проверять нечего» — `mandate_refusal`
        возвращает `None`, отказа нет.
        """
        for value in (
                f"мандат: {mandate.TEST_ID_MANDATE_MARKER} "
                f"artel:tests/test_a.py::test_b",
                f"мандат: {mandate.TEST_WEAKENING_MANDATE_MARKER} tests/test_a.py"):
            with self.subTest(value=value):
                refusal = decision.mandate_refusal(value, lambda: [])

                self.assertIsNotNone(refusal)
                self.assertIn("не подан answer", refusal)


if __name__ == "__main__":
    unittest.main()
