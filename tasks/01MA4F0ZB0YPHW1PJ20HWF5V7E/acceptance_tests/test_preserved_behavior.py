"""Сохранение внешнего/пустого профиля и механики прежних файлов и локов.

Группа: разовый
Зелёный с рождения: AC-3 явно сохраняет прежние тексты, роли и механику; база уже выполняет это поведение.
"""
import hashlib
import sys
from pathlib import Path

import pytest

from orchestrator import role_prompt

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _baseline import UNCHANGED, OTHER_PROMPT
from _expected import external_point
from _mission import mission
from _pult import CODE_ROOT, changed_paths
from _structure import other_prompt_digest


@pytest.mark.parametrize("task_id", ["01MA4F0ZB0YPHW1PJ20HWF5V7E", "01M8W0W7ZGMHS3BRE00MXV9YXB"])
@pytest.mark.parametrize("with_profile,artel,has_dir", [
    (True, False, False), (True, False, True),
    (False, False, False), (False, True, False),
])
def test_ac3_external_and_missing_profiles_preserve_behavior(
        monkeypatch, task_id, with_profile, artel, has_dir):
    """Внешние варианты и оба пустых входа сохраняют точный текст базы.

    У внешнего проекта собственный backend/tests, с вложенным каталогом и
    без него. Без профиля ни функция, ни итоговая миссия не выдают пункт 2а.
    Неизменность runner/checkpoint удерживает прежние файлы и полные локи;
    остальные инструкции ролей сверяются отдельно от изменяемой функции.
    Существующие внешние/developer-подслучаи дополнительно прогоняет AC-4.

    Ловит мутацию: новая инструкция раздана внешнему проекту, утрачен вложенный
    каталог или подставлен профиль Артели при None; изменён код прежних локов.
    """
    assert hasattr(role_prompt, "long_lived_author_note"), "поверхности ещё нет"
    text, _, profile = mission(monkeypatch, task_id, artel=artel,
                               directory="backend/tests", has_dir=has_dir,
                               with_profile=with_profile)
    actual = role_prompt.long_lived_author_note(f"tasks/{task_id}", profile, artel)
    if with_profile:
        expected = external_point(task_id, profile)
        assert actual == expected
        assert text.count(expected) == 1
        assert sum(line.startswith("2а) ") for line in text.splitlines()) == 1
        assert ("<каталог> — каталог модуля" in actual) == has_dir
        assert "tests/test_" + task_id.lower() + "_" not in text.replace("backend/tests/", "EXTERNAL/")
    else:
        assert actual == ""
        assert not any(line.startswith("2а) ") for line in text.splitlines())
        assert "Долгоживущий файл" not in text
    root = Path(CODE_ROOT)
    changed = set(changed_paths())
    for path in ("orchestrator/checkpoint.py", "orchestrator/runner.py"):
        assert path not in changed, f"механика совместимости изменена: {path}"
        assert hashlib.sha256((root / path).read_bytes()).hexdigest() == UNCHANGED[path]
    assert other_prompt_digest((root / "orchestrator/role_prompt.py").read_text()) == OTHER_PROMPT
