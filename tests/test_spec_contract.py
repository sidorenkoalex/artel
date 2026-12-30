"""Структурные контракты явно объявленных функций.

Группа: долгоживущий
Красен до реализации: отсутствует orchestrator.spec_contract.check, проверяющая контракты функций в SPEC.
"""
import copy
import importlib
import importlib.util
import json

import pytest


def contract(name="sample.allowed", acs=None):
    return {"function": name, "acs": [1, 2] if acs is None else acs,
            "signature": name + "(count)",
            "inputs": {"count": {"type": {"type": "integer"}, "required": True}},
            "output": {"type": "boolean"}, "observe": "Сравнить возвращённое значение.",
            "multiple_outcomes": True,
            "examples": [{"kind": "normal", "input": {"count": 3}, "output": False},
                         {"kind": "boundary", "input": {"count": 2}, "output": True}]}


def document(rows, declarations=None, schemas=None):
    if declarations is None:
        declarations = [(1, "sample.allowed(count)"), (2, "sample.allowed(count)")]
    text = "## Критерии приёмки\n"
    for ac, signature in declarations:
        text += f"AC-{ac}. Проверка.\nПоверхность решения: {signature} -> результат\n"
    return text + "## Контракты проверок\n```json\n" + json.dumps(
        {"version": 1, "schemas": schemas or {}, "contracts": rows}, ensure_ascii=False) + "\n```\n"


def check(text):
    assert importlib.util.find_spec("orchestrator.spec_contract") is not None, "модуля ещё нет"
    module = importlib.import_module("orchestrator.spec_contract")
    assert hasattr(module, "check"), "функции ещё нет"
    return module.check(text)


def decision(issues):
    issues = sorted(issues, key=lambda x: (x["function"], x["acs"], x["field"]))
    return {"issues": issues, "refusal": None if not issues else "Неполные контракты: " + "; ".join(
        f"{x['function'] or '<формат>'} | {','.join('AC-' + str(n) for n in x['acs']) or '—'} | {x['field']} | {x['fix']}"
        for x in issues)}


def test_ac4_required_fields():
    """Удаление каждого обязательного поля обнаруживается отдельно.

    Ловит мутацию: пропущенная проверка observe допускает запись без наблюдения.
    """
    baseline = contract()
    assert check(document([baseline])) == decision([])
    for field in ("function", "acs", "signature", "inputs", "output", "observe", "multiple_outcomes", "examples"):
        row = copy.deepcopy(baseline)
        del row[field]
        result = check(document([row]))
        assert result["issues"], field
        assert any(x["field"] == field for x in result["issues"]), (field, result)
    for field in ("type", "required"):
        row = contract()
        del row["inputs"]["count"][field]
        result = check(document([row]))
        assert any(x["field"] == "inputs.count." + field for x in result["issues"]), result


@pytest.mark.parametrize("tail", ["", " ->", " boolean"])
def test_ac4_damaged_declaration(tail):
    """Читаемые имя и аргументы без полного хвоста не исчезают из проверки.

    Ловит мутацию: ранний выход по отсутствию корректных объявлений разрешает повреждённое.
    """
    text = "## Критерии приёмки\nAC-3. Проверка.\nПоверхность решения: sample.allowed(count)" + tail + "\n"
    assert check(text) == decision([{"function": "sample.allowed", "acs": [3], "field": "declaration",
                                   "fix": "Восстановите объявление: функция(аргументы) -> описание результата"}])


@pytest.mark.parametrize("fragment", [
    "```text\n## Постороннее\nAC-99. Ложный\nПоверхность решения: fake.call() -> результат\n```\n",
    "~~~text\n# Постороннее\nAC-99. Ложный\nПоверхность решения: fake.call() -> результат\n~~~\n",
    "> ## Постороннее\n> AC-99. Ложный\n> Поверхность решения: fake.call() -> результат\n",
])
def test_ac4_quoted_headers_do_not_rebind(fragment):
    """Реальные объявления по обе стороны образца сохраняют привязки.

    Ловит мутацию: заголовок внутри ограды обрывает раздел и теряет второе объявление.
    """
    text = document([contract()]).replace("AC-2. Проверка.", fragment + "AC-2. Проверка.")
    assert check(text) == decision([])


@pytest.mark.parametrize("raw", [
    "{", "[]", "null", "{}", '{"version":1,"version":1,"schemas":{},"contracts":[]}',
    '{"version":1,"schemas":{},"contracts":[]}\n```\n```json\n{}',
])
def test_ac4_bad_registry_format(raw):
    """Неразбираемый реестр даёт одну форматную ошибку без догадок о детях.

    Ловит мутацию: json.loads молча принимает повтор version и даёт допуск.
    """
    assert check("## Контракты проверок\n```json\n" + raw + "\n```\n") == decision([
        {"function": "", "acs": [], "field": "contracts", "fix": "Исправьте формат блока контрактов"}])


@pytest.mark.parametrize("observe", ["", "   ", "TODO", "TBD", "...", "<...>"])
def test_ac4_observe_is_not_placeholder(observe):
    """Заглушки наблюдения не заменяют описание наблюдаемого результата.

    Ловит мутацию: проверка только непустой строки принимает TODO.
    """
    row = contract()
    row["observe"] = observe
    result = check(document([row]))
    assert any(x["field"] == "observe" for x in result["issues"]), result


def test_ac5_seven_functions_thirteen_acs():
    """Шесть исправленных контрактов оставляют только седьмую функцию и её AC.

    Ловит мутацию: проверка прекращается после первого пробела либо объединяет короткие имена.
    """
    declarations = [(1, "a.allowed(count)"), (2, "b.allowed(count)"),
                    (3, "c.allowed(count)"), (4, "d.allowed(count)"),
                    (5, "e.allowed(count)"), (6, "f.allowed(count)"),
                    (7, "g.allowed(count)"), (8, "a.allowed(count)"),
                    (9, "b.allowed(count)"), (10, "c.allowed(count)"),
                    (11, "d.allowed(count)"), (12, "e.allowed(count)"), (13, "g.allowed(count)")]
    rows = [contract(name, acs) for name, acs in [
        ("a.allowed", [1, 8]), ("b.allowed", [2, 9]), ("c.allowed", [3, 10]),
        ("d.allowed", [4, 11]), ("e.allowed", [5, 12]), ("f.allowed", [6]), ("g.allowed", [7, 13])]]
    expected = [{"function": r["function"], "acs": r["acs"], "field": "contract",
                 "fix": "Добавьте полный контракт функции"} for r in rows]
    assert check(document([], declarations)) == decision(expected)
    assert check(document(rows[:6], declarations)) == decision(expected[6:])
    assert check(document(rows, declarations)) == decision([])


def test_ac5_orphan_and_restoration():
    """Удаление последней поверхности не превращает оставшийся контракт в старую SPEC.

    Ловит мутацию: ноль объявлений обходит проверку осиротевших записей.
    """
    row = contract()
    issue = {"function": "sample.allowed", "acs": [1, 2], "field": "acs",
             "fix": "Согласуйте привязки контракта с объявлениями AC"}
    assert check(document([row], [])) == decision([issue])
    assert check(document([row])) == decision([])
    assert check(document([], [])) == decision([])
    other = contract("other.allowed", [3])
    issue.update(function="other.allowed", acs=[3])
    assert check(document([row, other])) == decision([issue])


@pytest.mark.parametrize("change", ["duplicate", "binding", "rename_contract", "rename_declaration", "signature"])
def test_ac5_conflicting_bindings(change):
    """Одно полное имя связывается с единственной согласованной записью.

    Ловит мутацию: последняя запись перекрывает дубль и скрывает несогласованность.
    """
    rows = [contract()]
    declarations = [(1, "sample.allowed(count)"), (2, "sample.allowed(count)")]
    if change == "duplicate":
        rows.append(contract())
    elif change == "binding":
        rows[0]["acs"] = [1]
    elif change == "rename_contract":
        rows[0] = contract("other.allowed")
    elif change == "rename_declaration":
        declarations = [(1, "other.allowed(count)"), (2, "other.allowed(count)")]
    else:
        declarations[1] = (2, "sample.allowed(other)")
    assert check(document(rows, declarations))["issues"], change


@pytest.mark.parametrize("change", ["input_type", "output_missing", "output_null", "extra_arg", "boundary_missing", "second_output_type", "normal_missing"])
def test_ac6_every_example(change):
    """Ошибки нормального и второго примера видны независимо от первого.

    Ловит мутацию: проверяется только examples[0], строка вместо boolean во втором проходит.
    """
    row = contract()
    if change == "input_type":
        row["examples"][1]["input"]["count"] = True
    elif change == "output_missing":
        del row["examples"][1]["output"]
    elif change == "output_null":
        row["examples"][1]["output"] = None
    elif change == "extra_arg":
        row["examples"][1]["input"]["extra"] = 2
    elif change == "boundary_missing":
        row["examples"] = row["examples"][:1]
    elif change == "normal_missing":
        row["examples"] = row["examples"][1:]
    else:
        row["examples"][1]["output"] = "false"
    result = check(document([row]))
    assert result["issues"], change
    if change in ("output_missing", "output_null", "second_output_type"):
        assert any(x["field"] == "examples[1].output" for x in result["issues"]), result


@pytest.mark.parametrize("schema,value", [
    ({"type": "integer"}, 0), ({"type": "number"}, 0), ({"type": "number"}, 1.5),
    ({"type": "boolean"}, False), ({"type": "null"}, None), ({"type": "string"}, ""),
    ({"type": "array", "items": {"type": "integer"}}, []),
    ({"type": "object", "properties": {}, "required": [], "additional": False}, {}),
    ({"type": "any"}, None), ({"anyOf": [{"type": "null"}, {"type": "integer"}]}, 0),
])
def test_ac6_falsey_values_and_defaults(schema, value):
    """Нулевые значения допустимы как примеры и defaults соответствующей схемы.

    Ловит мутацию: truthiness объявляет false или ноль отсутствующим значением.
    """
    row = contract()
    row["inputs"]["count"] = {"type": schema, "required": False, "default": value}
    row["output"] = schema
    row["examples"] = [{"kind": "normal", "input": {}, "output": value},
                       {"kind": "boundary", "input": {"count": value}, "output": value}]
    assert check(document([row])) == decision([])
    del row["inputs"]["count"]["default"]
    assert check(document([row]))["issues"]


def test_ac6_nested_required_null_and_no_arguments():
    """Null в обязательном поле отличается от отсутствия; пустой вызов допустим.

    Ловит мутацию: get() уравнивает отсутствующий required и разрешённый null.
    """
    row = contract()
    row["output"] = {"type": "object", "properties": {
        "result": {"type": "array", "items": {"type": "object", "properties": {
            "value": {"anyOf": [{"type": "null"}, {"type": "integer"}]}},
            "required": ["value"], "additional": False}}}, "required": ["result"], "additional": False}
    for example in row["examples"]:
        example["output"] = {"result": [{"value": None}]}
    assert check(document([row])) == decision([])
    del row["examples"][1]["output"]["result"][0]["value"]
    assert check(document([row]))["issues"]
    row = contract()
    row["signature"] = "sample.allowed()"
    row["inputs"] = {}
    for example in row["examples"]:
        example["input"] = {}
    assert check(document([row], [(1, "sample.allowed()"), (2, "sample.allowed()")])) == decision([])


def test_ac6_semantics_are_not_executed():
    """Несуществующий модуль и неверная семантика сохраняют корректные типы.

    Ловит мутацию: импорт объявленной функции ломает структурно допустимый документ.
    """
    row = contract("unavailable_contract_example.allowed")
    row["examples"][1]["output"] = False  # 2/false: тип верен, смысл оценивает аудитор.
    assert check(document([row], [(1, row["signature"]), (2, row["signature"])])) == decision([])


@pytest.mark.parametrize("text", ["", "# SPEC\n## Критерии приёмки\nAC-1. Поверхностей нет: документная задача.\n", "---\nschema_version: 5\n---\n# Старый документ\n"])
def test_ac7_legacy_compatibility(text):
    """Отсутствие объявлений и реестра допускается независимо от версии документа.

    Ловит мутацию: безусловное требование нового раздела отвергает старую SPEC.
    """
    assert check(text) == {"issues": [], "refusal": None}


def test_ac7_independent_errors_and_repairs():
    """Исправление формата оставляет декларацию, затем требуется контракт.

    Ловит мутацию: ранний выход при JSON скрывает независимую повреждённую декларацию.
    """
    prefix = "## Критерии приёмки\nAC-2. Проверка.\nПоверхность решения: sample.allowed(count)\n"
    malformed = {"function": "", "acs": [], "field": "contracts", "fix": "Исправьте формат блока контрактов"}
    declaration = {"function": "sample.allowed", "acs": [2], "field": "declaration", "fix": "Восстановите объявление: функция(аргументы) -> описание результата"}
    assert check(prefix + "## Контракты проверок\n```json\n{\n```\n") == decision([malformed, declaration])
    registry = document([], []).split("## Контракты проверок")[1]
    assert check(prefix + "## Контракты проверок" + registry) == decision([declaration])
    assert check(prefix.replace("(count)\n", "(count) -> boolean\n")) == decision([
        {"function": "sample.allowed", "acs": [2], "field": "contract", "fix": "Добавьте полный контракт функции"}])
    assert check(document([contract(acs=[2])], [(2, "sample.allowed(count)")])) == decision([])


@pytest.mark.parametrize("schema,schemas", [
    ({"type": "array"}, {}),
    ({"type": "object", "properties": {}, "required": ["missing"], "additional": False}, {}),
    ({"type": "object", "properties": {}, "required": [], "additional": "false"}, {}),
    ({"type": "object", "properties": {}, "required": []}, {}),
    ({"type": "integer|boolean"}, {}),
    ({"anyOf": []}, {}),
    ({"ref": "Missing"}, {}),
    ({"ref": "Loop"}, {"Loop": {"ref": "Loop"}}),
    ({"ref": "A"}, {"A": {"ref": "B"}, "B": {"ref": "A"}}),
])
def test_ac4_invalid_schema_shapes(schema, schemas):
    """Неполная схема и замкнутая ссылка не становятся произвольным типом.

    Ловит мутацию: неразрешённый ref принимается как any, дефект output исчезает.
    """
    row = contract()
    row["output"] = schema
    result = check(document([row], schemas=schemas))
    assert result["issues"], (schema, result)
    assert result["refusal"], result


@pytest.mark.parametrize("schema,bad", [
    ({"type": "integer"}, True),
    ({"type": "number"}, False),
    ({"type": "boolean"}, 0),
    ({"type": "string"}, None),
    ({"type": "array", "items": {"type": "integer"}}, [1, "2"]),
    ({"type": "object", "properties": {}, "required": [], "additional": False}, {"extra": 1}),
])
def test_ac6_invalid_defaults_and_required_default(schema, bad):
    """Default подчиняется той же рекурсивной схеме, что конкретный аргумент.

    Ловит мутацию: defaults не проверяются, boolean проходит как integer.
    """
    row = contract()
    row["inputs"]["count"] = {"type": schema, "required": False, "default": bad}
    for example in row["examples"]:
        example["input"] = {}
    result = check(document([row]))
    assert any(x["field"].startswith("inputs.count") for x in result["issues"]), result
    row = contract()
    row["inputs"]["count"]["default"] = 3  # Тип верен; default запрещён у required.
    assert check(document([row]))["issues"]


def test_ac6_shared_schema_and_keyword_call():
    """Общая схема работает в глубине массива и через именованный аргумент API.

    Ловит мутацию: ref разрешается только на верхнем уровне; корректный nested пример отклонён.
    """
    assert importlib.util.find_spec("orchestrator.spec_contract") is not None, "модуля ещё нет"
    module = importlib.import_module("orchestrator.spec_contract")
    assert hasattr(module, "check"), "функции ещё нет"
    row = contract()
    row["output"] = {"type": "array", "items": {"ref": "Flag"}}
    for example in row["examples"]:
        example["output"] = [False, True]
    text = document([row], schemas={"Flag": {"type": "boolean"}})
    assert module.check(spec_text=text) == decision([])
    row["examples"][1]["output"] = [False, 1]
    assert module.check(spec_text=document([row], schemas={"Flag": {"type": "boolean"}}))["issues"]


@pytest.mark.parametrize("body", ["", "```json\n{}", "```json\n[]\n```\n"])
def test_ac7_started_registry_must_be_complete(body):
    """Явно начатый реестр проверяется и без объявленных функций.

    Ловит мутацию: отсутствие деклараций разрешает незакрытую ограду JSON.
    """
    assert check("## Контракты проверок\n" + body) == decision([
        {"function": "", "acs": [], "field": "contracts", "fix": "Исправьте формат блока контрактов"}])
    assert check(document([], [])) == decision([])


def test_ac7_sort_deduplicate_and_keep_independent_fields():
    """Обратный порядок функций и повтор объявления не меняют список дефектов.

    Ловит мутацию: выдача в порядке входа либо ранняя остановка скрывают вторую функцию.
    """
    declarations = [(9, "z.call(count)"), (3, "a.call(count)"), (1, "z.call(count)"),
                    (9, "z.call(count)")]
    expected = [
        {"function": "a.call", "acs": [3], "field": "contract", "fix": "Добавьте полный контракт функции"},
        {"function": "z.call", "acs": [1, 9], "field": "contract", "fix": "Добавьте полный контракт функции"}]
    assert check(document([], declarations)) == decision(expected)
    row = contract("z.call", [1, 9])
    row["examples"][1]["output"] = "false"
    result = check(document([row], declarations))
    assert result["issues"][0] == expected[0]
    assert any(x["function"] == "z.call" and x["field"] == "examples[1].output"
               for x in result["issues"]), result
    assert result == decision(result["issues"])


@pytest.mark.parametrize("change", ["missing_argument", "unknown_input", "required_not_bool", "empty_acs", "duplicate_acs", "kind", "outcomes_not_bool", "inputs_missing_parameter"])
def test_ac4_parameter_and_example_shapes(change):
    """Обязательность и перечень аргументов проверяются независимо от типов значений.

    Ловит мутацию: пропущенный required аргумент принимается как необязательный.
    """
    row = contract()
    if change == "missing_argument":
        row["examples"][1]["input"] = {}
    elif change == "unknown_input":
        row["inputs"]["other"] = {"type": {"type": "integer"}, "required": False, "default": 0}
    elif change == "required_not_bool":
        row["inputs"]["count"]["required"] = 1
    elif change == "empty_acs":
        row["acs"] = []
    elif change == "duplicate_acs":
        row["acs"] = [1, 2, 2]
    elif change == "kind":
        row["examples"].append({"kind": "unknown", "input": {"count": 4}, "output": False})
    elif change == "outcomes_not_bool":
        row["multiple_outcomes"] = 1
    else:
        row["inputs"] = {}
    assert check(document([row]))["issues"], change


def test_ac7_damaged_declaration_keeps_other_example_error():
    """Повреждённая декларация не подавляет доступную ошибку другой функции.

    Ловит мутацию: ранний возврат на declaration теряет неверный output второго контракта.
    """
    row = contract("b.allowed", [2])
    row["examples"][1]["output"] = "false"
    text = document([row], [(1, "a.allowed(count)"), (2, "b.allowed(count)")])
    text = text.replace("a.allowed(count) -> результат", "a.allowed(count)")
    result = check(text)
    assert [(x["function"], x["acs"], x["field"]) for x in result["issues"]] == [
        ("a.allowed", [1], "declaration"), ("b.allowed", [2], "examples[1].output")]
    assert result == decision(result["issues"])


def test_ac4_no_arguments_still_requires_example_input():
    """У вызова без аргументов обязателен ключ input с пустым объектом.

    Группа: долгоживущий
    Ловит мутацию: example.get("input", {}) принимает отсутствие входа за пустой вызов.
    """
    row = contract()
    row["signature"] = "sample.allowed()"
    row["inputs"] = {}
    row["multiple_outcomes"] = False
    row["examples"] = [{"kind": "normal", "input": {}, "output": False}]
    declarations = [(1, "sample.allowed()"), (2, "sample.allowed()")]
    assert check(document([row], declarations)) == decision([])
    del row["examples"][0]["input"]
    result = check(document([row], declarations))
    assert [(issue["function"], issue["acs"], issue["field"]) for issue in result["issues"]] == [
        ("sample.allowed", [1, 2], "examples[0].input")]
    assert result["issues"][0]["fix"].strip()
    assert result == decision(result["issues"])
