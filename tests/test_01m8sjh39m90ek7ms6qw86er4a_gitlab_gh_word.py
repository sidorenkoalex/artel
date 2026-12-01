"""«gh» в строках `doctor` записи GitLab — только отдельным словом: правило `github_word_found` и две функции файла строк GitLab, сверяющие тем же правилом.

Группа: долгоживущий
Красен до реализации: функции `test_ac10_gitlab_data_gives_ok_without_github_words` и `test_ac13_project_token_gitlab` файла строк GitLab ищут «gh:»/«gh» подстрокой — на зерне 235903366 (база `base-ymygh`) первая краснеет, а вторая зеленеет при подменённом тексте строки токена, где «gh» есть только внутри имени проекта (AC-2, AC-4); правило AC-1 и отказ на «(gh: отказ)» (AC-3) зелены с рождения — правило живёт в этом файле, а подстрока уже ловит «gh:» после скобки.

Правило «слово отдельно» (`github_word_found`) — функция этого модуля:
левая граница — начало текста либо символ не буква, не цифра, не `_`; для
слова, оканчивающегося на букву, то же справа. Старый файл строк GitLab
импортируется модулем — его тесты не собираются здесь второй раз; фикстуры
`pult`, `hosting`, `gh_spy` взяты из него импортом по именам. Связка, которую
держат тесты AC-2…AC-4: «тестовая функция старого файла — песочница
`initialized_tmp_root` — `doctor.project_entry_checks` — подменённый `forge`».
"""
import random
import re

import pytest

import tests.test_01m6ezxvfgh5z2876xwmqg35fp_gitlab_doctor_lines as old
from orchestrator import doctor, forge
from orchestrator.doctor import project_checks
from tests.test_01m6ezxvfgh5z2876xwmqg35fp_gitlab_doctor_lines import gh_spy, hosting, pult  # noqa: F401

pytestmark = pytest.mark.size("medium")

CI_BASE_SEED = 235903366
SEED_ATTEMPTS = 1000
FILLED = ("слот заполнен", "ok")


def github_word_found(word: str, detail: str) -> bool:
    """`word` стоит в `detail` отдельным словом: слева — начало текста либо
    символ не буква, не цифра, не `_`; для `word`, оканчивающегося на букву,
    то же справа."""
    right = r"(?!\w)" if word[-1:].isalpha() else ""
    return re.search(rf"(?<!\w){re.escape(word)}{right}", detail) is not None


# --- AC-1 ---

@pytest.mark.parametrize("word,detail,found", [
    ("gh:", "токен проекта читает конвейер ветки base-ymygh: итог green", False),
    ("gh:", "pghx: ok", False),
    ("gh:", "gh: Bad credentials (HTTP 401)", True),
    ("gh:", "skip — gh: Bad credentials", True),
    ("gh:", "(gh: отказ)", True),
    ("gh:", "итог (gh: отказ)", True),
    ("gh:", "base-ymygh: итог", False),
    ("gh", "сверка с токеном gh Оператора не делалась", True),
    ("gh", "токен gh отличен", True),
    ("gh", "слот pxghabcd-token заполнен", False),
    ("gh", "ghx токен", False),
])
def test_ac1_github_word_found_cases(word, detail, found):
    """Случаи критерия: хвост имени и «gh» перед буквой — не находка; начало текста, пробел и скобка — находка.

    Сценарий: `github_word_found` на строках критерия AC-1 для «gh:» и «gh».

    Ловит мутацию: правило сведено к подстроке (`word in detail` — «base-ymygh:»
    и «pxghabcd» станут находкой); левая граница требует пробела (начало
    текста и «(gh:» — не находка); правая граница снята («ghx токен» —
    находка).
    """
    assert github_word_found(word, detail) is found, f"{word!r} в {detail!r}"


def test_ac1_github_word_found_random_words():
    """Случайные слова из букв сцены: «gh» в хвосте или середине имени — не находка, после разделителя — находка.

    Сценарий: при каждом запуске порождаются имена ветки из `old.LETTERS`
    со вставленным «gh» внутри (буква слева и справа) и в хвосте перед «:»;
    те же «gh:»/«gh» после пробела, скобки, дефиса и в начале текста.

    Ловит мутацию: подстрочная проверка (имя с «gh» внутри — находка);
    граница слева только по пробелу (скобка и дефис — не находка); правая
    граница снята («gh» перед буквой — находка).
    """
    seed = random.randrange(1 << 30)
    print(f"зерно: {seed}")
    rng = random.Random(seed)
    for _ in range(50):
        left = old.word(rng, "", rng.randint(1, 6))
        right = old.word(rng, "", rng.randint(1, 6))
        sep = rng.choice(" (-—/=")
        note = f"зерно: {seed}; {left!r} {right!r} {sep!r}"
        assert not github_word_found("gh:", f"ветка base-{left}gh: итог"), note
        assert not github_word_found("gh", f"имя p{left}gh{right} проекта"), note
        assert not github_word_found("gh", f"токен{sep}gh{right}"), note
        assert github_word_found("gh:", f"{left}{sep}gh: отказ"), note
        assert github_word_found("gh:", f"gh: {left}"), note
        assert github_word_found("gh", f"{left}{sep}gh{sep}{right}"), note
        assert github_word_found("gh", f"{left} gh"), note


# --- AC-2 ---

def test_ac2_old_ac10_green_on_base_ending_with_gh(hosting, gh_spy):
    """Зерно 235903366 (база `base-ymygh`, «…ymygh:» в тексте `project-ci-token`) — тест AC-10 старого файла зелёный.

    Сценарий: фикстуры старого файла, вызов
    `test_ac10_gitlab_data_gives_ok_without_github_words` с зерном 235903366.

    Ловит мутацию: проверка «gh:» в старом файле осталась подстрокой —
    вызов падает `AssertionError` «ci-token: gh:».
    """
    print(f"зерно: {CI_BASE_SEED}")
    old.test_ac10_gitlab_data_gives_ok_without_github_words(hosting, gh_spy, CI_BASE_SEED)


# --- AC-3 ---

def test_ac3_old_ac10_red_on_gh_after_bracket(hosting, gh_spy, monkeypatch):
    """Итог конвейера `green (gh: отказ)` — строка `project-ci-token` `ok` с «(gh: отказ)», тест AC-10 старого файла краснеет.

    Сценарий: после фикстур `forge.branch_pipeline` подменён функцией,
    отдающей итог `green (gh: отказ)` (присваивание `hosting.pipeline` её не
    затирает); вызов `test_ac10_…` со случайным зерном падает
    `AssertionError`. Затем на той же сцене строка `project-ci-token-<имя>` —
    `ok`, в тексте «(gh: отказ)», нет «Bad credentials», «Actions»,
    «pull_request».

    Ловит мутацию: проверка «gh:» снята из старого теста (вызов зелёный);
    граница слова требует пробела — скобка перед «gh» не принята (вызов
    зелёный).
    """
    seed = random.randrange(1 << 30)
    print(f"зерно: {seed}")
    verdict = "green (gh: отказ)"
    monkeypatch.setattr(forge, "branch_pipeline",
                        lambda target, branch: forge.BranchPipeline("c" * 40, verdict))
    with pytest.raises(AssertionError):
        old.test_ac10_gitlab_data_gives_ok_without_github_words(hosting, gh_spy, seed)
    sc = old.Scene(seed)
    checks = sc.checks()
    line = checks[f"project-ci-token-{sc.name}"]
    note = sc.note(checks)
    assert line.status == "ok", note
    assert "(gh: отказ)" in line.detail, note
    for bad in ("Bad credentials", "Actions", "pull_request"):
        assert bad not in line.detail, f"{bad}; {note}"


# --- AC-4 ---

def seed_with_gh_in_name(hosting) -> int:
    """Первое зерно из `SEED_ATTEMPTS` попыток, у сцены которого имя проекта содержит «gh»."""
    for seed in range(SEED_ATTEMPTS):
        if "gh" in old.Scene(seed).name:
            return seed
    pytest.fail(f"за {SEED_ATTEMPTS} попыток не найдено зерно с «gh» в имени проекта")


def test_ac4_old_ac13_needs_gh_as_word(hosting, gh_spy, monkeypatch):
    """Имя проекта с «gh» внутри не выполняет «текст называет gh»: без подмены тест AC-13 зелёный, с подменой строки токена — красный.

    Сценарий: перебором (не больше 1000 зёрен) найдено зерно, где имя
    проекта сцены содержит «gh». Случай «слот заполнен» теста
    `test_ac13_project_token_gitlab` старого файла на этом зерне зелёный.
    Затем `project_checks.check_project_token` подменён функцией, отдающей
    `ok` с текстом, где есть имя проекта, «сверка» и «не», но «gh» отдельным
    словом нет, — тот же вызов краснеет `AssertionError`.

    Ловит мутацию: проверка «gh» осталась подстрокой — имя с «gh» внутри
    выполняет требование, вызов с подменой зелёный; правило слишком
    строгое — настоящий текст «… токеном gh …» не принят, вызов без
    подмены красный.
    """
    seed = seed_with_gh_in_name(hosting)
    print(f"зерно: {seed}")
    old.test_ac13_project_token_gitlab(hosting, gh_spy, monkeypatch, seed, *FILLED)

    def token_line(check_name, name, entry, *args, **kwargs):
        return doctor.Check(check_name, "ok",
                            f"токен проекта {name} есть в слоте; сверка не делалась")

    monkeypatch.setattr(project_checks, "check_project_token", token_line)
    with pytest.raises(AssertionError):
        old.test_ac13_project_token_gitlab(hosting, gh_spy, monkeypatch, seed, *FILLED)
