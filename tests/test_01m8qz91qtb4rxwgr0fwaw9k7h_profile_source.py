"""Тесты предела полного прогона берут запись пульта из песочницы, а не из настоящего targets.yaml.

Сценарии гоняют в том же процессе два файла тестов предела —
`tests/test_full_suite_profile_timeout.py` и
`tests/test_01m48wt5x7zc7332drh85vy19d_profile_timeout.py` — загрузчиком
unittest: при двух формах записи пульта (`test_profile` и компонент
`full_suite: ci`), под аудит-хуком события `open`, под подменой функции
предела и разбора, под подменой `TARGETS_SOURCE`.

Группа: долгоживущий
Красен до реализации: setUp модуля предела читает config.TARGETS, а test_ac18 — настоящий targets.yaml, строки TARGETS_SOURCE нет — форма (б) AC-1, хук AC-2 и подмена AC-5 краснеют; AC-3 и AC-4 держат строгость нынешних проверок и зелены уже сейчас.
"""

import importlib
import io
import os
import random
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import pytest

from orchestrator import config, project_profile, targets
from tests.sandbox import artel_target_entry

pytestmark = pytest.mark.size("small")

LIMIT_MODULE = "tests.test_full_suite_profile_timeout"
AC18_MODULE = "tests.test_01m48wt5x7zc7332drh85vy19d_profile_timeout"
LIMIT_TEST = "test_limit_and_doctor_show_profile_or_live_config"
REFUSAL_TEST = "test_positive_integer_is_loaded_and_invalid_values_refuse"
FIELD_LINE = "      full_suite_timeout_sec: 1500"

# Аудит-хук снять нельзя: он ставится один раз на процесс и пишет пути
# открытий, только пока сценарий держит список записи.
_recording = {"opens": None, "installed": False}


def _audit(event, args):
    opens = _recording["opens"]
    if event == "open" and opens is not None and args:
        opens.append((args[0], os.getcwd()))


def _start_recording() -> list:
    if not _recording["installed"]:
        sys.addaudithook(_audit)
        _recording["installed"] = True
    _recording["opens"] = []
    return _recording["opens"]


def _stop_recording() -> None:
    _recording["opens"] = None


def _resolved(raw, cwd: str) -> Path | None:
    if isinstance(raw, int):
        return None
    path = Path(os.fsdecode(os.fspath(raw)))
    if not path.is_absolute():
        path = Path(cwd) / path
    return path.resolve()


def _run(*suites) -> tuple[unittest.TestResult, str]:
    stream = io.StringIO()
    result = unittest.TextTestRunner(stream=stream, verbosity=2).run(
        unittest.TestSuite(suites))
    return result, stream.getvalue()


def _both_files():
    loader = unittest.defaultTestLoader
    return (loader.loadTestsFromModule(importlib.import_module(LIMIT_MODULE)),
            loader.loadTestsFromModule(importlib.import_module(AC18_MODULE)))


def _limit_test(name: str):
    module = importlib.import_module(LIMIT_MODULE)
    return unittest.defaultTestLoader.loadTestsFromName(
        f"FullSuiteProfileTimeoutTest.{name}", module)


def _component_form(ci_job: str) -> str:
    """Запись пульта формы (б): блок `test_profile` записи песочницы заменён
    компонентом `default` с теми же полями, `full_suite: ci` и `ci_job`.
    Пустой `install: []` компонент не принимает — у профиля он значит то же,
    что отсутствие поля, и в компонент не переносится."""
    head, _sep, profile = artel_target_entry().partition("    test_profile:\n")
    fields = "".join("  " + line for line in profile.splitlines(True)
                     if line.strip() != "install: []")
    return ("targets:\n" + head + "    components:\n      default:\n" + fields
            + "        full_suite: ci\n" + f"        ci_job: {ci_job}\n")


@pytest.mark.parametrize("form", ["test_profile", "component"])
def test_ac1_both_files_green_with_either_artel_entry_form(form, tmp_path):
    """Оба файла предела зелёные при записи пульта с `test_profile` и с компонентом.

    Форма `test_profile` — прогон без подмены `config.TARGETS`. Форма
    `component` строится из `artel_target_entry()`: блок `    test_profile:`
    заменён на `components:` → `default:` с теми же полями, `full_suite: ci`
    и случайным `ci_job`; файл подставлен как `config.TARGETS` на время
    прогона обоих файлов.

    Ловит мутацию: `setUp` модуля предела по-прежнему читает
    `config.TARGETS` — на форме с компонентом `targets.load()["artel"]` без
    `test_profile` (KeyError), предел 1500 не вставляется, тесты краснеют.
    """
    seed = random.randrange(1 << 30)
    print(f"зерно: {seed}")
    ci_job = f"suite-{random.Random(seed).randrange(10 ** 6)}"
    if form == "test_profile":
        result, log = _run(*_both_files())
    else:
        text = _component_form(ci_job)
        assert "    test_profile:\n" not in text, f"зерно: {seed}\n{text}"
        assert "        full_suite: ci\n" in text, f"зерно: {seed}\n{text}"
        path = tmp_path / "targets.yaml"
        path.write_text(text, encoding="utf-8")
        with mock.patch.object(config, "TARGETS", path):
            result, log = _run(*_both_files())
    assert result.testsRun > 0, f"зерно: {seed}\n{log}"
    assert result.wasSuccessful(), f"форма {form}, зерно: {seed}\n{log}"


def test_ac2_no_open_of_real_targets_yaml_during_both_files(tmp_path):
    """За прогон обоих файлов аудит-хук `open` не видит настоящего targets.yaml.

    Хук включён только на время прогона; сравнение — по разрешённому пути
    `config.ROOT / "targets.yaml"`. Самоконтроль: в том же окне читается
    контрольный временный файл через `Path.read_text` — хук обязан его
    увидеть.

    Ловит мутацию: чтение настоящего файла оставлено в одном из тестов —
    `setUp` читает `config.TARGETS` без подмены либо `test_ac18` читает
    `Path(__file__)…/"targets.yaml"` — в записи хука появляется путь
    настоящего targets.yaml.
    """
    seed = random.randrange(1 << 30)
    print(f"зерно: {seed}")
    real = (config.ROOT / "targets.yaml").resolve()
    control = tmp_path / f"control-{seed}.txt"
    control.write_text(f"контроль {seed}\n", encoding="utf-8")
    suites = _both_files()
    opens = _start_recording()
    try:
        control.read_text(encoding="utf-8")
        result, log = _run(*suites)
    finally:
        _stop_recording()
    paths = {p for p in (_resolved(raw, cwd) for raw, cwd in opens) if p}
    assert control.resolve() in paths, f"хук не видит открытий; зерно: {seed}"
    assert result.testsRun > 0, f"зерно: {seed}\n{log}"
    assert real not in paths, (
        f"открыт настоящий {real} за прогон; зерно: {seed}\n{log}")


@pytest.mark.parametrize("mutant", ["live_config", "constant_1500"])
def test_ac3_config_only_limit_reddens_limit_test(mutant):
    """Предел полного прогона, всегда взятый из настройки пульта, краснит тест предела.

    `project_profile.full_suite_limit` подменён функцией, отдающей
    `(config.FULL_SUITE_TIMEOUT_SEC, "config")` в момент вызова, либо
    константой `(1500, "config")`; тест предела модуля обязан упасть
    провалом проверки, а без подмены — пройти.

    Ловит мутацию: правка файла предела выбросила сверку предела и
    источника из профиля (`(1500, "профиль тестов проекта artel")`) —
    тест предела под подменой зеленеет.
    """
    def live_config(*_args, **_kwargs):
        return config.FULL_SUITE_TIMEOUT_SEC, "config"

    def constant_1500(*_args, **_kwargs):
        return 1500, "config"

    fake = {"live_config": live_config, "constant_1500": constant_1500}[mutant]
    result, log = _run(_limit_test(LIMIT_TEST))
    assert result.wasSuccessful(), f"без подмены тест предела красен:\n{log}"
    with mock.patch.object(project_profile, "full_suite_limit", fake):
        result, log = _run(_limit_test(LIMIT_TEST))
    assert result.testsRun == 1, log
    assert not result.errors, f"красен не проверкой, а ошибкой:\n{log}"
    assert result.failures, f"мутант {mutant} не краснит тест предела:\n{log}"


def test_ac4_value_check_skipped_reddens_refusal_test():
    """Разбор, пропускающий любое значение `full_suite_timeout_sec`, краснит тест отказов.

    `targets.load` подменён обёрткой: строка подполя вырезается из файла
    записей, остальное разбирается настоящим `load`, а сырое значение
    (целое, если читается целым, иначе строка) вставляется в
    `test_profile` записи без проверки. Без подмены тест отказов проходит,
    под подменой — падает провалом проверки.

    Ловит мутацию: правка файла предела выбросила перебор негодных
    значений (`0`, `-1`, строка, дробь, `true`) с ожиданием
    `TargetsError` — тест отказов под подменой зеленеет.
    """
    real_load = targets.load

    def skip_any_value_load():
        text = config.TARGETS.read_text(encoding="utf-8")
        found = re.search(r"(?m)^      full_suite_timeout_sec: (.*)\n", text)
        if found is None:
            return real_load()
        raw = found.group(1).strip()
        try:
            value = int(raw)
        except ValueError:
            value = raw
        with tempfile.TemporaryDirectory() as tmp:
            stripped = Path(tmp) / "targets.yaml"
            stripped.write_text(text.replace(found.group(0), "", 1),
                                encoding="utf-8")
            with mock.patch.object(config, "TARGETS", stripped):
                entries = real_load()
        entries["artel"]["test_profile"]["full_suite_timeout_sec"] = value
        return entries

    result, log = _run(_limit_test(REFUSAL_TEST))
    assert result.wasSuccessful(), f"без подмены тест отказов красен:\n{log}"
    with mock.patch.object(targets, "load", skip_any_value_load):
        result, log = _run(_limit_test(REFUSAL_TEST))
    assert result.testsRun == 1, log
    assert not result.errors, f"красен не проверкой, а ошибкой:\n{log}"
    assert result.failures, f"пропуск значения не краснит тест отказов:\n{log}"


def test_ac5_setup_reads_targets_source_and_ac18_delivers_two_texts():
    """`setUp` пишет текст подменённого `TARGETS_SOURCE`, а `test_ac18` подаёт через него два текста.

    (а) `TARGETS_SOURCE` модуля предела подменён записью песочницы со
    случайной меткой-комментарием и строкой поля предела; `setUp`
    экземпляра теста пишет во временный файл, подставленный как
    `config.TARGETS`, — в нём метка есть, строк `full_suite_timeout_sec`
    нет. (б) `setUp` класса обёрнут записью значения `TARGETS_SOURCE` в
    момент вызова; за прогон `test_ac18` записано ровно два разных текста,
    один из них — со строкой `      full_suite_timeout_sec: 1500`.

    Ловит мутацию: `setUp` строит текст сам и не читает `TARGETS_SOURCE`
    (метки нет в записанном файле) либо `test_ac18` подменяет то, что
    `setUp` не читает (`config.TARGETS`), — оба прохода гоняют один текст,
    вариант «с полем» до модуля не доходит.
    """
    seed = random.randrange(1 << 30)
    print(f"зерно: {seed}")
    module = importlib.import_module(LIMIT_MODULE)
    ac18 = importlib.import_module(AC18_MODULE)
    mark = f"# метка-{random.Random(seed).randrange(10 ** 9)}"
    source = ("targets:\n" + artel_target_entry().replace(
        "    test_profile:\n", f"    test_profile:\n{FIELD_LINE}\n", 1)
        + mark + "\n")
    with mock.patch.object(module, "TARGETS_SOURCE", source):
        case = module.FullSuiteProfileTimeoutTest(REFUSAL_TEST)
        case.setUp()
        try:
            written = config.TARGETS.read_text(encoding="utf-8")
        finally:
            case.doCleanups()
    assert mark in written, f"метки нет в записанном файле; зерно: {seed}"
    assert "full_suite_timeout_sec" not in written, (
        f"строка поля не вырезана; зерно: {seed}\n{written}")

    seen = []
    original = module.FullSuiteProfileTimeoutTest.setUp

    def recording_setup(self):
        seen.append(module.TARGETS_SOURCE)
        original(self)

    with mock.patch.object(module.FullSuiteProfileTimeoutTest, "setUp",
                           recording_setup):
        _run(unittest.defaultTestLoader.loadTestsFromName(
            "ProfileTimeoutAcceptanceTest."
            "test_ac18_profile_timeout_tests_pass_with_and_without_field",
            ac18))
    texts = set(seen)
    assert len(texts) == 2, f"setUp получил {len(texts)} разных текстов"
    assert any(FIELD_LINE in text.splitlines() for text in texts), (
        "ни один текст TARGETS_SOURCE не несёт строки поля предела 1500")
