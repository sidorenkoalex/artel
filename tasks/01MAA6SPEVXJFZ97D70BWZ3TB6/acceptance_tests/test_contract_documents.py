"""Адресные обязанности документов и фактический сторож приложения.

Группа: разовый
Красен до реализации: PLAN с приложением и новый метод сторожа ещё не поставлены.
"""
import importlib.util
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import unittest
from unittest import mock

import pytest
from scripts import guard
from orchestrator import config

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _pult import artifact_text, CODE_ROOT

DOCUMENTS = ("skills/spec-authoring.md", "templates/SPEC.md", "skills/spec-audit.md", "templates/SPEC-AUDIT.md")
KEYS = ("types", "input", "result", "examples", "independent")
EXTRA = ("reread", "positive_control", "fault_point")
ADDRESSES = [(path, key) for path in DOCUMENTS for key in KEYS + (EXTRA if path in DOCUMENTS[:2] else ())]
METHOD = "test_spec_contract_documents"
TEST_FILE = "tests/test_invariants.py"


def run_git(root, *args, check=True):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env["GIT_CEILING_DIRECTORIES"] = str(root.parent)
    proc = subprocess.Popen(["git", "-C", str(root), *args], stdin=subprocess.DEVNULL,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            env=env, start_new_session=True)
    try:
        out, err = proc.communicate(timeout=15)
    except BaseException:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        proc.communicate()
        raise
    if not check and proc.returncode == 1:
        return err
    assert proc.returncode == 0, (args, out, err)
    return out if check else None


def install_plan(root, appendices, allowed):
    """Обычная копия plank-run и уже совмещённое дерево гейта дают одни байты."""
    root = root.resolve()
    source = Path(CODE_ROOT).resolve()
    touched = {name for appendix in appendices for name in appendix.paths}
    assert touched == set(allowed), (touched - set(allowed), set(allowed) - touched)

    def snapshot(directory):
        result = {}
        for name in allowed:
            path = directory / name
            assert path.resolve() == path and path.is_file(), path
            result[name] = path.read_bytes()
        return result

    head = run_git(source, "rev-parse", "--verify", "HEAD").decode().strip()
    actual = snapshot(source)
    # HEAD закрепляем один раз. Отдельный apply_check каждой части против
    # HEAD потерял бы зависимости между последовательными приложениями.
    original = {name: run_git(source, "cat-file", "blob", f"{head}:{name}") for name in allowed}

    def restore():
        for name, data in original.items():
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)

    def apply_series(parts, *flags):
        for number, appendix in parts:
            patch = root.parent / f"appendix-{number}.diff"
            patch.write_bytes(appendix.diff.encode("utf-8"))
            error = run_git(root, "apply", "--check", *flags, str(patch), check=False)
            if error is not None:
                return number, error
            run_git(root, "apply", *flags, str(patch))
        return None

    restore()
    series = list(enumerate(appendices, 1))
    failure = apply_series(series)
    if failure is not None:
        # Уже принятый в HEAD комплект доказываем целиком. У зависимых
        # приложений обратный порядок важен так же, как прямой.
        restore()
        reverse = apply_series(reversed(series), "--reverse")
        assert reverse is None, (failure, reverse)
        replay = apply_series(series)
        assert replay is None and snapshot(root) == original, (failure, replay)
    expected = snapshot(root)
    assert actual == original or actual == expected, (
        "Смешанное или постороннее содержимое защищённых файлов",
        [name for name in allowed if actual[name] != original[name]],
        [name for name in allowed if actual[name] != expected[name]])
    assert snapshot(source) == actual, "Защищённые файлы изменились во время проверки"
    assert run_git(source, "rev-parse", "--verify", "HEAD").decode().strip() == head


def installed_tree(tmp_path):
    plan = artifact_text("PLAN.md")
    assert plan, "PLAN с приложением ещё не поставлен"
    allowed = DOCUMENTS + (TEST_FILE,)
    patches, errors = guard.plan_appendices(plan, allowed)
    assert not errors, errors
    assert patches, "Приложение PLAN ещё не поставлено"
    root = tmp_path / "installed"
    root.mkdir()
    install_plan(root, patches, allowed)
    for name in ("docs/operator-gates.md", "docs/operator-session.md"):
        dest = root / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(Path(CODE_ROOT) / name, dest)
    return root


def bounds(data, key):
    opening = ("<!-- artel-contract:" + key + " -->\n").encode()
    closing = ("<!-- /artel-contract:" + key + " -->").encode()
    lines = data.splitlines(keepends=True)
    fence = None
    eligible = set()
    for i, line in enumerate(lines):
        mark = re.match(rb"^\s*(`{3,}|~{3,})", line)
        if mark:
            if fence is None:
                fence = mark[1][:1]
            elif mark[1][:1] == fence:
                fence = None
            continue
        if fence is None and not line.lstrip().startswith(b">"):
            eligible.add(i)
    opens = [i for i, line in enumerate(lines) if line == opening and i in eligible]
    closes = [i for i, line in enumerate(lines) if line.rstrip(b"\r\n") == closing and i in eligible]
    assert len(opens) == len(closes) == 1, key
    assert opens[0] < closes[0], key
    assert not any(b"<!-- artel-contract:" in line or b"<!-- /artel-contract:" in line
                   for line in lines[opens[0] + 1:closes[0]]), "Вложение или пересечение блоков"
    start = sum(map(len, lines[:opens[0] + 1]))
    end = sum(map(len, lines[:closes[0]]))
    return start, end


def diagnostic_addresses(result):
    # Берём сообщения assertions, исключая исходные строки traceback,
    # где могут находиться адреса других случаев. unittest добавляет
    # «False is not true : » и другие служебные префиксы.
    messages = []
    for _, trace in result.failures:
        lines = trace.splitlines()
        positions = [i for i, line in enumerate(lines) if re.match(r"(?:[\w.]+\.)?AssertionError:", line)]
        assert positions, trace
        messages.append("\n".join(lines[positions[-1]:]))
    return set(re.findall(r"(?<![\w./-])([\w./-]+\.md#[\w.-]+)(?![\w.-])", "\n".join(messages)))


def invoke(module, root):
    reads = []
    def reader(branch, rel, *, repo=None):
        path = (root / rel).resolve()
        assert path.is_relative_to(root.resolve()), rel
        if not path.is_file():
            return None, "нет файла в дублёре"
        text = path.read_bytes().decode("utf-8")
        reads.append((rel, text))
        return text, ""
    result = unittest.TestResult()
    with mock.patch.object(module, "disk_backed_show", reader), mock.patch.object(config, "ROOT", root):
        module.ProtectedTestFilesFormTest(methodName=METHOD).run(result)
    assert result.testsRun == 1
    assert not result.errors, result.errors
    assert not result.skipped and not result.expectedFailures and not result.unexpectedSuccesses
    return result, reads


def positive(module, root):
    result, reads = invoke(module, root)
    assert result.wasSuccessful(), result.failures
    assert not result.failures
    assert set(DOCUMENTS) <= {rel for rel, _ in reads}
    return result, reads


def test_ac10_real_guard_each_local_omission(tmp_path):
    """Настоящий метод приложения видит каждое из 26 удалений и восстановлений.

    Ловит мутацию: сторож берёт обязанность из соседнего файла и пропускает локально пустой input.
    """
    assert_diagnostic_parser_rejects_extra_and_suffix()
    root = installed_tree(tmp_path)
    spec = importlib.util.spec_from_file_location("contract_invariants_copy", root / TEST_FILE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert hasattr(module, "ProtectedTestFilesFormTest"), "нет класса сторожа"
    assert hasattr(module.ProtectedTestFilesFormTest, METHOD), "нет метода сторожа"
    originals = {name: (root / name).read_bytes() for name in DOCUMENTS + (TEST_FILE,)}
    positive(module, root)
    for name, key in ADDRESSES:
        original = originals[name]
        start, end = bounds(original, key)
        assert original[start:end].strip(), (name, key)
        altered = original[:start] + original[end:]
        assert altered != original
        path = root / name
        path.write_bytes(altered)
        try:
            assert path.read_bytes() == altered
            a, b = bounds(altered, key)
            assert altered[a:b] == b""
            assert altered[:a] == original[:start] and altered[b:] == original[end:]
            for other, data in originals.items():
                if other != name:
                    assert (root / other).read_bytes() == data
            result, reads = invoke(module, root)
            assert not result.wasSuccessful() and result.failures, (name, key)
            assert (name, altered.decode()) in reads, (name, key, reads)
            assert diagnostic_addresses(result) == {name + "#" + key}, result.failures
        finally:
            path.write_bytes(original)
        positive(module, root)
        assert all((root / other).read_bytes() == data for other, data in originals.items())
        print(f"{name}#{key}: изменено только тело; прочитано; адресованный failure; восстановлено; success")


def assert_diagnostic_parser_rejects_extra_and_suffix():
    """Служебный префикс unittest не скрывает лишний адрес или неправильный ключ.

    Ловит мутацию: поиск подстроки input принимает input_wrong и дополнительный адрес.
    """
    for text, expected in [
        ("False is not true : templates/SPEC.md#input", {"templates/SPEC.md#input"}),
        ("False is not true : templates/SPEC.md#input_wrong", {"templates/SPEC.md#input_wrong"}),
        ("templates/SPEC.md#input skills/spec-authoring.md#input", {"templates/SPEC.md#input", "skills/spec-authoring.md#input"}),
    ]:
        result = unittest.TestResult()
        result.failures.append((None, "AssertionError: " + text))
        assert diagnostic_addresses(result) == expected
        assert (diagnostic_addresses(result) == {"templates/SPEC.md#input"}) == (len(expected) == 1 and "templates/SPEC.md#input" in expected)


def test_ac1_author_documents_have_local_contract_fields(tmp_path):
    """Оба авторских документа содержат самостоятельные непустые поля контракта.

    Ловит мутацию: шаблон оставляет только метки input без тела.
    """
    root = installed_tree(tmp_path)
    for name in DOCUMENTS[:2]:
        data = (root / name).read_bytes()
        for key in KEYS:
            start, end = bounds(data, key)
            assert data[start:end].strip(), (name, key)


def test_ac2_observation_obligations_are_local(tmp_path):
    """Повторное чтение, контроль наблюдателя и точка сбоя присутствуют в обоих документах.

    Ловит мутацию: шаблон SPEC оставляет обязанность reread только в инструкции.
    """
    root = installed_tree(tmp_path)
    for name in DOCUMENTS[:2]:
        data = (root / name).read_bytes()
        for key in EXTRA:
            start, end = bounds(data, key)
            assert data[start:end].strip(), (name, key)


# AC-3: manual — независимость и смысл произвольного бумажного вызова оценивает Оператор по AC-3; синтаксис не доказывает самостоятельный вывод.


# Проверочный лист смысла AC-1/2 применяется Оператором ОТДЕЛЬНО к каждому
# skills/spec-authoring.md и templates/SPEC.md в установленном дереве.
# Для каждого пункта записать путь:строки, цитату, результат и основание.
# Непустой блок сам по себе не удостоверяет содержание; пропуск свидетельства
# или неверный смысл блокирует приёмку даже при зелёных автоматических тестах.
SEMANTIC_CHECKLIST = (
    ("AC-1: полнота", "все функции всех AC, включая читатель", "читатель результата пропущен"),
    ("AC-1: параметры", "имя, тип integer, required/default каждого аргумента", "count без типа"),
    ("AC-1: результат", "boolean false для count=3 и способ чтения", "вернёт решение"),
    ("AC-1: структуры", "поля и различение отсутствия, null, 0, пустоты", "null объявлен отсутствием"),
    ("AC-1: повтор", "одна функция с двумя AC имеет общий контракт", "две несовместимые записи функции"),
    ("AC-1: модули", "a.allowed и b.allowed имеют разные записи", "сведены по короткому имени"),
    ("AC-1: вызов", "sample.allowed(count=3)", "только sample.allowed"),
    ("AC-1: граница", "count < 3: 3/false и 2/true", "только 3/false при двух исходах"),
    ("AC-1: независимость", "сведения для собственного вывода аудитора", "копия готового ответа достаточна"),
    ("AC-2: виды", "разделены возврат, состояние, запрет и сбой", "stdout заменяет все виды наблюдения"),
    ("AC-2: reread", "закрыть писателя, другой публичный читатель, ожидаемые поля", "сохранено при пустом чтении принято"),
    ("AC-2: positive_control", "наблюдатель видит специально вызванное действие", "отключённый наблюдатель с нулём принят"),
    ("AC-2: fault_point", "достижимая точка сбоя и наблюдаемый исход", "недоступная точка названа достаточной"),
    ("AC-2: блокировка", "непригодное чтение решается до согласования", "согласовать, читатель появится потом"),
)

# AC-11: ручной критерий смысла (дополняет тест ниже, не заменяет его).
# В обоих документах сверить непосредственно порядок наблюдения; для каждого
# поля записать путь:строки и цитату. Наблюдаются три следующие применимые
# задачи, а не требуется их завершение для приёмки реализации. По фактическим
# строкам будущего наблюдения: ID, число контрактов, расхождения ДО согласования,
# число остановок из-за формата ПОСЛЕ согласования, ложные отказы. Если события
# нет, записывается именно 0. Различающий пример: задача X, 7 контрактов,
# 1 расхождение, 2 остановки, 0 ложных отказов. Контрпример: X / 7 / 1 / pass / 0
# теряет две остановки и не принимается. Одни заголовки не доказывают смысл.
OBSERVATION_FIELDS = {
    "идентификатор": (r"\bid\b|идентификатор",),
    "число контрактов": (r"числ|количеств", r"контракт"),
    "расхождения до согласования": (r"расхожд", r"до\s+согласован"),
    "остановки после согласования": (r"останов", r"формат", r"после", r"числ|количеств"),
    "ложные отказы": (r"ложн", r"отказ"),
}


def observation_evidence(text):
    # Выбирается раздел с локальным указанием трёх применимых задач.
    # Заголовок произвольный; порядок полей и слов не задаётся.
    lines = text.splitlines()
    sections = []
    start = 0
    for i, line in enumerate(lines):
        if re.match(r"^#{1,6}\s", line):
            if i > start:
                sections.append((start, lines[start:i]))
            start = i
    sections.append((start, lines[start:]))
    for start, body in sections:
        joined = " ".join(body).lower().replace("ё", "е")
        if not (re.search(r"\b(трех|три|3)\b", joined) and
                "применим" in joined and "задач" in joined):
            continue
        found = {}
        # Весь локальный порядок допустим как фрагмент: поля могут находиться
        # в таблице, списке либо прозе и переноситься через строки.
        for field, patterns in OBSERVATION_FIELDS.items():
            if all(re.search(pattern, joined) for pattern in patterns):
                found[field] = (start + 1, "\n".join(body))
        if len(found) == len(OBSERVATION_FIELDS):
            assert re.search(r"\b0\b|нул", joined), "Нет явного нуля при отсутствии события"
            return found
    raise AssertionError("В локальном порядке наблюдения нет всех пяти полей для трёх применимых задач")


def test_ac11_observation_fields_in_direct_documents():
    """Пять полей находятся в самом порядке наблюдения обоих прямых документов.

    Ловит мутацию: число остановок заменено pass аудита и исчезает из порядка.
    Смысл проверяется отдельно по проверочному листу выше, наличие его не доказывает.
    """
    for name in ("docs/operator-gates.md", "docs/operator-session.md"):
        path = Path(CODE_ROOT) / name
        assert path.is_file(), name
        evidence = observation_evidence(path.read_text())
        for field, (line, fragment) in evidence.items():
            print(f"AC-11 {field}: {name}:{line}\n{fragment}")


def test_ac3_auditor_form_has_local_obligations(tmp_path):
    """Оба аудиторских документа предоставляют адресуемые обязанности независимой сверки.

    Ловит мутацию: шаблон аудита теряет собственный блок independent при сохранённой инструкции.
    Независимость вывода и исключение исчерпанной области проверяет Оператор по AC-3.
    """
    root = installed_tree(tmp_path)
    for name in DOCUMENTS[2:]:
        data = (root / name).read_bytes()
        for key in KEYS:
            start, end = bounds(data, key)
            assert data[start:end].strip(), (name, key)

# Дополнительная обязательная сверка AC-3/10: в матрице поставки для каждого
# требования 1–6 указаны поля шаблонов, вопросы аудита, ручное наблюдение,
# ошибки программы и исход полного/испорченного примера. Сверить сохранение
# ADR-0032/0033, D1, контрпримеров, зон, стоимости, аудита и мандатов.
# observe отсутствует -> отказ программы; структурно полный бесполезный
# читатель -> отказ аудитора. Аудитор выводит вход, которого нет среди примеров;
# при исчерпанной области сам выводит результат из правила и отличает ошибку.
# Для sample.allowed(count < 3) копирование 3/false ИЛИ 2/true не принимается.
# Записать реальные строки и результаты; отсутствие записи блокирует приёмку.


def test_ac1_sample_contract_is_usable():
    """Контракт check в образце задаёт типизированный вызов и воспроизводимые ответы.

    Ловит мутацию: положительный пример образца содержит неполный контракт и получает отказ.
    """
    import json
    text = artifact_text("SPEC.md")
    assert text, "Нет образца SPEC"
    blocks = re.findall(r"^```json\n(.*?)^```", text, re.M | re.S)
    registries = [json.loads(block) for block in blocks]
    rows = [row for registry in registries for row in registry.get("contracts", [])
            if row.get("function") == "orchestrator.spec_contract.check"]
    assert len(rows) == 1, "Образец должен иметь согласованный контракт check"
    row = rows[0]
    assert row["inputs"]["spec_text"]["type"] == {"type": "string"}
    assert row["inputs"]["spec_text"]["required"] is True
    assert row["observe"].strip()
    assert importlib.util.find_spec("orchestrator.spec_contract") is not None, "модуля ещё нет"
    from orchestrator import spec_contract
    assert hasattr(spec_contract, "check"), "функции ещё нет"
    assert spec_contract.check(text) == {"issues": [], "refusal": None}
    for example in row["examples"]:
        assert spec_contract.check(**example["input"]) == example["output"]
