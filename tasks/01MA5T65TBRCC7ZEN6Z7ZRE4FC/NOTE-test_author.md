## Выяснено
Планка готова: acceptance_tests/test_ac10_delivery.py проверяет AC-10 через настоящие _pult.branch_diff() и artifact_text("PLAN.md"); acceptance_tests/markers.py содержит ручной эталон и manual для AC-1–AC-9, AC-11 согласно SPEC. Эталон задан до реализации; постоянных тестов нет. Результат состава не доказывает смысл документов.
HEAD: d190b619643d62fb2edd7502007b439a8651b052; git status --short пуст. Код, SPEC и существующие тесты не менялись. Состояние перед записью подтверждено show: tests_writing.
## Не сработало
Первый прогон обнаружил дефект черновика: pytest дописывает introspection к AssertionError. Сравнение исправлено на первую строку. Повторный прогон дошёл до настоящего утверждения состава. Первое task-rm с относительным путём отказало: путь считается от cwd; абсолютным путём стаб успешно удалён. cat отсутствует в PATH, чтение выполнено python3/pathlib. Ошибочно искал plan_appendix.py вне advance_gates; дефекта ссылки в помощнике нет.
## Где остановился
Штатный plank-run test_ac10_delivery.py: 1 failed, код 1, AssertionError на составе — direct_diff пуст, PLAN=None, названы все четыре отсутствующих пути. До этого приняты три полных комплекта (замена/добавление/удаление) и отвергнуты 16 вариантов (каждый путь × отсутствие/упоминание/заголовок/контекст), пустой комплект и подмена приложения прямым диффом.
Временный test_validation_stub.py: 1 passed, код 0. Он исполнил неизменённую функцию AC-10, подменив только два источника независимым diff из difflib; это валидация теста, не поставки. Стаб удалён штатным task-rm, исходник для воспроизводимости ниже. Предел каждого теста 120 с, прогоны завершены в переднем плане. Итоговый preflight: все шесть проверок пройдены, код 0; это не замена остальных гейтов перехода. Коммиты роль не создавала.
## Чего не хватило
Разбор приложения расположен в scripts/guard.py::plan_appendices; применение — orchestrator/advance_gates/plan_appendix.py. Для уборки документа нужен абсолютный путь.
## Предложения системе
Бриф task-rm: добавить пример абсолютного пути файла каталога документов. Относительное acceptance_tests/<файл> ищется от cwd и даёт «файла нет»; наблюдение зафиксировано при первом отказе.

## Команды и версии опыта
Все команды запускались из worktree задачи; префикс CLI:
`python3 /Users/al.sidorenko/projects/artel/orchestrator/artel.py`.

- `show 01MA5T65TBRCC7ZEN6Z7ZRE4FC` — tests_writing.
- `plank-run 01MA5T65TBRCC7ZEN6Z7ZRE4FC test_ac10_delivery.py` — итоговый красный опыт: 1 failed in 0.12s, отсутствие поставки.
- `plank-run 01MA5T65TBRCC7ZEN6Z7ZRE4FC test_validation_stub.py` — 1 passed in 0.16s.
- `task-rm 01MA5T65TBRCC7ZEN6Z7ZRE4FC /Users/al.sidorenko/projects/artel/.artel/projects/artel/tasks/01MA5T65TBRCC7ZEN6Z7ZRE4FC/acceptance_tests/test_validation_stub.py` — удалён.
- `preflight 01MA5T65TBRCC7ZEN6Z7ZRE4FC` после удаления стаба — код 0.

SHA256 окончательных файлов (та же редакция проверена красным опытом и зелёным стабом):
- `test_ac10_delivery.py`: `37956fed801ffe557e02f8e72569809819426ea8b60bb14fedfe5075af653598`.
- `markers.py`: `42e0ad3451ba141c3a97668b69ee2a2252fb4f731bc5f95467c7104ee06d821c`.
- Удалённый стаб: `85cdc387e8e0fb0c15f0ac6a91d5554251ef923b5da572423a847f511a689012`.

## Временный стаб (для воспроизводимости; не доказательство поставки)

```python
"""Временная валидация планки полным синтетическим комплектом.

Группа: разовый
Зелёный с рождения: только временный стаб источников; файл удаляется до сдачи.
"""
import difflib
import sys
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_ac10_delivery as delivery


def test_validation_complete_delivery():
    """Выполняет неизменённый AC-10 со стабом корректной поставки.

    Ловит мутацию: парсер теряет строку документа с начальным плюсом
    или смешивает пути в многофайловом приложении — полный комплект отвергнут.
    """
    paths = (
        "docs/operator-gates.md",
        "skills/spec-authoring.md",
        "templates/SPEC.md",
        "skills/spec-audit.md",
    )
    patches = []
    for path in paths:
        before = "Заголовок\nПрежнее правило\nКонтекст\n"
        after = "Заголовок\n++ Согласованное правило\nКонтекст\n"
        body = "".join(difflib.unified_diff(
            before.splitlines(keepends=True), after.splitlines(keepends=True),
            fromfile="a/" + path, tofile="b/" + path,
        ))
        patches.append(f"diff --git a/{path} b/{path}\n" + body)
    plan = "# PLAN\n\n## Приложение\n\n```diff\n" + "".join(patches[1:]) + "```\n"
    with patch.object(delivery._pult, "branch_diff", return_value=patches[0]) as diff_source:
        with patch.object(delivery._pult, "artifact_text", return_value=plan) as plan_source:
            delivery.test_ac10_saved_delivery_requires_changed_lines_for_every_path()
    diff_source.assert_called_once_with()
    plan_source.assert_called_once_with("PLAN.md")
```
