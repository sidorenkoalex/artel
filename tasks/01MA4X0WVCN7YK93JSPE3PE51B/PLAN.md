---
task: 01MA4X0WVCN7YK93JSPE3PE51B
type: plan
author_role: developer
status: ready
schema_version: 5
---

# PLAN: Безопасная диагностика ошибок Codex

## Подход
Добавить публичную чистую функцию `error_diagnostic(event)` в `orchestrator/providers/codex.py`. Разбирать только надлежащее строковое поле двух верхнеуровневых типов; выбирать категорию в фиксированном порядке AC-1. Для чисел использовать явные ASCII-границы. Возвращать только строку закрытого словаря, без фрагментов входа. Подключить функцию в `parse_output_line` через `StreamEvent` с единственным заполненным полем `log_text`.

Закреплённые проверки автора тестов уже покрывают AC-1–AC-4; дополнительные тесты и правки существующих проверок не требуются. Разовые свидетельства AC-3–AC-5 будут сохранены в этом документе. Бюджет SPEC сохраняется.

## Шаги
1. Реализовать выбор категории и подключение к парсеру Codex.
2. Выполнить закреплённые юнит-тесты, тесты затронутых модулей и планку через `plank-run`. Синтетически проверить сохранение лога канарейкой, исходы `run_agent_once` и регрессионные границы.
3. Обновить карту кода, записку разработчика и результаты проверок; проверить PLAN через guard и сдать `ready`.

## Покрытие требований
| Требование | Шаг |
|---|---|
| 1: две формы, категории и приоритет | 1, 2 |
| 2: закрытый словарь, неожиданные поля, отсутствие утечек | 1, 2 |
| 3: консоль, лог и сохранение диагностики | 1, 2 |
| 4: неизменность исхода, учёта и политик | 1, 2 |
| 5: прежние события и остальные провайдеры | 2, 3 |

## Влияние на систему
Меняется только диагностическая поверхность провайдера Codex. `runner`, `agent_log`, классификатор, канарейка, другие провайдеры, гейты и лимиты не меняются. Пустые семантические поля исключают влияние диагностики на итог, инструменты и учёт; отсутствие сигнатур отказов в десяти константах удерживают закреплённые тесты. Откат — возврат правки `codex.py` и регенерация карты; тесты не ослабляются. Состояние задачи перед записью сверено командой `artel.py show`: `in_dev`, нужная ветка; исходный HEAD `fd3e96c49f744553ca38813a9a5af19b0f077122`, дерево чистое. REVIEW.md отсутствует.

## Риски
Смешение квоты и частоты, Unicode-границы вместо ASCII, подстановка чужого поля, утечка исходного текста, превращение диагностики в итог ошибки. Все различаются существующей планкой AC-1–AC-4. Обязательный опыт исходного DNS-примера на сдаваемом SHA остаётся сессии Оператора на приёмке по ANSWER-1.

## Предложения системе
- Для разовых синтетических опытов AC-3/AC-4 нет команды пульта: воспроизводимый стенд сохранён ниже в PLAN и исполняется из него, без отдельного потерянного сценария. Предложение: команда адресного разового опыта из документа задачи.
- В окружении роли `ls` и `cat` недоступны; использован штатный `rg --files`. В справке окружения полезно назвать доступные средства просмотра каталогов.
- `scripts/guard.py --help` воспринимается как путь артефакта; полезна штатная справка CLI валидатора.

- Адресный прогон выявил отказ существующего `tests/test_agent_log.py::CmdRunLoggingTest::test_log_path_printed_at_start`: предупреждение `kern.maxprocperuid не прочитан` оказывается первой строкой вместо пути лога (строка 502). Результат: 277 passed, 124 subtests passed, 1 failed; 5.14 с. Требуется сверка на исходном коде в той же среде; тест и предел процессов не изменяются.

## Результаты предыдущего шага (до ANSWER-2)
Исполнитель — developer; macOS, Python 3.13.12, pytest 9.1.1, песочница роли без повышения прав. Дерево опыта — HEAD `fd3e96c49f744553ca38813a9a5af19b0f077122` плюс незакоммиченная правка `orchestrator/providers/codex.py`. После прогона регенерирована `docs/codebase-map.md`; её дополнительные строки отражают уже существовавшие в HEAD тесты автора. Защищённых приложений нет. Тесты и приёмочные файлы не изменены.

Команда адресного прогона:
```sh
python3 -m pytest tests/test_01ma4x0wvcn7yk93jspe3pe51b_diagnostics.py tests/test_providers_codex.py tests/test_agent_log.py -p no:cacheprovider -p timeout -o timeout=120 -q
```
Результат: `1 failed, 277 passed, 124 subtests passed in 5.14s`, rc=1. Все 167 вариантов нового файла прошли. Падение единственное: `tests/test_agent_log.py::CmdRunLoggingTest::test_log_path_printed_at_start`, строка 502. Проверка требует путь лога в `out.splitlines()[0]`; фактически первая строка содержит `ВНИМАНИЕ: kern.maxprocperuid не прочитан — предел процессов шага 3000 посчитан от значения по умолчанию 4000`.

Контроль на исходном модуле той же версии, только для упавшего теста (подмена в памяти отдельного процесса, файловый код не откатывался):
```sh
python3 - tests/test_agent_log.py::CmdRunLoggingTest::test_log_path_printed_at_start -p no:cacheprovider -p timeout -o timeout=120 -q <<'PYTHON'
import subprocess
import sys
from orchestrator.providers import codex
import pytest
source = subprocess.run(['git', 'show', 'HEAD:orchestrator/providers/codex.py'], check=True, capture_output=True, text=True).stdout
codex.__dict__.pop('error_diagnostic', None)
exec(compile(source, codex.__file__, 'exec'), codex.__dict__)
assert not hasattr(codex, 'error_diagnostic')
raise SystemExit(pytest.main(sys.argv[1:]))
PYTHON
```
Результат: `1 failed in 0.52s`, rc=1, то же утверждение и то же предупреждение. Это контроль исходного модуля HEAD в текущей среде, не полный прогон исторической базы SPEC. Низкоуровневая причина недоступности sysctl не устанавливалась; проблема воспроизводится без реализации задачи.

Команда `python3 /Users/al.sidorenko/projects/artel/orchestrator/artel.py plank-run 01MA4X0WVCN7YK93JSPE3PE51B`: `1 passed`, rc=0; штатная выкладка убрана пультом. Проверены AC-5: вложенный error, неизвестное событие, не-JSON, успешный итог 10/2, пустой поток и неизменность соседей. Полный набор не запускался.

`python3 scripts/guard.py <каталог документов задачи>/PLAN.md`: `GUARD: ок (1 файлов)`, rc=0.

`python3 scripts/codebase_map.py` выполнена; `git diff --check` чист. Новые тесты разработчика не добавлялись, мутация собственного теста не требуется. Повторный прогон после регенерации карты не требуется: исполняемый код не менялся.

Разовые опыты сохранения лога канарейкой (AC-3) и `run_agent_once` с подменённым процессом (AC-4) ещё НЕ выполнены: шаг остановлен по правилу обнаружения проблемы вне зоны. Малые закреплённые проверки потока и OutputPump зелёные, но эти два опыта ими не заменены. DNS-примеры приёмки по ANSWER-1 также не объявляются проверенными.

### Контрольные суммы сдаваемого дерева
- `orchestrator/providers/codex.py`: sha256 `ec77f4a51defd80045fe4554f2185320b77201838186ea508bd4637fb588320a`.
- `docs/codebase-map.md`: sha256 `8077c412f987f702bacf629bcdc9bab114a49619cc54e875f203de3959176785`.
- `tests/test_01ma4x0wvcn7yk93jspe3pe51b_diagnostics.py`: sha256 `3128e20470dbf5be7148d6bcc5c748d52f663ad2fdd330502e8ce8da952a16c8`.
- `acceptance_tests/test_regression.py`: sha256 `f342e6f9cca711e34369b76c37ac87736091085b7e11335f59b4c856dc93fd73`.
- `acceptance_tests/long_lived.sha256.txt`: sha256 `3f5e69c7d9c4e15ea328ec74a27bc1eaa16ca3e1976745a509376d0d6e319b4f`.
- `acceptance_tests/long_lived_functions.sha256.txt`: sha256 `52c54c76d9f3c98dd6b10fd3944fc80bd970013b6b23b1b88e17161ad16c6ba8`.
- Незакоммиченный diff двух файлов: sha256 `e35dfba903e5593d65a08b017db50b8c7e17c52fe1efe4b054585b41025905dc`.

## Продолжение по ANSWER-2
Состояние повторно сверено через `artel.py show`: in_dev, ветка задачи; REVIEW.md отсутствует. Чистый HEAD `a201e1d91e71c0ac230314cfc3d0f512b6d94907`, дерево `1a872d0d1b8e1fc7b3dc4f1e07762ffa46e1c043` точно совпадают с версией контроля Оператора. ANSWER-2 сообщает отдельный результат на хосте: `kern.maxprocperuid=4000`; адресный `test_log_path_printed_at_start` — `1 passed in 0.28s`. Это не повтор проверки в песочнице роли: прежний отказ роли сохранён выше. Код, тест, среда и лимит не меняются; продолжаются два разовых опыта.

### Воспроизводимый стенд AC-3/AC-4
Разовый опыт, не дополнительный долгоживущий тест. Разбор, перекачка, учёт стоимости, классификатор, исходы и цикл повторов — настоящие. Подменены процесс, источники конфигурации, подготовка временного рабочего места, внешние эффекты чекпоинтов/алертов и ожидание повторов. БД только `:memory:`; git, сеть, живые документы и пул не используются. Тариф синтетический: 1/2/3/4 USD за миллион токенов по четырём видам. Проверяемые константы и лимиты не меняются.

<!-- SYNTHETIC-AC-BEGIN -->
```python
import io
import json
import sqlite3
import subprocess
import tempfile
from collections import namedtuple
from contextlib import ExitStack, nullcontext, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch
from orchestrator import agent_log, canary, config, models, runner, schema, spend, store
from orchestrator.providers.codex import CodexProvider

TASK = "01MA4X0WVCN7YK93JSPE3PE51B"
provider = CodexProvider()
poison = "\nsecret_MARKER_X rm marker_file https://localhost/private request_MARKER_Y\x00\x1b"
events = [
    {"type": "error", "message": "429" + poison, "extra": poison},
    {"type": "turn.failed", "error": {"message": "You've hit your usage limit" + poison}, "extra": poison},
]
expected = "Codex [error]: частота ограничена\nCodex [turn.failed]: квота исчерпана\n"
completed = {"type": "turn.completed", "usage": {"input_tokens": 10, "output_tokens": 2}}

def stream(items):
    return io.StringIO("".join(json.dumps(item) + "\n" for item in items))

with tempfile.TemporaryDirectory() as directory:
    root = Path(directory)
    logs = root / "source"
    logs.mkdir()
    log = logs / f"{TASK}-developer-1.log"
    output = io.StringIO()
    with redirect_stdout(output):
        agent_log.stream_to_log(stream(events), log, provider=provider)
    assert output.getvalue() == log.read_text() == expected
    with patch.object(config, "LOGS", logs), patch.object(
        canary.artifact_branch, "show", return_value=(None, "synthetic absent")
    ) as docs:
        saved = canary._save_diagnostics(root / "destination", "synthetic", TASK, [])
    assert docs.call_count == 2
    assert (saved / log.name).read_bytes() == log.read_bytes() == expected.encode()
    print("AC-3: console = source = saved; two safe lines, no markers")

Tariff = namedtuple("Tariff", models.PRICE_KINDS)
effective = SimpleNamespace(model="synthetic", tariff=Tariff(1, 2, 3, 4),
                            calibrated_at="2026-12-18", source="synthetic")
step = SimpleNamespace(resolution=SimpleNamespace(model="synthetic", provider="codex"),
                       source="synthetic", from_set=True)

class FakeProc:
    def __init__(self, items, rc):
        self.stdout = stream(items)
        self.rc = rc
    def wait(self, timeout=None):
        return self.rc

def trial(items, rc):
    with tempfile.TemporaryDirectory() as directory, ExitStack() as stack:
        root = Path(directory)
        prompt = root / "prompt.txt"
        prompt.write_text("synthetic")
        log = root / "role.log"
        conn = sqlite3.connect(":memory:")
        stack.callback(conn.close)
        conn.row_factory = sqlite3.Row
        schema.create_schema(conn)
        store.insert_task(conn, TASK, "synthetic", "in_dev", "synthetic", "artel", 25)
        def stub(obj, name, **kwargs):
            return stack.enter_context(patch.object(obj, name, **kwargs))
        stub(subprocess, "run", side_effect=AssertionError("external command forbidden"))
        stub(store, "db", side_effect=AssertionError("live DB forbidden"))
        stub(runner, "_resolved_task_model", return_value=step)
        stub(runner.providers, "get", return_value=provider)
        stub(runner.providers, "for_role", return_value=provider)
        stub(provider, "command", return_value=["synthetic"])
        stub(runner, "_prepare_step", return_value=(None, (log, prompt, {}, root, "попытка 1/3")))
        stub(runner, "_step_docs_dir", return_value=root)
        stub(runner, "_missing_required_artifact", return_value=None)
        stub(runner, "_reports_vitest", return_value=False)
        stub(runner, "RoleRequestExecutor")
        stub(runner.lease, "step_heartbeat", side_effect=lambda *a: nullcontext())
        stub(canary.artifact_branch, "send_pending")
        for name in ("main_copy_watch_start", "watch_main_copy", "commit_success_checkpoint",
                     "commit_step_artifacts", "commit_abnormal_checkpoint"):
            stub(runner.checkpoint, name)
        stub(agent_log, "environment_fingerprint", return_value="synthetic")
        stub(spend, "model_tariff", return_value=effective)
        stub(runner.budget, "check_epic_alert")
        stub(runner.budget, "enforce_budget", return_value=False)
        stub(runner.alerts, "check_wave_breaker_failure")
        sleep = Mock()
        stub(runner, "time", new=SimpleNamespace(sleep=sleep))
        process = stub(runner, "spawn_agent", side_effect=lambda *a, **k: FakeProc(items, rc))
        charge = stub(spend, "charge_step", wraps=spend.charge_step)
        with redirect_stdout(io.StringIO()):
            result = runner.run_agent_once(conn, TASK, "developer", "synthetic", 1, project="artel")
        cost = charge.call_args.args[3]
        assert cost == {"usd": None, "tokens": 12, "tokens_by_type": {
            "input": 10, "output": 2, "cache_read": 0, "cache_write": 0}}
        spent = store.get_task(conn, TASK)["spent_usd"]
        assert spent == spend.tariff_cost_usd(effective.tariff, cost["tokens_by_type"])
        friction = conn.execute("SELECT detail FROM steps WHERE action=?", (agent_log.FRICTION_JOURNAL_ACTION,)).fetchone()[0]
        assert friction == "0.0000"
        assert result[0] == ("ok" if rc == 0 else "failed") and result[2] is None
        assert log.read_text() == "".join(provider.parse_output_line(json.dumps(item)).log_text for item in items)
        process.reset_mock()
        with redirect_stdout(io.StringIO()):
            retried = runner._run_attempts(conn, TASK, store.get_task(conn, TASK), "developer", "synthetic", "artel")
        assert process.call_count == (1 if rc == 0 else config.AGENT_ATTEMPTS)
        assert [call.args[0] for call in sleep.call_args_list] == ([] if rc == 0 else [config.RETRY_BACKOFF_SEC * 2 ** n for n in range(config.AGENT_ATTEMPTS - 1)])
        assert retried[0] == (None if rc == 0 else config.AGENT_ATTEMPTS)
        assert retried[2] is None
        return (result[0], result[2], cost, spent, friction, process.call_count,
                [call.args for call in sleep.call_args_list], retried[0], retried[2])

for rc in (0, 1):
    baseline = trial([completed], rc)
    for event in events:
        assert trial([event, completed], rc) == baseline
    print(f"AC-4: rc={rc}; both forms equal baseline; outcome={baseline[0]}, tokens=12, spent={baseline[3]}, friction=0, attempts={baseline[5]}, class=None")
```
<!-- SYNTHETIC-AC-END -->

Опыт AC-3 прошёл; первый запуск стенда AC-4 остановился до запуска попытки из-за неверного адреса подмены `runner.artifact_branch` (локальный импорт внутри функции). Исправлен адрес на общий модуль `canary.artifact_branch`; исполняемый код не менялся.

Результат исправленного стенда (18.12.2026): rc=0, AC-3 — `console = source = saved`, две строки без маркеров. AC-4 — 6 прямых запусков (база и обе формы при rc=0/1), затем для каждого штатный цикл повторов. Обе формы совпали с базой: `ok` при rc=0, `failed` при rc=1, класс `None`, 12 токенов (input=10, output=2), расход `1.4000000000000001e-05` USD по синтетическому тарифу, трение `0.0000`. Цикл: одна попытка при успехе, три при rc=1; паузы точно равны действующему экспоненциальному расписанию `RETRY_BACKOFF_SEC * 2**n` (заменено только ожидание, не решение). Текст причины rc=1 закономерно содержит безопасный хвост лога; он не сравнивается побайтно с пустым логом базы. Сравниваются исход, класс, учёт, трение, число попыток и расписание повторов. Ошибок итогового опыта нет; временные каталоги удалены контекстными менеджерами.

### Итог сдачи
- PLAN `status: ready`: причина предыдущего возврата закрыта ANSWER-2 и выполнением оставшихся AC-3/AC-4. Реализация предыдущего шага сохранена без дополнительной правки кода.
- `python3 -m pytest tests/test_01ma4x0wvcn7yk93jspe3pe51b_diagnostics.py tests/test_providers_codex.py -p no:cacheprovider -p timeout -o timeout=120 -q` — `225 passed, 117 subtests passed in 2.19s`, rc=0.
- `python3 /Users/al.sidorenko/projects/artel/orchestrator/artel.py plank-run 01MA4X0WVCN7YK93JSPE3PE51B` — `1 passed`, rc=0; пульт убрал выкладку. Это повтор AC-5 на сдаваемом дереве.
- Регрессия `test_agent_log.py` сохранена из предыдущего адресного прогона: 52 успешных теста; единственный отказ среды отдельно закрыт контролем Оператора на текущем SHA по ANSWER-2. В этом шаге известный отказ без изменения условий не повторялся, тест не исключался из полного набора и его утверждения не менялись.
- `git status --short` пуст, `git diff --check` чист; HEAD и дерево остались `a201e1d91e71c0ac230314cfc3d0f512b6d94907` / `1a872d0d1b8e1fc7b3dc4f1e07762ffa46e1c043`. Свидетельство ANSWER-2 применимо к сдаваемой версии. Менялись только PLAN и NOTE-developer в каталоге документов.
- Файлы Python в этом шаге не менялись, карта уже регенерирована предыдущим шагом; повторная генерация не требуется. Новых тестов разработчика нет, закреплённые проверки AC-1–AC-4 используются без дубликатов; мутация собственного теста не требуется.
- Полный набор оставлен CI/приёмке. Обязательный опыт исходного DNS-маркера остаётся сессии Оператора на приёмке по ANSWER-1; этот шаг его выполнение не утверждает.

Команда воспроизведения разового стенда из этого документа (из корня рабочей копии):
```sh
python3 - <<'PYTHON'
from pathlib import Path
p = Path('/Users/al.sidorenko/projects/artel/.artel/projects/artel/tasks/01MA4X0WVCN7YK93JSPE3PE51B/PLAN.md')
code = p.read_text().split('<!-- SYNTHETIC-AC-BEGIN -->\n```python\n', 1)[1].split('\n```\n<!-- SYNTHETIC-AC-END -->', 1)[0]
exec(compile(code, 'PLAN.md:synthetic-ac', 'exec'))
PYTHON
```

Проверка итогового PLAN: `python3 scripts/guard.py <каталог документов задачи>/PLAN.md` — `GUARD: ок (1 файлов)`, rc=0. Контрольные суммы кода, карты и двух тестовых файлов совпали с приведёнными в разделе предыдущего шага.
