"""AC-5: копия шаблона не делит файлов с шаблоном.

Группа: разовый

Красен до реализации: помощника `tests/test_git_fixation.py::_pult_stand_template` ещё нет — первая проверка `assert hasattr(test_git_fixation, "_pult_stand_template")` падает провалом проверки.

Проверяется на временных стендах песочниц, не на настоящем репозитории.
Провалидировано временным стабом реализации (снят): тест зелёный.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _stand  # noqa: E402
from _stand import test_git_fixation  # noqa: E402


def test_ac5_two_copies_have_no_hard_links_alternates_or_symlinks():
    """Две подготовки подряд: ни одна копия не ссылается на файлы шаблона.

    Сценарий: шаблон построен; `RealPultGitTest` готовится дважды подряд
    копией шаблона; у каждой копии файлы `.git/objects` с `st_nlink == 1`,
    ни один файл корня копии не делит узла (`st_dev`, `st_ino`) с файлом
    шаблона, нет `objects/info/alternates` и символьных ссылок в шаблон.

    Ловит мутацию: копия жёсткими ссылками на файлы шаблона — общие узлы
    и `st_nlink > 1` у объектов.
    Ловит мутацию: `git clone --shared` либо `--reference` вместо копии —
    в копии есть `objects/info/alternates`.
    Ловит мутацию: шаблон не построен — `_pult_stand_template()` `None`.
    """
    _stand.assert_presence()
    template = test_git_fixation._pult_stand_template()
    assert template is not None, "шаблон стенда не построен"
    cls = _stand.sandbox_class("RealPultGitTest")
    for _ in range(2):
        with _stand.built(cls) as (sb, _out):
            root = Path(sb.root)
            assert (root / ".git" / "objects").is_dir(), "у копии нет .git"
            findings = _stand.isolation_findings(root, Path(template))
            assert findings == [], findings
