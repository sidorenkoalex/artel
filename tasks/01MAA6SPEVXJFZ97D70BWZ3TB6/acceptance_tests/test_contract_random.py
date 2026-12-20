"""Разовая генерация типизированных контрактов и локальных повреждений.

Группа: разовый
Красен до реализации: отсутствует модуль spec_contract, проверка его наличия падает assert.
"""
import importlib.util
import json
import random
import secrets


def test_ac6_random_typed_examples():
    """Случайные имена, значения и позиции выявляют подгонку под фиксированные образцы.

    Ловит мутацию: проверяется только первый элемент массива, неверный последний проходит.
    """
    seed = secrets.randbits(64)
    print(f"contract random seed={seed}", flush=True)
    rng = random.Random(seed)
    assert importlib.util.find_spec("orchestrator.spec_contract") is not None, "модуля ещё нет"
    from orchestrator import spec_contract
    assert hasattr(spec_contract, "check"), "функции ещё нет"
    for index in range(32):
        name = f"generated_{rng.randrange(1000000)}.read"
        values = [rng.randint(-10000, 10000) for _ in range(rng.randint(2, 12))]
        row = {"function": name, "acs": [1], "signature": name + "(values)",
               "inputs": {"values": {"type": {"type": "array", "items": {"type": "integer"}}, "required": True}},
               "output": {"type": "boolean"}, "observe": "Сравнить возвращённое значение.",
               "multiple_outcomes": False,
               "examples": [{"kind": "normal", "input": {"values": values}, "output": False}]}
        prefix = "## Критерии приёмки\nAC-1. Проверка.\nПоверхность решения: " + row["signature"] + " -> boolean\n## Контракты проверок\n```json\n"
        valid = prefix + json.dumps({"version": 1, "schemas": {}, "contracts": [row]}) + "\n```\n"
        assert spec_contract.check(valid) == {"issues": [], "refusal": None}, (seed, index)
        position = rng.randrange(len(values))
        values[position] = "не integer"
        damaged = prefix + json.dumps({"version": 1, "schemas": {}, "contracts": [row]}) + "\n```\n"
        result = spec_contract.check(damaged)
        assert result["issues"] and result["refusal"], (seed, index, position)
        assert any(issue["function"] == name and issue["acs"] == [1]
                   and issue["field"].startswith("examples[0].input") for issue in result["issues"]), result
