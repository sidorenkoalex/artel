"""Формула защищённых путей понимает записи-маски со звёздочкой; проверка записи внешнего проекта отказывает маскам, которые формула не понимает.

Группа: долгоживущий
Красен до реализации: `config.is_protected_path` раскрывает только прежние формы `**/<имя>` и `**/<имя>/`, любую другую запись сверяет префиксом — `ci/**`, `vars*.yml`, `frontend/.env*` не защищают ни одного пути (AC-1..AC-3), ответы на записях-масках расходятся с `project_profile.mask_matches` (AC-5); `targets.check` не смотрит на значения `no_paths` — записи с `?`, `[`, `{` и с косой чертой в конце при звёздочке вне `**/<имя>/` проходят без отказа (AC-7, AC-8). Пары прежних форм и записей без звёздочки (AC-4) и записи, обязанные пройти проверку (AC-7, AC-8), держат действующее поведение и зелёны с рождения.

Формула и проверка записи вызываются напрямую, без песочницы: перечни
защищённых путей и записи внешнего проекта — литералы теста, настоящий
`targets.yaml` не читается. Ожидаемые ответы — литералы `parametrize` из
формулировки критериев; случайные пути (модуль `random`) — только в
проверках свойства «на любой глубине» и «одна формула», зерно печатается и
входит в текст провала.
"""
import random

import pytest

from orchestrator import config, project_profile, targets

pytestmark = pytest.mark.size("small")

ALPHABET = "abcdefghijklmnopqrstuvwxyz"
EXTERNAL = "vnesh"


def external_entry(no_paths: list) -> dict:
    """Минимальная запись внешнего проекта с полем `no_paths` сценария."""
    return {"forge": "github", "url": "http://localhost/vnesh",
            "base": config.MAIN_BRANCH, "token_slot": "vnesh-token",
            "no_paths": list(no_paths), "project_skills": [],
            "merge_gate": "operator"}


def word(rng: random.Random, size: int = 5) -> str:
    return "".join(rng.choice(ALPHABET) for _ in range(size))


# ---------------------------------------------------------------- AC-1..AC-3


@pytest.mark.parametrize("path, expected", [
    ("ci/a", True),
    ("ci/dev/.env.dist", True),
    ("cix/a", False),
    ("a/ci/b", False),
])
def test_ac1_ci_double_star_entry(path, expected):
    """Запись `ci/**` защищает пути под каталогом `ci/` и только их.

    Сценарий: перечень из одной записи `ci/**`; пути под `ci/` на глубине
    один и два — защищены; путь `cix/a` (общий префикс без косой черты) и
    `a/ci/b` (`ci` не в начале) — не защищены.

    Ловит мутацию: `**` в конце записи сверяется префиксом записи без
    звёздочек (`ci/` → `ci`) — `cix/a` признан защищённым; запись-маска
    сверяется префиксом, как сейчас, — `ci/a` не защищён; `**` раскрыт
    только на один сегмент — `ci/dev/.env.dist` не защищён.
    """
    assert config.is_protected_path(path, ("ci/**",)) is expected


def test_ac1_ci_double_star_covers_any_depth():
    """Запись `ci/**` покрывает пути под `ci/` на любой глубине.

    Сценарий: случайные пути `ci/<с1>/…/<сn>` глубиной от одного до шести
    сегментов (имена сегментов — из `random`, в том числе с точкой) — все
    защищены; те же пути с первым сегментом `ci<буквы>` — не защищены.

    Ловит мутацию: `**` раскрыт в фиксированное число сегментов (`[^/]*` или
    `[^/]*/[^/]*`) — пути глубже не защищены; хвостовой `**` переведён в
    префикс `ci` без косой черты — пути `ci<буквы>/…` защищены.
    """
    seed = random.randrange(1 << 30)
    print(f"зерно: {seed}")
    rng = random.Random(seed)
    for _ in range(40):
        depth = rng.randint(1, 6)
        tail = "/".join(word(rng) + rng.choice(("", ".py", ".env.dist"))
                        for _ in range(depth))
        inside = f"ci/{tail}"
        outside = f"ci{word(rng, 2)}/{tail}"
        assert config.is_protected_path(inside, ("ci/**",)), (
            f"зерно: {seed}; {inside} не защищён записью ci/**")
        assert not config.is_protected_path(outside, ("ci/**",)), (
            f"зерно: {seed}; {outside} защищён записью ci/**")


@pytest.mark.parametrize("path, expected", [
    ("vars.yml", True),
    ("vars-a.yml", True),
    ("a/vars-a.yml", False),
    ("vars-a.yaml", False),
])
def test_ac2_star_inside_segment_entry(path, expected):
    """Запись `vars*.yml`: звёздочка — любые символы внутри одного сегмента в корне.

    Сценарий: `vars.yml` (пустая подстановка) и `vars-a.yml` защищены;
    `a/vars-a.yml` (имя глубже корня) и `vars-a.yaml` (другой хвост) — нет.

    Ловит мутацию: запись-маска сверяется префиксом — `vars-a.yml` не
    защищён; звёздочка раскрыта в `.*` (через косую черту) или маска
    сверяется поиском, а не полным совпадением, — `a/vars-a.yml` или
    `vars-a.yaml` признаны защищёнными; звёздочка требует хотя бы один
    символ (`.+`) — `vars.yml` не защищён.
    """
    assert config.is_protected_path(path, ("vars*.yml",)) is expected


@pytest.mark.parametrize("entry, path, expected", [
    ("frontend/vite.config.*", "frontend/vite.config.js", True),
    ("frontend/vite.config.*", "frontend/sub/vite.config.js", False),
    ("frontend/.env*", "frontend/.env", True),
    ("frontend/.env*", "frontend/.env.local", True),
    ("harness/**", "harness/a.py", True),
])
def test_ac3_project_mask_entries(entry, path, expected):
    """Записи-маски вида `<каталог>/<имя>.config.*`, `<каталог>/.env*`, `<каталог>/**`.

    Сценарий: перечень из одной записи; файл конфигурации прямо в каталоге
    защищён, тот же файл во вложенном каталоге — нет; `.env` и
    `.env.local` под маской `.env*` защищены; файл под `harness/**` защищён.

    Ловит мутацию: запись-маска сверяется префиксом — ни один из путей с
    ожиданием `True` не защищён; звёздочка в конце сегмента пересекает
    косую черту — `frontend/sub/vite.config.js` защищён.
    """
    assert config.is_protected_path(path, (entry,)) is expected


# ----------------------------------------------------------------------- AC-4


@pytest.mark.parametrize("entry, path, expected", [
    ("**/conftest.py", "conftest.py", True),
    ("**/conftest.py", "a/b/conftest.py", True),
    ("**/conftest.py", "a/conftest.pyc", False),
    ("**/conftest.py", "conftest.py/x", False),
    ("**/conftest.py", "a/xconftest.py", False),
    ("**/.claude/", "a/.claude/x", True),
    ("**/.claude/", ".claude/x", True),
    ("**/.claude/", "a/.claude", False),
    ("**/.claude/", "a/x.claude/y", False),
    (".github/", ".github/workflows/ci.yml", True),
    (".github/", ".github", False),
    (".github/", "a/.github/x", False),
    ("CLAUDE.md", "CLAUDE.md", True),
    ("CLAUDE.md", "CLAUDE.mdX", True),
    ("CLAUDE.md", "a/CLAUDE.md", False),
])
def test_ac4_previous_forms_and_plain_entries_unchanged(entry, path, expected):
    """Прежние формы `**/<имя>`, `**/<имя>/` и записи без звёздочки отвечают как на `a3b4fc004`.

    Сценарий: пары (запись, путь) из критерия с ответами действующей
    функции литералами: `**/<имя>` — по последнему компоненту на любой
    глубине; `**/<каталог>/` — по компоненту-каталогу, за которым в пути
    идёт `/`; запись без звёздочки — началом пути.

    Ловит мутацию: прежняя форма ушла в семантику `mask_matches` — пара
    `**/.claude/` и `a/.claude/x` даёт `False`; сверка началом пути заменена
    точным равенством — пара `CLAUDE.md` и `CLAUDE.mdX` даёт `False`; запись
    без звёздочки сверяется маской с ведущим `**/` — `a/.github/x` или
    `a/CLAUDE.md` защищены.
    """
    assert config.is_protected_path(path, (entry,)) is expected


@pytest.mark.parametrize("entry, path, expected", [
    ("a?.yml", "a?.yml", True),
    ("a?.yml", "ab.yml", False),
    ("a[bc].yml", "a[bc].yml", True),
    ("a[bc].yml", "ab.yml", False),
    ("a[bc].yml", "ac.yml", False),
    ("a{b}.yml", "a{b}.yml", True),
    ("a{b}.yml", "ab.yml", False),
])
def test_ac4_plain_entry_special_chars_are_literal(entry, path, expected):
    """Запись без звёздочки с `?`, `[…]`, `{…}` сверяется началом пути, не шаблоном.

    Сценарий (требование 4, указание Оператора на гейте SPEC, замечание D1):
    путь, буквально равный записи, защищён; путь, который подошёл бы под
    запись как под шаблон glob (`?` — один символ, `[bc]` — класс, `{b}` —
    перечень), не защищён.

    Ловит мутацию: запись без звёздочки с `?`, `[` или `{` сверяется как шаблон (например, через `fnmatch`).
    """
    assert config.is_protected_path(path, (entry,)) is expected


# ----------------------------------------------------------------------- AC-5

# Записи-маски (со звёздочкой, не прежних форм) и пути: `**` в начале,
# середине и конце маски, `*` в начале и конце сегмента, путь глубже и
# мельче маски, символ `?` при звёздочке. Ожидаемый ответ здесь не задан:
# свойство — равенство ответов двух функций.
MASK_PAIRS = [
    ("ci/**", "ci/a"),
    ("ci/**", "ci/dev/.env.dist"),
    ("ci/**", "ci"),
    ("ci/**", "cix/a"),
    ("ci/**", "a/ci/b"),
    ("**/*.env", "a.env"),
    ("**/*.env", "x/y/a.env"),
    ("**/*.env", "x/a.env/b"),
    ("**/*.env", "x/a.envx"),
    ("**/a/b", "a/b"),
    ("**/a/b", "x/y/a/b"),
    ("**/a/b", "x/a/b/c"),
    ("**/a/b", "b"),
    ("**/a/b/", "x/a/b/c"),
    ("src/**/test_*.py", "src/test_a.py"),
    ("src/**/test_*.py", "src/x/y/test_a.py"),
    ("src/**/test_*.py", "src/x/a_test.py"),
    ("src/**/test_*.py", "other/src/test_a.py"),
    ("a/**/b/**/c*", "a/b/c"),
    ("a/**/b/**/c*", "a/x/b/y/z/cfg"),
    ("a/**/b/**/c*", "a/x/c"),
    ("*.yml", "a.yml"),
    ("*.yml", ".yml"),
    ("*.yml", "d/a.yml"),
    ("vars*", "vars"),
    ("vars*", "vars-a.yml"),
    ("vars*", "vars/a"),
    ("*conf*", "myconfig"),
    ("*conf*", "a/myconfig"),
    ("frontend/*/x", "frontend/a/x"),
    ("frontend/*/x", "frontend/x"),
    ("frontend/*/x", "frontend/a/b/x"),
    ("frontend/*/x", "frontend/a/x/y"),
    ("frontend/vite.config.*", "frontend/vite.config.js"),
    ("frontend/vite.config.*", "frontend/sub/vite.config.js"),
    ("harness/**", "harness/a.py"),
    ("harness/**", "harness/a/b/c/d.py"),
    ("a?*.yml", "a?b.yml"),
    ("a?*.yml", "axb.yml"),
    ("a[b]*.yml", "a[b]x.yml"),
    ("a[b]*.yml", "abx.yml"),
    ("a{b,c}*", "a{b,c}d"),
    ("a{b,c}*", "abd"),
    ("src/*/", "src/a/b"),
    ("**/node*/", "x/node1/y"),
]


@pytest.mark.parametrize("mask, path", MASK_PAIRS)
def test_ac5_mask_entry_answers_equal_mask_matches(mask, path):
    """На записи-маске `is_protected_path(path, (mask,))` отвечает как `mask_matches(mask, path)`.

    Сценарий: набор из 45 пар (запись-маска, путь) с крайними случаями —
    `**` в начале, середине и конце, `*` в начале и конце сегмента, путь
    глубже и мельче маски, `?`, `[`, `{` при звёздочке; ответы двух функций
    сравниваются попарно.

    Ловит мутацию: в `config` написана своя формула масок, расходящаяся с
    `mask_matches` на крае — ведущий `**/` требует хотя бы один каталог
    (`**/a/b` и `a/b`), `?` или `[` в маске со звёздочкой трактуются как
    шаблон (`a?*.yml` и `axb.yml`), `*` пересекает косую черту
    (`frontend/*/x` и `frontend/a/b/x`).
    """
    assert config.is_protected_path(path, (mask,)) is \
        project_profile.mask_matches(mask, path), f"{mask!r} / {path!r}"


def test_ac5_mask_pairs_cover_only_mask_entries():
    """Набор AC-5 не меньше 30 пар и состоит только из записей-масок.

    Сценарий: каждая запись набора содержит звёздочку и не прежней формы
    `**/<имя>` или `**/<имя>/` (имя — один компонент без звёздочки).

    Ловит мутацию: в набор попала прежняя форма (`**/.claude/`), на которой
    функции вправе расходиться, — равенство ответов на ней краснело бы
    исправной реализацией; набор усох меньше требуемых 30 пар.
    """
    assert len(MASK_PAIRS) >= 30
    for mask, _ in MASK_PAIRS:
        assert "*" in mask, mask
        rest = mask[3:].rstrip("/") if mask.startswith("**/") else None
        assert not (rest and "*" not in rest and "/" not in rest), mask


@pytest.mark.parametrize("path, expected", [
    ("a?b.yml", True),
    ("axb.yml", False),
])
def test_ac5_question_mark_with_star_is_literal(path, expected):
    """Запись `a?*.yml`: `?` при звёздочке — обычный символ, обе функции.

    Сценарий: путь `a?b.yml` (буквальный `?`, затем подстановка `b`) совпадает,
    путь `axb.yml` (`?` как «один символ») — нет; у `mask_matches` и у
    `is_protected_path` одинаково.

    Ловит мутацию: формула записи-маски построена на `fnmatch` или
    `glob`-семантике — `?` совпадает с `x`, `axb.yml` защищён.
    """
    assert project_profile.mask_matches("a?*.yml", path) is expected
    assert config.is_protected_path(path, ("a?*.yml",)) is expected


def test_ac5_random_paths_answers_equal():
    """На случайных путях ответы двух функций для записей-масок набора совпадают.

    Сценарий: для каждой записи-маски набора — случайные пути глубиной от
    одного до пяти сегментов из кусков самой маски (без звёздочек) и
    случайных букв; ответы `mask_matches` и `is_protected_path` равны.

    Ловит мутацию: своя формула `config` расходится с `mask_matches` на
    сочетании, которого нет в литеральном наборе (например, `**` в середине
    маски поглощает ноль сегментов не так, как `(?:[^/]*/)*`).
    """
    seed = random.randrange(1 << 30)
    print(f"зерно: {seed}")
    rng = random.Random(seed)
    masks = sorted({mask for mask, _ in MASK_PAIRS})
    for mask in masks:
        pieces = [p.replace("*", "") for p in mask.split("/")] + [""]
        for _ in range(15):
            depth = rng.randint(1, 5)
            path = "/".join(
                (rng.choice(pieces) + rng.choice(("", word(rng, 2), ".yml")))
                or word(rng, 3)
                for _ in range(depth))
            assert config.is_protected_path(path, (mask,)) is \
                project_profile.mask_matches(mask, path), (
                    f"зерно: {seed}; {mask!r} / {path!r}")


# ----------------------------------------------------------------- AC-7, AC-8


@pytest.mark.parametrize("value", ["a?.yml", "a[bc].yml", "a{b}.yml"])
def test_ac7_check_refuses_glob_chars_in_no_paths(value):
    """`targets.check` отказывает записи с `?`, `[` или `{` в элементе `no_paths`.

    Сценарий: минимальная запись внешнего проекта (словарь-литерал) с
    `no_paths: [<значение>]`; отказ `TargetsError` называет поле `no_paths`
    и само значение.

    Ловит мутацию: проверка значений `no_paths` не добавлена или ловит не
    все три символа (например, только `?`) — запись проходит без отказа;
    текст отказа не называет значение — его нет в тексте исключения.
    """
    with pytest.raises(targets.TargetsError) as caught:
        targets.check(EXTERNAL, external_entry([value]))
    text = str(caught.value)
    assert "no_paths" in text and value in text, text


@pytest.mark.parametrize("value", ["src/*/", "**/node*/", "**/a/b/"])
def test_ac8_check_refuses_dir_masks_matching_no_file(value):
    """`targets.check` отказывает записи-каталогу со звёздочкой вне `**/<имя>/` и `**/<несколько компонентов>/`.

    Сценарий: минимальная запись внешнего проекта с `no_paths: [<значение>]`
    — `src/*/`, `**/node*/`, `**/a/b/`; отказ `TargetsError` называет поле
    `no_paths` и само значение.

    Ловит мутацию: проверка отказывает только звёздочке вне `**/` и
    пропускает `**/node*/` или `**/a/b/` (смотрит лишь на префикс `**/`) —
    запись проходит без отказа; текст отказа без значения.
    """
    with pytest.raises(targets.TargetsError) as caught:
        targets.check(EXTERNAL, external_entry([value]))
    text = str(caught.value)
    assert "no_paths" in text and value in text, text


@pytest.mark.parametrize("value", ["ci/**", "**/.claude/", "ci/"])
def test_ac8_check_accepts_working_entries(value):
    """Записи `ci/**` (AC-7), `**/.claude/` и `ci/` (AC-8) проходят проверку без отказа.

    Сценарий: минимальная запись внешнего проекта с `no_paths: [<значение>]`
    — `targets.check` возвращается без исключения.

    Ловит мутацию: проверка отказывает любой звёздочке (`ci/**`), любой
    записи с `**/` и косой чертой в конце (`**/.claude/`) или любой записи с
    косой чертой в конце (`ci/`) — рабочая защита отвергнута.
    """
    targets.check(EXTERNAL, external_entry([value]))


def test_ac7_ci_double_star_entry_passes_check():
    """Запись внешнего проекта с `no_paths: [ci/**]` проходит `targets.check`.

    Сценарий: минимальная запись-литерал с единственной записью-маской
    `ci/**` — проверка без отказа; та же запись с добавленным `a?.yml`
    рядом с `ci/**` — отказ, называющий `a?.yml`.

    Ловит мутацию: проверка отказывает звёздочке как «маске, которую формула
    не понимает» — запись `ci/**` отвергнута; проверка смотрит только на
    первый элемент `no_paths` — `a?.yml` вторым элементом проходит.
    """
    targets.check(EXTERNAL, external_entry(["ci/**"]))
    with pytest.raises(targets.TargetsError, match=r"no_paths") as caught:
        targets.check(EXTERNAL, external_entry(["ci/**", "a?.yml"]))
    assert "a?.yml" in str(caught.value)
