"""Повторяемый разовый опыт пригодности планки на входах AC-5.

Запуск из корня кодовой копии: python3 -B <путь к этому файлу>.
Исполняется точная копия test_ac5_delivery.py во временном каталоге.
Дублёр заменяет только ответы источников branch_diff/artifact_text;
исход определяется настоящими утверждениями планки. Код поставки,
ссылки документов и файлы рабочей копии не меняются. Это не приёмка.
"""
import hashlib
import runpy
import signal
import sys
import tempfile
import types
from pathlib import Path
from unittest.mock import patch


def main():
    signal.alarm(45)
    source = Path(__file__).with_name("test_ac5_delivery.py").read_bytes()
    # Публичный parser PLAN берётся из проверяемого дерева.
    sys.path.insert(0, str(Path.cwd()))
    rule = "docs/operator-gates.md"
    skill = "skills/test-authoring.md"
    other = "skills/spec-authoring.md"

    def header(path):
        return f"diff --git a/{path} b/{path}\n--- a/{path}\n+++ b/{path}\n"

    def change(path):
        return header(path) + "@@ -1 +1 @@\n-прежний текст\n+новый текст\n"

    def context(path):
        return header(path) + "@@ -1 +1 @@\n неизменённый текст\n"

    def plan(*bodies):
        return "# PLAN\n" + "".join(
            f"\n## Приложение {i}\n```diff\n{body}```\n"
            for i, body in enumerate(bodies, 1)
        )

    good_diff = change(rule)
    good_plan = plan(change(skill))
    cases = [
        ("база", "", None, False),
        ("только регламент", good_diff, None, False),
        ("только приложение", "", good_plan, False),
        ("пустое приложение", good_diff, plan(""), False),
        ("заголовки приложения", good_diff, plan(header(skill)), False),
        ("один контекст приложения", good_diff, plan(context(skill)), False),
        ("имя инструкции в тексте", good_diff, f"Правка {skill}", False),
        ("имя регламента", rule, good_plan, False),
        ("заголовки регламента", header(rule), good_plan, False),
        ("контекст регламента", context(rule), good_plan, False),
        ("чужой путь приложения", good_diff, plan(change(other)), False),
        ("два приложения", good_diff, plan(change(skill), change(skill)), False),
        ("полный комплект", good_diff, good_plan, True),
        ("контекст цели перед чужой правкой", good_diff,
         plan(context(skill) + change(other)), False),
        ("контекст цели после чужой правки", good_diff,
         plan(change(other) + context(skill)), False),
        ("регламент: контекст перед чужой правкой",
         context(rule) + change("docs/another.md"), good_plan, False),
        ("регламент: контекст после чужой правки",
         change("docs/another.md") + context(rule), good_plan, False),
        ("два блока в одном разделе", good_diff,
         plan(change(skill)) + f"```diff\n{change(skill)}```\n", False),
        ("полный комплект с добавлением", good_diff,
         plan(header(skill) + "@@ -1,0 +2 @@\n+добавленная строка\n"), True),
        ("полный комплект с удалением", good_diff,
         plan(header(skill) + "@@ -1 +0,0 @@\n-удалённая строка\n"), True),
        ("полный комплект с контекстом-оградой", good_diff,
         plan(header(skill) + "@@ -1,2 +1,2 @@\n ```\n-до\n+после\n"), True),
    ]
    with tempfile.TemporaryDirectory(prefix="delivery-validation-") as temp:
        test_path = Path(temp) / "test_ac5_delivery.py"
        test_path.write_bytes(source)
        helper = types.ModuleType("_pult")
        helper.branch_diff = lambda: current_diff
        helper.artifact_text = lambda name: current_plan if name == "PLAN.md" else None
        with patch.dict(sys.modules, {"_pult": helper}):
            test = runpy.run_path(str(test_path))["test_ac5_delivery"]
            for label, current_diff, current_plan, expected in cases:
                try:
                    test()
                except AssertionError as exc:
                    passed, detail = False, str(exc)
                else:
                    passed, detail = True, "комплект принят"
                assert passed == expected, (label, expected, passed, detail)
                print(f"OK {label}: {'успех' if passed else 'AssertionError'}")
    print(f"Проверено входов: {len(cases)}")
    print(f"test_ac5_delivery.py sha256={hashlib.sha256(source).hexdigest()}")
    signal.alarm(0)


if __name__ == "__main__":
    main()
