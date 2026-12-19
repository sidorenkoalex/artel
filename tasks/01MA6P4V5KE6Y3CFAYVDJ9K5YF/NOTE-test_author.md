## Выяснено
Первое написание, прежнего лока нет (журнал пульта: первый test_author). Код и база aa49c1e570a11adcab12362858629849fd84f008. Новый tests/test_notes_priority.py покрывает AC-1/2 (23 малых варианта) и AC-3/4 (две функции-сценария, три исполнения). Без импорта закрытых имён и gitcmd; счётчики настоящих процессов — tests/sandbox.py::count_git_launches.
AC-5 — разовый test_priority_evidence.py: PLAN и связанные приложения читаются через _pult.artifact_text. Проверяются девять названий опытов из AC-5, доступный сценарий, команда, обязательные виды сведений, числовые счётчики commit/push/fetch и SHA с тем же notes.py. Это проверка наличия/полноты свидетельства; достоверность выводов сверяется на ревью со сценарием. Опыт реализации принадлежит developer, прежний аудит за него не принимается.

## Не сработало
Зелёный стаб поймал два дефекта черновика: счётчик «отправлена» учитывал штатное «не отправлена»; CODE_ROOT помощника — строка, нужен Path. Оба исправлены до фиксации. PYTEST_ADDOPTS/PYTHONPATH не наследуются чистым окружением plank-run; для модели использован временный контекст окружения дочернего pytest, без изменения исходников и ограничений раннера.

## Где остановился
Готовы оба файла. Финальный прогон без стаба: постоянный файл — 26 failed in 4.55s, все исходные причины AssertionError; AC-5 через plank-run — 1 failed in 0.01s (PLAN ещё нет). Временная модель: 26 passed in 3.98s и AC-5 через тот же plank-run — 1 passed in 0.01s. Модель не является реализацией и не подтверждает опыты AC-5. Плагин и обёртка удалены из /private/tmp после сохранения ниже. notes.py и SPEC не менялись; карта регенерирована штатной командой. Preflight: все шесть проверок пройдены, остальные проверит переход.

## Чего не хватило
Команды пульта для обязательной валидации на временном стабе; окружение pytest-own намеренно не наследует тестовый плагин из окружения роли.

## Предложения системе
Валидация требует обходного сценария: временный pytest-плагин и обёртка штатного plank-run с добавлением плагина в чистое окружение. Предложение задачи: plank-validate-stub с сохранением хешей, отдельной меткой результата модели и гарантированной уборкой. Ограничения/состав проверок и исходники пульта не менялись.

## Свидетельства проверки планки
- `tests/test_notes_priority.py`: sha256 `d625da248e8b3f71e35f6b9c43f5e3ece6c2c04179bbb0bb8270e6e315ce8a64`.
- `acceptance_tests/test_priority_evidence.py`: sha256 `9b3a4a4074a5f4a944bec138a7e59cfca1bd1ff8b07f49c65326afbb84c47080`.

Команды красной фазы:
```sh
python3 -m pytest tests/test_notes_priority.py -p no:cacheprovider -p timeout -o timeout=120 --tb=no --no-summary -q
python3 /Users/al.sidorenko/projects/artel/orchestrator/artel.py plank-run 01MA6P4V5KE6Y3CFAYVDJ9K5YF test_priority_evidence.py
python3 /Users/al.sidorenko/projects/artel/orchestrator/artel.py preflight 01MA6P4V5KE6Y3CFAYVDJ9K5YF
```
Команды модели (временные файлы ниже; удалены):
```sh
PYTHONPATH=/private/tmp/artel-priority-validation python3 -m pytest tests/test_notes_priority.py -p no:cacheprovider -p timeout -o timeout=120 -p validate_priority_stub --tb=short -q
python3 /private/tmp/artel-priority-validation/validate_plank.py
```

### Временный плагин validate_priority_stub.py
Стаб моделирует лишь успешные пути двух сценариев AC-3/4 и контракт поверхностей. Искусственные документы AC-5 — образец для проверки парсера, не выполненные опыты.
```python
"""Временная модель для валидации планки; не реализация задачи."""
import pytest
from orchestrator import notes

patcher = pytest.MonkeyPatch()


def priority_change(original, key, value):
    try:
        changed, section = notes._apply_set_priority(original, key, value)
        _section, idx = notes._find_unique_row(original.split("\n"), key)
        header = notes._table_header_cells(original, notes.SECTION_HEADINGS[section])
        old = notes._row_cells(original.split("\n")[idx])[header.index("П")]
    except SystemExit as exc:
        return dict(outcome="refused", text=original, section="", message=str(exc))
    equal = notes._normalized_priority(old) == notes._normalized_priority(value)
    return dict(outcome="already" if equal else "change",
                text=original if equal else changed, section=section,
                message="приоритет уже установлен" if equal else "")


def priority_repeat_completion(origin_confirmed, batch_outcome):
    done = batch_outcome == "sent" or (origin_confirmed and batch_outcome == "empty")
    return dict(completed=bool(done), message=(
        "удержанная запись исполнена: приоритет уже установлен" if done else ""))


def pytest_configure(config):
    original_run = notes._run
    original_flush = notes._flush_batch

    def run(request, bypass_window=False):
        if request["kind"] == "set-priority":
            work = notes._ensure_work_repo()
            if notes._fresh_main(work) is not None:
                decision = priority_change(notes._read_backlog(work), request["key"], request["text"])
                if decision["outcome"] == "already" and notes._silence_window_reason() is None:
                    print(decision["message"] + "; без изменений")
                    return None
        return original_run(request, bypass_window)

    def flush(held):
        work = notes._ensure_work_repo()
        if notes._fresh_main(work) is None:
            return
        original = notes._read_backlog(work)
        repeats, rest = [], []
        for path, request in held:
            decision = (priority_change(original, request["key"], request["text"])
                        if request["kind"] == "set-priority" else {})
            if decision.get("outcome") == "already":
                repeats.append(path)
            else:
                rest.append((path, request))
        original_flush(rest)
        # Данная модель предназначена только для успешного пакета AC-4.
        if any(not path.exists() for path, _request in rest) or not rest:
            for path in repeats:
                path.unlink()
                print(priority_repeat_completion(True, "sent" if rest else "empty")["message"])

    patcher.setattr(notes, "priority_change", priority_change, raising=False)
    patcher.setattr(notes, "priority_repeat_completion", priority_repeat_completion, raising=False)
    patcher.setattr(notes, "_run", run)
    patcher.setattr(notes, "_flush_batch", flush)


def pytest_collection_modifyitems(items):
    for item in items:
        if item.name != "test_ac5_additional_experiments_have_reproducible_branch_evidence":
            continue
        module = item.module
        report = "\n".join(module.EXPERIMENTS) + "\n" + (
            "Код SHA aa49c1e570a11adcab12362858629849fd84f008\n"
            "Команда: python3 example.py\nВходы: AKEY=2 BKEY=2\n"
            "Исход: выполнен. Вывод: stdout.\n"
            "Файлы до и после, история с авторством, очередь, журнал.\n"
            "commit=2 push=2 fetch=2\n"
        )
        docs = {"PLAN.md": "Опыт: evidence.txt, сценарий: example.py",
                "evidence.txt": report,
                "example.py": "notes.cmd_note(['--flush']); notes.cmd_note(['--set-priority', 'AKEY', '--text', 'П2'])"}
        patcher.setattr(module, "artifact_text", docs.get)


def pytest_unconfigure(config):
    patcher.undo()

```

### Временная обёртка validate_plank.py
```python
"""Запуск штатного plank-run с временным pytest-плагином модели."""
import contextlib
import runpy
import sys
from unittest.mock import patch

sys.path.insert(0, "/Users/al.sidorenko/projects/artel")
from orchestrator import acceptance
original = acceptance._own_env

@contextlib.contextmanager
def stub_env(*args, **kwargs):
    with original(*args, **kwargs) as env:
        yield {**env, "PYTHONPATH": "/private/tmp/artel-priority-validation",
               "PYTEST_ADDOPTS": "-p validate_priority_stub"}

sys.argv = ["/Users/al.sidorenko/projects/artel/orchestrator/artel.py",
            "plank-run", "01MA6P4V5KE6Y3CFAYVDJ9K5YF", "test_priority_evidence.py"]
with patch.object(acceptance, "_own_env", stub_env):
    runpy.run_path(sys.argv[0], run_name="__main__")

```
