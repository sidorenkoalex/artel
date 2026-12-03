"""AC-3: правка копии одной песочницей не доходит ни до шаблона, ни до следующей.

Группа: разовый

Красен до реализации: помощника `tests/test_git_fixation.py::_pult_stand_template` ещё нет — первая проверка `assert hasattr(test_git_fixation, "_pult_stand_template")` падает провалом проверки.

Настоящий репозиторий прогона (`CODE_ROOT` помощника пульта) только
читается: `for-each-ref` и `status --porcelain` с `--no-optional-locks`.
Набор ссылок сравнивается по именам: значения чужих ссылок документов
пульт вправе сдвигать параллельно прогону.
Провалидировано временным стабом реализации (снят): тест зелёный.
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _stand  # noqa: E402
from _pult import CODE_ROOT  # noqa: E402
from _stand import sandbox, test_git_fixation  # noqa: E402


def real_repo_snapshot() -> dict:
    refs = _stand.git(CODE_ROOT, "for-each-ref", "--format=%(refname)",
                      "refs/heads", "refs/artifacts")
    return {"refs": set(refs.split()),
            "status": _stand.git(CODE_ROOT, "status", "--porcelain")}


def edit_copy(root: Path) -> None:
    """Правки песочницы А в своей копии: коммит в `main`, ветка, локальная
    настройка, файл в `.git/hooks`, удаление отслеживаемого файла."""
    def git(*args: str) -> str:
        return sandbox.stand_git(root, "-c", "user.name=artel tests",
                                 "-c", "user.email=artel@example.invalid",
                                 *args)

    (root / "a-change.txt").write_text("правка песочницы А\n", encoding="utf-8")
    (root / "CLAUDE.md").unlink()
    git("add", "-A")
    git("commit", "-q", "-m", "правка песочницы А")
    git("branch", "a-branch")
    git("config", "--local", "artel.sandboxa", "yes")
    (root / ".git" / "hooks" / "a-note.txt").write_text("заметка А\n",
                                                        encoding="utf-8")


def test_ac3_edits_of_one_copy_do_not_reach_template_or_next_copy():
    """Песочница Б после правок песочницы А равна эталону, шаблон не тронут.

    Сценарий: шаблон построен и лежит внутри `_SANDBOX_CONFIG_DIR`;
    снимок файлов шаблона (пути и суммы) и настоящего репозитория; А
    готовится копией, проверяется на отсутствие alternates, жёстких ссылок
    и символьных ссылок в шаблон, правит свою копию и убирается; Б копией
    шаблона и эталон внутри `no_stand_templates()` — с одним номером
    задачи, их состояния равны; снимок шаблона после Б равен снимку до А,
    ссылки и `status --porcelain` настоящего репозитория прежние.

    Ловит мутацию: шаблон отдан путём и правится тестом — после А в
    шаблоне коммит, ветка и заметка хука, снимок шаблона и стенд Б иные.
    Ловит мутацию: копия делит объекты или файлы с шаблоном (жёсткие
    ссылки, alternates) — находки изоляции у А.
    Ловит мутацию: шаблон построен в песочнице первого теста — после
    уборки А каталога шаблона нет, снимок после Б пуст.
    Ловит мутацию: шаблон построен под корнем пульта — путь вне
    `_SANDBOX_CONFIG_DIR`, `status --porcelain` настоящего репозитория иной.
    Ловит мутацию: шаблон не построен — `_pult_stand_template()` `None`.
    """
    _stand.assert_presence()
    template = test_git_fixation._pult_stand_template()
    assert template is not None, "шаблон стенда не построен"
    template = Path(template)
    config_dir = os.path.realpath(sandbox._SANDBOX_CONFIG_DIR)
    assert os.path.realpath(template).startswith(config_dir + os.sep), (
        f"шаблон {template} вне {config_dir}")
    template_before = _stand.files_digest(template)
    assert template_before, "каталог шаблона пуст"
    real_before = real_repo_snapshot()

    cls = _stand.sandbox_class("RealPultGitTest")
    with _stand.built(cls) as (first, _out):
        root = Path(first.root)
        findings = _stand.isolation_findings(root, template)
        assert findings == [], findings
        edit_copy(root)

    with _stand.built(cls) as (second, out):
        assert _stand.isolation_findings(Path(second.root), template) == []
        copied = _stand.pult_state(second, out)
    with _stand.built(cls, templates=False) as (reference, out):
        expected = _stand.pult_state(reference, out)
    for key in sorted(set(copied) | set(expected)):
        assert copied.get(key) == expected.get(key), (
            f"состояние «{key}» песочницы Б отличается от эталона")

    assert _stand.files_digest(template) == template_before, (
        "содержимое каталога шаблона изменилось")
    assert real_repo_snapshot() == real_before, (
        "настоящий репозиторий прогона изменился")
