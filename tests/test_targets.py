"""Схема записи проекта `orchestrator.targets.check`: ключ `size_marks` — неизвестный ключ без особого случая.

Группа: долгоживущий
Красен до реализации: подполе size_marks ещё в схеме записи — запись с size_marks: required принимается, pytest.raises падает DID NOT RAISE.

Малые тесты на открытую функцию `targets.check` во временном корне
`tmp_root`, без git и подмен. Запись вымышленного проекта и её поля —
литералы (поправка ADR-0033 от 02.12.2026, А5).
"""
import pytest

from orchestrator import targets

pytestmark = pytest.mark.size("small")

NAME = "sizeval"


def entry_with(place: str, extra: dict) -> dict:
    """Запись вымышленного проекта со всеми обязательными полями; профиль
    тестов — подполем `test_profile` либо полями компонента `default`."""
    profile = {"command": ["python3", "-m", "pytest"],
               "long_lived_dir": "tests",
               "long_lived_name": "test_<id>_<name>.py",
               "weakening_scope": ["tests/**/*.py"],
               "mutation_claim_scope": ["tests/test_*.py"]}
    profile.update(extra)
    entry = {"forge": "github", "url": "file:///nonexistent/sizeval",
             "base": "main", "token_slot": "sizeval-token", "no_paths": [],
             "project_skills": [], "merge_gate": "operator"}
    if place == "test_profile":
        entry["test_profile"] = profile
    else:
        entry["components"] = {"default": profile}
    return entry


@pytest.mark.parametrize("place, expected", [
    ("test_profile", ["неизвестное подполе 'size_marks'"]),
    ("component", ["компонент 'default'", "неизвестное поле 'size_marks'"]),
])
@pytest.mark.parametrize("local", [False, True])
def test_ac1_size_marks_key_refused_as_unknown(tmp_root, place, expected, local):
    """Запись проходит `targets.check` без ключа и отвергается с ключом `size_marks: required` как неизвестным — в профиле и в компоненте, в обоих слоях.

    Сценарий: запись вымышленного проекта с профилем тестов подполем
    `test_profile` либо полями компонента `default` записи `components:`
    проверяется `targets.check` с `local=False` (запись `targets.yaml`) и
    `local=True` (сведённая запись локального слоя): без ключа — проходит;
    с `size_marks: required` — `TargetsError`, текст которого называет
    неизвестное подполе (у `test_profile`) либо компонент и неизвестное
    поле (у компонента).

    Ловит мутацию: подполе `size_marks` оставлено в схеме (запись с ключом
    принимается молча); ключ снят из `PROFILE_FIELDS`, но остался в полях
    компонента; ключ пропускается особым случаем; локальный слой принимает
    `size_marks`.
    """
    targets.check(NAME, entry_with(place, {}), local=local)
    with pytest.raises(targets.TargetsError) as caught:
        targets.check(NAME, entry_with(place, {"size_marks": "required"}),
                      local=local)
    text = str(caught.value)
    for part in expected:
        assert part in text, text
