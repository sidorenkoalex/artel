"""Файлы-пользователи отпечатка состояния не тронуты веткой задачи и зелёные.

Группа: разовый
Зелёный с рождения: оба файла сегодня зелёные и в ветке не изменены — тест держит, что снятие механизма общей фикстуры не задело помощники отпечатка, на которых они стоят (`shared_state_snapshot`, `_shared_state_changes`).

Изменённость — правилом гейта зон (`changed_paths()` помощника пульта:
закоммиченный дифф от базы задачи плюс неотслеживаемые файлы). Цвет —
прогоном самих файлов `pytest.main` в процессе теста (не дочерним
процессом pytest): размер проверки критерия — средний.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _pult import CODE_ROOT, changed_paths  # noqa: E402


@pytest.mark.parametrize("rel", [
    "tests/test_01m8mxc9q0bzdrsmppkqq31a9n_backlog_rows_check.py",
    "tests/test_01m6xhm9qhegdq6fra5y8g12aq_snapshot.py",
])
def test_ac2_snapshot_user_unchanged_in_branch(rel):
    """Файл, стоящий на помощниках отпечатка, не входит в изменения задачи.

    Сценарий: перечень путей задачи от базы ветки (`changed_paths()`); файла
    в нём нет, и он есть в дереве кода.

    Ловит мутацию: разработчик подогнал файл-пользователь под снятие
    механизма (правка импорта, утверждения или удаление) — путь появляется
    в перечне изменений.
    """
    assert (Path(CODE_ROOT) / rel).is_file(), rel
    assert rel not in changed_paths()


def test_ac2_snapshot_users_green():
    """Оба файла-пользователя отпечатка проходят целиком.

    Сценарий: `pytest.main` по двум файлам дерева кода в процессе теста;
    код выхода 0 — все их тесты зелёные.

    Ловит мутацию: снятие механизма задело помощники отпечатка (удалён
    `_shared_state_changes` или `_snapshot_tree` вместе с `shared_readonly`,
    сломан импорт `tests/sandbox.py` после удаления `signal`/`pytest`) — файлы
    падают на импорте или утверждениях, код выхода не 0.
    """
    root = Path(CODE_ROOT)
    code = pytest.main([
        str(root / "tests/test_01m8mxc9q0bzdrsmppkqq31a9n_backlog_rows_check.py"),
        str(root / "tests/test_01m6xhm9qhegdq6fra5y8g12aq_snapshot.py"),
        "--rootdir", str(root), "-p", "no:cacheprovider", "-q",
    ])
    assert code == 0
