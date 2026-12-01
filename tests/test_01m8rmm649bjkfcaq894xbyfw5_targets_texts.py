"""Цели и тексты долгоживущих тестов по перечню функций задачи: `long_lived_targets`, `long_lived_texts`, `criterion_files`, автогейт и допуск `plank-run` (ADR-0033 пп.7, 9; AC-1, AC-3, AC-5, AC-6).

Группа: долгоживущий
Красен до реализации: функций `acceptance.long_lived_targets`, `acceptance.long_lived_texts` и `guard.module_test_files` нет (`AttributeError`); `criterion_files` пропускает узел `путь::функция` (компонент ищется по шаблону имени, текст — с диска по пути с `::`); автогейт читает тексты целых файлов перечня файлов и не видит функций общего файла; `plank-run` отказывает идентификатору перечня функций и узлу файла модуля.

Стенд — песочница переходов на настоящем git задачи Т5
(`FunctionsSandbox` из
`tests/test_01m8q3y2vwrmr3qrsp3rkvebe4_manifest_boundaries.py`: пульт со
ссылкой документов, bare `origin`, рабочая копия кодовой ветки; база
`main` несёт общий файл `tests/test_shared.py` с тремя функциями без
`test_ac2_`). Держит связку «дерево лока (перечень файлов и перечень
функций) — голова кодовой ветки — публичные функции чтения»; переходы
автогейта — через `fsm.cmd_advance` из `review` с политикой `auto`
гейта приёмки и без полного набора (`config.CANARY_SKIP_FULL_SUITE`).
Лок кладёт тест сам: коммит перечней в ссылку документов и
`tests_locked_sha` на её голову; суммы функций — `guard.
long_lived_function_digests` (правило Т5, уже в main).

Общий файл `S` на голове ветки собирается тестом: функции задачи и
функции других задач, значения и имена — от зерна `random` (зерно
печатается и входит в текст провала). Сбой чтения — подмена
`gitcmd.show` на одном пути, остальные чтения идут в настоящий git.

Зелёны и до реализации, держат прежнее поведение: чужая пометка в общем
файле не мешает автогейту (AC-5) и прежний отказ `plank-run` задаче
внешнего проекта (AC-6). Провалидировано временным стабом реализации
(снят, не закоммичен): все тесты файла зелёные.
"""
import dataclasses
import hashlib
import re

import pytest

from orchestrator import config, fsm, gates, plank_run, project_profile, runner, store
from orchestrator import acceptance
from orchestrator.advance_gates import acceptance as acceptance_gates
from scripts import guard
from tests.fixtures import _sandbox
from tests.test_01m8q3y2vwrmr3qrsp3rkvebe4_manifest_boundaries import (
    SHARED, FunctionsSandbox, own_source, word)
from tests.test_long_lived_transitions import REVIEW_APPROVED

pytestmark = pytest.mark.size("medium")

S = SHARED
NOT_READ = "не прочитан"
AUTOGATE_REFUSED = "автогейт acceptance не пройден"

S_HEAD = '''"""Общий файл модуля песочницы: функции задачи и функции других задач."""


def keep(fn):
    """Декоратор-пустышка."""
    return fn


MODULE_VALUE = {value}
'''

FUNCTION = '''

def {name}():
    """Функция {owner}."""
    value = {value}
    assert value == {value}
'''

CLASS_HEAD = '''

class {cls}:
    """Класс общего файла."""
'''

METHOD = '''
    def {name}(self):
        """Метод {owner}."""
        value = {value}
        assert value == {value}
'''


@pytest.fixture
def box():
    """Стенд FunctionsSandbox после setUp."""
    yield from _sandbox(FunctionsSandbox)


def function(box, name: str, owner: str = "задачи") -> str:
    return FUNCTION.format(name=name, owner=owner, value=box.rng.randint(1, 999))


def method(box, name: str, owner: str = "задачи") -> str:
    return METHOD.format(name=name, owner=owner, value=box.rng.randint(1, 999))


def head(box) -> str:
    return S_HEAD.format(value=box.rng.randint(1, 999))


def digests(path: str, text: str) -> dict[str, str]:
    found, reason = guard.long_lived_function_digests(path, text.encode("utf-8"))
    assert found is not None, f"фикстура: {reason}"
    return found


def functions_manifest(path_texts: dict[str, str], idents) -> str:
    """Текст перечня функций из сумм функций файлов `path_texts`, только
    идентификаторы `idents`."""
    found: dict[str, str] = {}
    for path, text in path_texts.items():
        found.update(digests(path, text))
    return guard.render_long_lived_functions_manifest(
        {ident: found[ident] for ident in idents})


def file_sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def function_text(source: str, qualname: str) -> str:
    """Строки функции `qualname` файла `source` по правилу Т5: от первого
    декоратора (без декораторов — от `def`) по `end_lineno` включительно."""
    node = guard.qualified_test_methods(source)[qualname]
    start = node.decorator_list[0].lineno if node.decorator_list else node.lineno
    return "".join(source.splitlines(keepends=True)[start - 1:node.end_lineno])


def line_of(source: str, needle: str) -> int:
    """Номер (от 1) единственной строки файла, равной `needle`."""
    found = [n for n, line in enumerate(source.splitlines(), start=1) if line == needle]
    assert len(found) == 1, f"фикстура: строка «{needle}» встречается {len(found)} раз"
    return found[0]


def names_line(reason: str, number: int) -> bool:
    """Причина называет номер строки: число отдельным токеном, без хешей
    (суммы и sha в причине могут случайно нести те же цифры)."""
    cleaned = re.sub(r"[0-9a-f]{7,}", " ", reason)
    return re.search(rf"(?<!\d){number}(?!\d)", cleaned) is not None


def fail_show_for(monkeypatch, path: str) -> None:
    """`gitcmd.show` отдаёт сбой чтения `(None, причина)` для `path` при
    любом имени ревизии; прочие пути — настоящий git."""
    real = acceptance_gates.gitcmd.show

    def show(branch, rel, *args, **kwargs):
        if rel == path:
            return None, f"подменённый сбой чтения {rel}"
        return real(branch, rel, *args, **kwargs)

    monkeypatch.setattr(acceptance_gates.gitcmd, "show", show)


def targets(box):
    return acceptance_gates.long_lived_targets(box.TASK, box.row(), config.DEFAULT_TARGET)


def texts(box):
    return acceptance_gates.long_lived_texts(box.TASK, box.row(), config.DEFAULT_TARGET)


def ac1_scene(box):
    """Файл задачи `A` с двумя функциями и общий файл `S` с функцией модуля
    `test_f`, методом `TestC::test_m` и функциями других задач; ветка
    закоммичена. Возвращает (текст A, текст S, идентификаторы)."""
    a_text = own_source([word(box.rng), word(box.rng)])
    s_text = (head(box)
              + function(box, f"test_ac1_{word(box.rng)}", "другой задачи")
              + function(box, "test_f")
              + CLASS_HEAD.format(cls="TestC")
              + method(box, "test_m")
              + method(box, f"test_{word(box.rng)}", "другой задачи")
              + function(box, f"test_ac1_{word(box.rng)}", "другой задачи"))
    box.wt_commit({box.own: a_text, S: s_text})
    f_ident, m_ident = f"{S}::test_f", f"{S}::TestC::test_m"
    return a_text, s_text, (f_ident, m_ident)


# ---------------------------------------------------------------- AC-1

def test_ac1_targets_and_texts_with_shared_functions(box):
    """Лок с перечнем файлов `[A]` и перечнем функций (две функции `A`, `S::test_f`, `S::TestC::test_m`) — цели и тексты без остального `S`.

    Сценарий: на голове ветки `A` (свой файл задачи) и `S` (общий
    файл, кроме функций задачи несёт функции других задач, класс и
    модульный код). `long_lived_targets` — ровно `A`, `S::test_f`,
    `S::TestC::test_m` отсортированным списком и пустая причина;
    `long_lived_texts` — весь текст `A` и строки двух функций `S`
    (метод — со своими строками класса), без прочего текста `S`.

    Ловит мутацию: `S` целиком в целях или текстах (файл перечня функций
    дан как цель/текст файла); функции `A` повторены узлами рядом с
    самим `A`; текст функции вырезан не по правилу Т5 (без хвоста тела
    или с соседней функцией).
    """
    a_text, s_text, (f_ident, m_ident) = ac1_scene(box)
    a_idents = sorted(digests(box.own, a_text))
    assert len(a_idents) == 2, box.note("фикстура: две функции A")
    box.lock({box.own: file_sha(a_text)},
             functions_manifest({box.own: a_text, S: s_text},
                                [*a_idents, f_ident, m_ident]))

    assert targets(box) == (sorted([box.own, f_ident, m_ident]), ""), box.note()

    pairs, reason = texts(box)
    assert reason == "" and pairs is not None, box.note(reason)
    got = dict(pairs)
    assert len(pairs) == len(got), box.note(f"повтор целей в текстах: {pairs}")
    assert set(got) == {box.own, f_ident, m_ident}, box.note(f"{sorted(got)}")
    assert got[box.own] == a_text, box.note("текст A не равен файлу")
    for ident, qualname in ((f_ident, "test_f"), (m_ident, "TestC::test_m")):
        expected = function_text(s_text, qualname)
        assert got[ident].rstrip("\n") == expected.rstrip("\n"), \
            box.note(f"{ident}: {got[ident]!r}")
        assert "MODULE_VALUE" not in got[ident], box.note(f"{ident}: модульный код S")
        assert "другой задачи" not in got[ident], box.note(f"{ident}: чужая функция S")


def test_ac1_without_function_manifest_targets_are_file_keys(box):
    """Лок без перечня функций — цели равны ключам перечня файлов, тексты — тексты этих файлов.

    Сценарий: на голове ветки один или два файла задачи и общий файл;
    лок — перечень файлов задачи, файла перечня функций в дереве лока
    нет (лок до Т5).

    Ловит мутацию: ответ «перечня функций нет» трактуется как ошибка
    (`(None, причина)`) или как пустой перечень целей.
    """
    names = [box.own] + ([f"tests/test_{box.TASK.lower()}_beta.py"]
                         if box.rng.random() < 0.5 else [])
    files = {name: own_source([word(box.rng)]) for name in names}
    s_text = (head(box) + function(box, "test_f")
              + function(box, f"test_ac1_{word(box.rng)}", "другой задачи"))
    box.wt_commit({**files, S: s_text})
    box.lock({name: file_sha(text) for name, text in files.items()}, None)

    assert targets(box) == (sorted(files), ""), box.note()
    pairs, reason = texts(box)
    assert reason == "" and pairs is not None, box.note(reason)
    assert dict(pairs) == files, box.note(f"{sorted(dict(pairs))}")


def test_ac1_broken_function_manifest_is_error_for_both(box):
    """Испорченный перечень функций в дереве лока — `(None, причина)` у `long_lived_targets` и у `long_lived_texts`.

    Ловит мутацию: ошибка чтения перечня функций трактуется как «функций
    нет» — цели и тексты отдаются по одному перечню файлов.
    """
    a_text, _s_text, _ = ac1_scene(box)
    box.lock({box.own: file_sha(a_text)}, f"мусор {word(box.rng)}\n")

    for name, call in (("long_lived_targets", targets), ("long_lived_texts", texts)):
        value, reason = call(box)
        assert value is None, box.note(f"{name}: {value}")
        assert reason, box.note(f"{name}: пустая причина")


def test_ac1_missing_function_is_read_error_naming_identifier(box):
    """Перечень функций несёт `S::test_gone`, которой в `S` на голове нет, — `long_lived_texts` даёт `(None, причина)` с этим идентификатором.

    Ловит мутацию: отсутствующая функция перечня молча пропускается —
    тексты отдаются без неё.
    """
    a_text, s_text, (f_ident, _m) = ac1_scene(box)
    gone = f"{S}::test_gone"
    listed = functions_manifest({box.own: a_text, S: s_text}, [f_ident])
    listed = guard.render_long_lived_functions_manifest(
        {**guard.parse_long_lived_functions_manifest(listed)[0],
         gone: hashlib.sha256(word(box.rng).encode()).hexdigest()})
    box.lock({box.own: file_sha(a_text)}, listed)

    pairs, reason = texts(box)

    assert pairs is None, box.note(f"{pairs}")
    assert gone in reason, box.note(reason)


def test_ac1_unread_file_is_error_naming_path(box, monkeypatch):
    """`gitcmd.show` отдаёт сбой чтения для пути `A` — `long_lived_texts` даёт `(None, причина)` с путём `A` и словами «не прочитан».

    Ловит мутацию: сбой чтения файла перечня пропущен (тексты без `A`)
    или причина не называет файл.
    """
    a_text, s_text, (f_ident, m_ident) = ac1_scene(box)
    box.lock({box.own: file_sha(a_text)},
             functions_manifest({S: s_text}, [f_ident, m_ident]))
    fail_show_for(monkeypatch, box.own)

    pairs, reason = texts(box)

    assert pairs is None, box.note(f"{pairs}")
    assert box.own in reason and NOT_READ in reason, box.note(reason)


# ---------------------------------------------------------------- AC-3

def artel_profile():
    profile = project_profile.decide(config.DEFAULT_TARGET).profile
    assert profile is not None and profile.long_lived_dir, "фикстура: профиль артели"
    return profile


def problem_field() -> str:
    """Имя нового поля `CriterionFile` — последнее в списке полей."""
    name = dataclasses.fields(acceptance_gates.CriterionFile)[-1].name
    assert name != "green", "у CriterionFile нет нового поля после green"
    return name


def ac3_scene(box):
    """`S` на голове ветки — функция другой задачи `test_ac1_…` и функция
    задачи `test_ac2_…`; диск рабочей копии несёт незакоммиченную правку
    `S`, где у функции задачи номер 3. Возвращает узел функции задачи."""
    own_name = f"test_ac2_{word(box.rng)}"
    s_text = (head(box)
              + function(box, f"test_ac1_{word(box.rng)}", "другой задачи")
              + function(box, own_name))
    box.wt_commit({S: s_text})
    (box.wt / S).write_text(s_text.replace(own_name, own_name.replace(
        "test_ac2_", "test_ac3_")), encoding="utf-8")
    return f"{S}::{own_name}"


def criterion_files(box, tmp_path, profiles, node):
    return acceptance_gates.criterion_files(
        box.TASK, tmp_path, box.wt, project_profile.plank_rule(config.DEFAULT_TARGET),
        profiles, [node], config.DEFAULT_TARGET)


def test_ac3_node_numbers_from_function_text_on_run_tree_head(box, tmp_path):
    """Узел функции задачи в общем файле — элемент с номерами ровно `{2}` и компонентом, чей долгоживущий каталог содержит `S`.

    Сценарий: `run_cwd` — рабочая копия на голове ветки задачи; в `S`
    на голове функция другой задачи `test_ac1_…` и функция задачи
    `test_ac2_…`; в `main` (база) функции задачи нет; на диске рабочей
    копии незакоммиченная правка переименовала функцию задачи в
    `test_ac3_…`. `criterion_files` с `long_lived=[узел]` даёт элемент
    узла с номерами `{2}` и этим компонентом; номера 1 нет ни у одного
    элемента; элементов с проблемой нет.

    Ловит мутацию: номера считаются по всему тексту `S` (1 попадает);
    узел пропущен (компонент ищется по шаблону имени файла, текст
    читается с диска по пути с `::`); текст читается с диска рабочей
    копии (номер 3) или не с головы дерева прогона (в `main` функции нет).
    """
    node = ac3_scene(box)
    profile = artel_profile()

    files = criterion_files(box, tmp_path, [profile], node)

    field = problem_field()
    own = [f for f in files if node in (f.rel, f.name) or node in f"{f.rel} {f.name}"]
    assert own, box.note(f"узла нет в файлах критерия: {files}")
    assert any(f.numbers == frozenset({2}) and f.profile == profile
               and not getattr(f, field) for f in own), box.note(f"{own}")
    assert all(1 not in f.numbers for f in files), box.note(f"{files}")
    assert not any(getattr(f, field) for f in files), box.note(f"{files}")


@pytest.mark.parametrize("case", ["компонента нет", "текст не прочитан"])
def test_ac3_node_problem_not_silently_dropped(box, tmp_path, monkeypatch, case):
    """Узел без компонента или с непрочитанным текстом — элемент с проблемой, `branch_criterion_problems` её называет.

    Сценарий: (а) `profiles`, где ни у одного компонента долгоживущий
    каталог не содержит `S`; (б) `gitcmd.show` для пути `S` при любом
    имени ревизии отдаёт сбой чтения. Результат `criterion_files` несёт
    элемент, у которого новое (последнее) поле `CriterionFile` непусто и
    называет узел; `branch_criterion_problems` на этом результате без
    записей прогона — непустой список, проблема называет узел.

    Ловит мутацию: узел с проблемой молча выпадает из результата;
    тексты читаются не через `gitcmd.show` (подменённый сбой не виден);
    проблема элемента не попадает в находки проверки ветки.
    """
    node = ac3_scene(box)
    profile = artel_profile()
    if case == "компонента нет":
        profiles = [dataclasses.replace(
            profile, long_lived_dir=f"{word(box.rng)}/{word(box.rng)}")]
    else:
        profiles = [profile]
        fail_show_for(monkeypatch, S)

    files = criterion_files(box, tmp_path, profiles, node)

    field = problem_field()
    flagged = [f for f in files if getattr(f, field)]
    assert flagged, box.note(f"{case}: элемента с проблемой нет: {files}")
    assert any(node in str(getattr(f, field)) for f in flagged), box.note(f"{flagged}")
    problems = acceptance_gates.branch_criterion_problems(files, {})
    assert problems, box.note(f"{case}: находок нет")
    assert any(node in p for p in problems), box.note(f"{problems}")


# ---------------------------------------------------------------- AC-5

def autogate_scene(box, own_body: str, other_body: str = "") -> tuple[str, str]:
    """`S` на голове ветки: функция другой задачи (с `other_body` в теле)
    и функция задачи `own_body` целиком; лок — пустой перечень файлов и
    перечень функций из одной функции задачи. Возвращает (текст S,
    идентификатор)."""
    own_name = re.search(r"def (test_\w+)\(", own_body).group(1)
    other = FUNCTION.format(name=f"test_ac1_{word(box.rng)}", owner="другой задачи",
                            value=box.rng.randint(1, 999))
    if other_body:
        other = other.replace("    value =", f"{other_body}\n    value =", 1)
    s_text = head(box) + other + own_body
    box.wt_commit({S: s_text})
    ident = f"{S}::{own_name}"
    box.lock({}, functions_manifest({S: s_text}, [ident]))
    return s_text, ident


def own_with_marker(box, marker_line: str, decorated: bool = False) -> tuple[str, str]:
    """Функция задачи с пометкой на строке тела (или между декоратором и
    `def`); возвращает (текст функции, имя)."""
    name = f"test_ac2_{word(box.rng)}"
    value = box.rng.randint(1, 999)
    if decorated:
        body = (f"\n\n@keep\n{marker_line}\ndef {name}():\n"
                f"    \"\"\"Функция задачи.\"\"\"\n    value = {value}\n"
                f"    assert value == {value}\n")
    else:
        body = (f"\n\ndef {name}():\n    \"\"\"Функция задачи.\"\"\"\n"
                f"{marker_line}\n    value = {value}\n    assert value == {value}\n")
    return body, name


def advance_review_autogate(box, monkeypatch) -> str:
    """`review -> acceptance` настоящим `fsm.cmd_advance` с политикой
    `auto` гейта приёмки; полный набор пропущен
    (`config.CANARY_SKIP_FULL_SUITE`), guard артефакта — проход."""
    box.artifact_commit({"REVIEW.md": REVIEW_APPROVED.format(task=box.TASK)},
                        "REVIEW approved")
    box.set_row(state="review", reviewed_iter=0)
    real_policy = gates.policy
    monkeypatch.setattr(gates, "policy",
                        lambda gate: gates.AUTO if gate == "acceptance" else real_policy(gate))
    monkeypatch.setattr(fsm, "guard_refuses", lambda *a, **k: False)
    monkeypatch.setattr(config, "CANARY_SKIP_FULL_SUITE", True)
    return box.advance()


def autogate_refusals(box) -> list[str]:
    return box.journal_rows(AUTOGATE_REFUSED)


@pytest.mark.parametrize("decorated", [False, True])
def test_ac5_manual_marker_in_own_shared_function_blocks_autogate(box, monkeypatch, decorated):
    """Пометка `# AC-2: manual` с колонки 0 в функции задачи общего файла (в теле или между декоратором и `def`) — автогейт не одобряет приёмку и называет критерий 2.

    Сценарий: `S` на голове — функция другой задачи и функция задачи
    `test_ac2_…`, пометка на строке тела функции задачи (или на строке
    между `@keep` и `def`); лок — пустой перечень файлов и перечень
    функций из функции задачи. `review -> acceptance` с автогейтом:
    задача остаётся в `acceptance`, отказ автогейта называет `AC-2`.

    Ловит мутацию: функции общего файла автогейт не читает (тексты — только
    файлы перечня файлов); пометка между декоратором и `def` теряется
    (текст функции — от строки `def`).
    """
    body, _name = own_with_marker(box, "# AC-2: manual — проверит Оператор", decorated)
    autogate_scene(box, body)

    out = advance_review_autogate(box, monkeypatch)

    assert box.state() == "acceptance", box.note(out)
    refusals = autogate_refusals(box)
    assert refusals and "AC-2" in refusals[-1], box.note(f"{refusals}\n{out}")


def test_ac5_marker_in_foreign_shared_function_does_not_affect_autogate(box, monkeypatch):
    """Та же пометка в функции другой задачи общего файла — автогейт её не видит и проходит.

    Сценарий: `S` — функция другой задачи с `# AC-2: manual` на строке
    тела и чистая функция задачи; лок — перечень функций из функции
    задачи. `review -> acceptance` с автогейтом доходит до
    `merge_gate`, отказа автогейта нет.

    Ловит мутацию: пометки берутся из текста всего общего файла — чужая
    пометка блокирует приёмку задачи.
    """
    name = f"test_ac2_{word(box.rng)}"
    autogate_scene(box, function(box, name), other_body="# AC-2: manual — чужая пометка")

    out = advance_review_autogate(box, monkeypatch)

    assert autogate_refusals(box) == [], box.note(out)
    assert box.state() == "merge_gate", box.note(out)


@pytest.mark.parametrize("decorated", [False, True])
def test_ac5_indented_marker_is_source_error(box, monkeypatch, decorated):
    """Пометка `    # AC-2: manual` с отступом в функции задачи общего файла — `long_lived_texts` даёт `(None, причина)` с идентификатором и номером строки, автогейт не одобряет приёмку.

    Сценарий: пометка с отступом на строке тела функции задачи (или
    между декоратором и `def`). `long_lived_texts` — `(None, причина)`,
    причина называет `S::<функция>` и номер строки пометки в файле `S`;
    `review -> acceptance` с автогейтом оставляет задачу в `acceptance`
    с отказом автогейта.

    Ловит мутацию: пометка с отступом пропускается (текст функции отдан,
    автогейт проходит); причина не называет функцию или строку; строка
    между декоратором и `def` не проверяется.
    """
    marker = "    # AC-2: manual — с отступом"
    body, _name = own_with_marker(box, marker, decorated)
    s_text, ident = autogate_scene(box, body)
    number = line_of(s_text, marker)

    pairs, reason = texts(box)

    assert pairs is None, box.note(f"{pairs}")
    assert ident in reason, box.note(reason)
    assert names_line(reason, number), box.note(f"строка {number}: {reason}")

    out = advance_review_autogate(box, monkeypatch)

    assert box.state() == "acceptance", box.note(out)
    assert autogate_refusals(box), box.note(out)


# ---------------------------------------------------------------- AC-6

def module_file(box) -> str:
    return f"tests/test_{word(box.rng)}.py"


def refusal(box, arg: str) -> str:
    return plank_run.request_file_refusal(store.db(), box.TASK, arg)


def test_ac6_request_accepts_function_identifier_and_module_node(box):
    """`request_file_refusal` — пустая строка для идентификатора перечня функций задачи и для узла файла модуля из зон задачи.

    Сценарий: лок задачи артели несёт перечень функций с функцией
    задачи в `S`; зоны задачи называют файл модуля
    `tests/test_<слово>.py` среди прочих путей. Аргумент — идентификатор
    перечня (допуск), узел `<файл модуля>::test_<слово>` (допуск);
    путь `tests/test_<другое слово>.py`, не названный в зонах и не свой
    по шаблону имени, — прежний отказ с именем файла.

    Ловит мутацию: `plank-run` допускает только свой файл по шаблону
    имени — идентификатор перечня функций и узел файла модуля отклонены;
    файл модуля признаётся по каталогу зоны (`tests/`) — чужой путь
    допущен.
    """
    name = f"test_ac2_{word(box.rng)}"
    _s_text, ident = autogate_scene(box, function(box, name))
    module = module_file(box)
    box.set_row(zones=", ".join(["orchestrator/fsm.py", module, "tests/"]))
    stranger = module_file(box)

    assert refusal(box, ident) == "", box.note(ident)
    assert refusal(box, f"{module}::test_{word(box.rng)}") == "", box.note(module)
    text = refusal(box, stranger)
    assert text and stranger in text, box.note(f"{stranger}: {text!r}")


def test_ac6_external_project_keeps_former_refusal(box):
    """Задача внешнего проекта с тем же файлом модуля в зонах — прежний отказ.

    Сценарий: задача переведена во вымышленный внешний проект с профилем
    тестов артели; зоны называют `tests/test_<слово>.py`. Узел этого
    файла — отказ с его именем.

    Ловит мутацию: допуск файла модуля и перечня функций дан любому
    проекту, а не только артели.
    """
    box.as_external()
    module = module_file(box)
    box.set_row(zones=module)

    text = refusal(box, f"{module}::test_{word(box.rng)}")

    assert text and module in text, box.note(text)


def test_ac6_cmd_plank_run_runs_function_identifier_without_plank(box, monkeypatch):
    """`cmd_plank_run` с идентификатором перечня функций задачи проходит без отказа и без выкладки планки и исполняет этот узел.

    Сценарий: лок с перечнем функций (функция задачи в `S`); процесс —
    не шаг роли; раннер `acceptance.run_plank` — наблюдатель, который
    запоминает цели и отвечает «1 passed». Команда не выходит отказом,
    раннер вызван один раз с целью — ровно идентификатором, каталог
    задачи в рабочей копии не выложен.

    Ловит мутацию: `cmd_plank_run` не передаёт `t` в `_long_lived_arg`
    или не признаёт идентификатор перечня — отказ «файла нет в планке»;
    узел функции заменён файлом целиком.
    """
    name = f"test_ac2_{word(box.rng)}"
    _s_text, ident = autogate_scene(box, function(box, name))
    calls = []

    def observed(targets_arg, cwd, *args, **kwargs):
        calls.append(list(targets_arg))
        return 0, "1 passed"

    monkeypatch.setattr(acceptance, "run_plank", observed)
    monkeypatch.setattr(runner, "in_role_environment", lambda env=None: False)
    own_dir = box.wt / "tasks" / box.TASK

    try:
        plank_run.cmd_plank_run(box.TASK, ident)
    except SystemExit as exc:
        pytest.fail(box.note(f"отказ plank-run: {exc}"))

    assert calls == [[ident]], box.note(f"{calls}")
    assert not own_dir.exists(), box.note("планка выложена")
