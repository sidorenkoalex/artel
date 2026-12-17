---
task: 01MA2513R46NC4A65ZSC6VW5YK
type: plan
author_role: developer
status: escalate
schema_version: 5
question: Выполнить внешний прогон исправления ANSWER-5 на новом автокоммите пульта и вернуть SHA, полные протоколы и EXPERIMENT.
---

# PLAN: Docker Compose — подготовка процесса отдельно от таймаута команды

## Подход

Текущий результат шага — раздел «Исправление по ANSWER-5» ниже. Результаты
прежних шагов сохранены как история и не заменяют прогон новой версии.


В двух существующих стендах включить для восьми случаев SPEC отдельный pipe
на каждый запуск собственного Docker. Имитатор пишет подтверждение после
закрытия записи журнала и до действия; конструктор SpyPopen ждёт его до
возврата продукту. Предел подготовки — 5 секунд реального monotonic,
уборки процесса при ошибке — 5 секунд; ошибка подготовки — RuntimeError,
а не ожидаемый продуктом TimeoutExpired. Свежий pipe исключает повторное
использование подтверждения, включая совпадение PID. Канал закрывается
на всех путях, при сбое снимается собственная группа процесса. Её фактический
PGID сохраняется до ожидания и сверяется перед сигналом; равенство с видимым
PID не требуется, группа родителя исключается.

Существующие четыре функции усиливаются проверками журнала, точной команды,
причины отказа и первого переданного communicate таймаута. Для code/not_json
секундная подстановка снимается; исходные утверждения остаются.

## Шаги

Возврат ANSWER-5: сохранить фактическую выделенную группу конкретного
Popen перед ожиданием готовности. При уборке сверить её повторно, исключить
группу родителя и проверить жизнь перед сигналом. Проверить оба помощника
малыми моделями PID/PGID, выхода и смены группы, сохранить проверки ANSWER-4.
Обновить карту и суммы; передать исправленную версию Оператору по ANSWER-5.


Возврат ANSWER-4: исправить ожидание R/EOF до абсолютного срока без poll
между select и чтением; при ошибке проверять живой процесс и принадлежность
группы перед сигналом, гарантировать wait/close даже при ошибке сигнала.
Локально проверить расписание пустой select → R и выход, ранний выход,
живую/чужую группу и ошибки сигнала малыми разовыми проверками помощника.
Регенерировать карту, проверить состав поставки и передать новую версию
Оператору для двух модулей и полной планки; bind/ps повторно не запускать.


1. Изменить два стенда и усилить четыре существующие функции, сохранив имена,
   параметризацию, утверждения и проверки сдвига часов.
2. Запустить два затронутых модуля, затем разовую планку штатным plank-run:
   серии восьми случаев с задержкой/без неё и отрицательные мутации с
   независимой страховкой. При запрете bind/ps — эскалация по ANSWER-3.
3. Регенерировать карту, оформить матрицу сохранности и свидетельства,
   проверить PLAN через scripts/guard.py.

## Покрытие требований

| Требование | Шаг |
|---|---|
| 1: готовность своего запуска, предел и уборка | 1, 2 |
| 2: реальные процессы, прежние пределы и проверки | 1, 2 |
| 3: команда, причина, секунда только зависанию | 1, 2 |
| 4: различающие опыты и два модуля | 2, 3 |
| 5: две зоны, планка и матрица | 1, 2, 3 |

## Влияние на систему

Изменяются только два тестовых файла зон и производная карта. Боевой код,
часы продукта, лимиты CI/полного набора, планка и состав постоянных тестов
сохраняются. Новых функций-сценариев нет. Pipe доступен только собственному
исполняемому файлу стенда и только при явном включении ожидания; остальные
вызовы SpyPopen сохраняют прежний путь. Откат — возврат двух файлов зон
и регенерация карты. Бюджет и merge_after не меняются.

## Риски

Ответ ANSWER-5 требует нового внешнего прогона исправленной версии.
Локальные малые проверки расписания и ветвей уборки не удостоверяют
отсутствие сирот реального опыта; эти свидетельства даст планка Оператора.


Ограничения среды на AF_UNIX и /bin/ps могут не позволить выполнить полную
проверку; ANSWER-3 требует передать такой прогон Оператору без обхода.
Свидетельства временного стаба из ANSWER-3 не являются прогоном реализации.

## Предложения системе

Обычный прогон двух разрешённых модулей останавливается на AF_UNIX.bind
(`compose_run.py:434`, PermissionError), как и ранее у автора тестов.
Предложение: предусмотреть штатную передачу такого ограниченного прогона
Оператору с протоколом; ограничения не обходились. Различающие опыты
с надзором ps также переданы Оператору по ANSWER-3, без нового обходного
сценария или изменения планки.

`scripts/guard.py --help` трактуется как имя файла и возвращает «файл не найден».
Предложение: добавить явную справку CLI, чтобы диагностический вызов не выглядел
как нарушение структуры артефакта.

## Матрица сохранности

Сокращения: paths — `tests/test_01m70s13qh8bae8jet84dpza7b_compose_paths.py`,
run — `tests/test_01m6paj61d4pyap79adrpa6mwv_compose_run.py`.

| Прежнее свойство | Сохранённая проверка | Усиление |
|---|---|---|
| Настоящий subprocess и журнал вызова | SpyPopen наследует REAL_POPEN; FAKE_DOCKER пишет calls.jsonl | Подтверждение только после закрытия записи журнала; pipe отдельный у каждого запуска |
| Уборка копии окружения на 19 выходах | paths::test_ac4_env_copy_removed_on_every_exit: b.calls(), not b.env_copy_exists | В трёх случаях дополнительно сверяются конкретный этап, argv, причина и секунда |
| Первый/второй config различаются | paths::test_ac8_second_config_failure_refused_with_argv: second, assert_refused_before_up, argv in refusal | Один первый и один второй вызов; флаг --no-interpolate; конкретная причина каждого режима |
| Секундный предел зависания | Подстановки COMPOSE_CONFIG_TIMEOUT_SEC=1 сохранены для шести зависаний | Первый timeout реального communicate равен 1; текст отказа содержит «превысил предел 1 с» |
| Code/not_json первого config | run::test_ac5_config_failure_refused_without_stand: refusal, config in refusal | Один первый config, его argv, код 3 и stderr либо не JSON и stdout; timeout не равен 1 |
| Менее 30 с | Оба исходных assert elapsed < 30 в run сохранены | Отдельный предел подготовки не заменяет их |
| Запрет последующих команд | run: прежние запреты up/run/down и up/run; paths: assert_refused_before_up | В трёх timeout-вариантах уборки paths дополнительно запрещены up/run/down |
| Уборка процессов | Прежние reap/finally остаются | Если Popen ещё не вернулся, await_docker_ready снимает собственную группу, ждёт до 5 с, закрывает потоки; конструктор закрывает оба конца pipe |
| Часы и границы продукта | shifted_clock, jump_after, продукт и константы не изменены | Подготовка использует сохранённый REAL_MONOTONIC |
| Состав тестов и прежние assert | AC-5 разовой планки | Локально: 1 passed, 0.06 с; AST-проверка прежних assert и имён пройдена |

## Свидетельства предыдущего шага (до ANSWER-4)

Следующие результаты относятся к версии `51a932fd7c5a12190043431a01399eb6c6df5139`,
а не к исправлениям нынешнего шага. Они сохранены как история; актуальные
результаты и идентификация приведены ниже.

База кода: `bc02be1c1f17c7f317982fd63747c068310b50ca`.
Изменения пока в worktree задачи; коммит кода выполняет пульт после шага.
Карта регенерирована командой `python3 scripts/codebase_map.py`.
`git diff --check` прошёл. Проверка `python3 scripts/guard.py
/Users/al.sidorenko/projects/artel/.artel/projects/artel/tasks/01MA2513R46NC4A65ZSC6VW5YK/PLAN.md`
вернула `GUARD: ок (1 файлов)`, exit 0; статус эскалации валиден.

Команда AC-5:

```sh
python3 /Users/al.sidorenko/projects/artel/orchestrator/artel.py plank-run 01MA2513R46NC4A65ZSC6VW5YK test_delivery.py
```

Итог: 1 passed, 0.06 с, код 0. Планка и постоянные тесты других задач не правились.

Свидетельства до реализации уже записаны Оператором в ANSWER-3: на той же
базе red2.log — 55 failed, 1 passed за 214.76 с; 77 EXPERIMENT с подтверждённой
уборкой, 6 emergency, максимум опыта 9.828352 с и уборки 0.095211 с по записке
автора тестов. Это внешние свидетельства; здесь повторно не воспроизводились.
Зелёный прогон временного стаба (56 passed) из ANSWER-3 не засчитывается
как проверка текущего кода. Индивидуальные времена стаба неизвестны.

Планка `_experiment.py` задаёт независимые границы: опыт 48 с с отсечкой
45 с, намеренная неисправность 8 с после fault_entered, аварийная уборка
8 с. Она проверяет отсутствие собственных процессов и ресурсов отдельно
от уборки стендом, в том числе для отдельных сеансов. Эти значения не
менялись. Результаты текущей реализации фиксируются после её прогона.

### Обычный прогон реализации

```sh
python3 -m pytest tests/test_01m70s13qh8bae8jet84dpza7b_compose_paths.py tests/test_01m6paj61d4pyap79adrpa6mwv_compose_run.py -p no:cacheprovider -p timeout -o timeout=120 -x -q
```

Итог: **145 passed, 1 error in 235.55s**, exit 1. Весь `compose_paths`
прошёл, включая 19 вариантов уборки и три варианта второго config.
Первый тест `compose_run::test_ac3_plank_run_argv_and_outcome_from_report[False]`
не дошёл до проверки: `Stand.install_docker`, строка 434,
`self.sock.bind(str(self.socket_path))` → `PermissionError: [Errno 1] Operation
not permitted`, зерно 1412876055. Это ограничение среды при setup,
а не провал assert и не таймаут Docker. Опция `-x` остановила прогон на
первом таком отказе, повторов/подмен bind не было.

### Матрица восьми случаев реализации

«Обычный» ниже — результат существующего теста в модуле; он не заменяет
опыт на изолированной копии. «Ожидает» означает, что свидетельства ещё нет.

| Случай | Обычный без задержки | Копия: 0 с | Копия: 1.25 с |
|---|---|---|---|
| paths: уборка/socket_refusal | passed | ожидает Оператора | ожидает Оператора |
| paths: уборка/config_timeout | passed | ожидает Оператора | ожидает Оператора |
| paths: уборка/ni_timeout | passed | ожидает Оператора | ожидает Оператора |
| paths: второй config/timeout | passed | ожидает Оператора | ожидает Оператора |
| run: первый config/code | не исполнен | ожидает Оператора | ожидает Оператора |
| run: первый config/not_json | не исполнен | ожидает Оператора | ожидает Оператора |
| run: первый config/hang | не исполнен | ожидает Оператора | ожидает Оператора |
| run: hanging_context_inspect | не исполнен | ожидает Оператора | ожидает Оператора |

Отрицательные опыты текущей реализации ещё не исполнены. Запрошен полный
набор AC-1–AC-3: журнал до действия; no_ready/early_exit; control_foreign/
control_plain; old_ready/old_pid; unbounded_prepare/wait_completion;
earlier/first_for_second/wrong_argv; wrong_cause/code_to_json/json_to_code;
limit_two/limit_none. Их аварийные исходы и отсутствие сирот нельзя
вывести из зелёного обычного прогона. Внешние пределы 48/45/8/8 с заданы
планкой выше; фактические длительности и отдельная проверка уборки
текущего кода ожидаются от Оператора. Локальный полный набор tests/ не
запускался; новых постоянных тестов и искусственной задержки нет.

### Идентификация поставки

Исходный HEAD указан выше. После шага пульт зафиксирует незакоммиченный код;
для внешнего прогона нужен именно полученный коммит с этими суммами файлов:

| Файл | SHA256 |
|---|---|
| `tests/test_01m70s13qh8bae8jet84dpza7b_compose_paths.py` | `acba4186d6a3e3e4f46b867455c356a42a8948f8ba85884a57987a913c1c257b` |
| `tests/test_01m6paj61d4pyap79adrpa6mwv_compose_run.py` | `d534cfca3f8c7f1c58f93585704c3f41626525c1bb4944673b47563600170a91` |
| `docs/codebase-map.md` | `efde6a5a12f6037a1a01a7cacd6cb2d11bd7eac41e0a3de7cd067e2e8ec8c195` |

## Исправление по ANSWER-4

Оператор проверил версию `51a932fd7c5a12190043431a01399eb6c6df5139`:
54 passed, 2 failed за 222.34 с. Источник — ANSWER-4, протокол
`/Users/al.sidorenko/projects/artel/.artel/docker-ready-20261217/dev.log`.
Два early_exit выявили PermissionError при сигнале уже вышедшей группе;
обычный прогон обоих модулей Оператор не повторял. Эти результаты не
являются проверкой исправления ниже и не закрывают AC-4.

В обоих `await_docker_ready` (paths:223, run:265) сделано одинаково:

1. `select` ждёт оставшееся время до абсолютного срока 5 с; готовый R
   принимается, EOF без R даёт ошибку подготовки. Удалён `poll` после
   пустого select: если имитатор успел записать R и завершиться между
   select и poll, следующий select прочитает R. Родитель закрыл свою
   копию пишущего конца до входа в помощник; ожидание не зависит от
   завершения зависшего действия.
2. При ошибке подготовки `poll` исключает сигнал уже вышедшему процессу;
   `getpgid(pid) == pid` проверяет отдельную группу собственного имитатора,
   который конструктор запустил с `start_new_session=True`. Повторный poll
   перед сигналом учитывает выход во время проверки группы.
3. ProcessLookupError/PermissionError при проверке группы или сигнале
   допускаются только при подтверждённом poll выходе; для живого процесса
   ошибка пробрасывается. Чужой группе сигнал не посылается.
4. `REAL_POPEN.wait(timeout=5)` и закрытие потоков находятся во вложенных
   finally, поэтому выполняются также при ошибке сигнала/группы. Закрытие
   обоих концов pipe остаётся в finally конструктора. Пределы 5/5 с,
   RuntimeError подготовки и секундный предел действия сохранены.

Существующие тестовые функции, их assert, docstring и параметризация
в этом шаге не изменены. Изменения — только два помощника и производная
карта; планка не менялась. Новых постоянных тестов нет.

### Локальные проверки исправления

Разовые малые проверки помощника сохранены ниже в разделе «Код разовой
проверки ANSWER-4». Временный исполняемый файл —
`/tmp/artel-docker-ready-answer4-check.py`; cwd — worktree задачи.
Он не запускает Docker или испытуемые дочерние процессы, не требует bind/ps
и не заменяет AC-1–AC-3; режим --baseline только читает прежний код через git show.

```sh
python3 /tmp/artel-docker-ready-answer4-check.py -v
python3 /tmp/artel-docker-ready-answer4-check.py --baseline ReadyChecks.test_ready_after_empty_select ReadyChecks.test_exited -v
```

Первая команда: **12 tests, OK, 0.010 с, exit 0**; каждый метод проверяет
оба стенда (24 отдельных случая). Покрыты R после пустого select и выхода,
EOF уже вышедшего, живая и чужая группа, выход перед getpgid/сигналом,
PermissionError и ProcessLookupError при живом/вышедшем процессе,
ошибка wait с закрытием потоков, истечение абсолютного срока подготовки.

Вторая команда подставляет в память отдельного процесса прежние помощники
из `51a932fd7c5a12190043431a01399eb6c6df5139`, не меняя файлы worktree:
**2 tests, failures=2, errors=2, 0.004 с, exit 1**. Гонка R/выход в обоих
стендах даёт RuntimeError «ранний выход без готовности»; два других провала
фиксируют сигнал уже завершившемуся процессу. Таким образом, проверки
различают обе причины возврата. Это проверка малых моделей расписания,
а не протокол реальных процессов из планки.

Команда существующих сценариев paths (19 + 3 варианта):

```sh
python3 -m pytest tests/test_01m70s13qh8bae8jet84dpza7b_compose_paths.py -k 'env_copy_removed_on_every_exit or second_config_failure_refused_with_argv' -p no:cacheprovider -p timeout -o timeout=120 -q
```

Результат: **22 passed, 123 deselected in 52.16s**, exit 0.

AC-5 повторяется штатной командой:

```sh
python3 /Users/al.sidorenko/projects/artel/orchestrator/artel.py plank-run 01MA2513R46NC4A65ZSC6VW5YK test_delivery.py
```

Результат пульта: **1 passed in 0.06s**, exit 0 (pytest session: 0.08 с).

Карта регенерирована `python3 scripts/codebase_map.py`, exit 0.
`git diff --check` — exit 0. Полный набор tests/ не запускался;
недоступные bind/ps повторно не запускались по ANSWER-4.

Проверка итогового PLAN со статусом escalate:
`python3 scripts/guard.py /Users/al.sidorenko/projects/artel/.artel/projects/artel/tasks/01MA2513R46NC4A65ZSC6VW5YK/PLAN.md`
— `GUARD: ок (1 файлов)`, exit 0.

### Матрица свидетельств шага ANSWER-4

| Свойство | После ANSWER-4 | Что ещё нужно |
|---|---|---|
| R после пустого select и выхода | Малые проверки обоих помощников зелёные; прежняя версия красная | Полная реальная планка |
| EOF/early_exit, wait/close | Малые проверки обоих помощников зелёные; прежняя версия сигнализирует вышедшему | Реальные early_exit paths_context/run_context |
| Живая собственная группа, отказы сигнала | Проверены принадлежность, ограниченное wait и закрытие, ошибки живого процесса не скрываются | Независимая проверка процессов и ресурсов |
| Прежние assert, argv, уборка, секунды, <30 с | Тестовые функции не изменены в этом шаге; AC-5 зелёный; 22 варианта paths зелёные; матрица сохранности выше | Обычный прогон обоих модулей новой версии |
| Все 8 случаев × 0/1.25 с | Для исправленной версии ещё нет внешних свидетельств | Все 16 исходов EXPERIMENT |
| Отрицательные AC-1–AC-3 | Малые проверки не засчитываются как реальные опыты | no_ready, early_exit, old_ready/old_pid, control_foreign/control_plain, unbounded_prepare/wait_completion, earlier/first_for_second/wrong_argv, wrong_cause/code_to_json/json_to_code, limit_two/limit_none |
| Пределы независимой страховки | Прежние 48 с опыт, 45 с отсечка, 8 с неисправность, 8 с уборка | Фактические elapsed/cleanup_elapsed и emergency, раздельно штатная и аварийная уборка |

### Идентификация поставки шага ANSWER-4

Родительский HEAD — `51a932fd7c5a12190043431a01399eb6c6df5139`.
Новые изменения оставлены в worktree для штатного автокоммита пульта после
шага; его SHA ещё не существует на момент записи. Внешний прогон должен
использовать этот новый коммит с суммами ниже, а не родительский HEAD.

| Файл | SHA256 |
|---|---|
| `tests/test_01m70s13qh8bae8jet84dpza7b_compose_paths.py` | `cc64bd3ef04330ccf62cc0261375ed059ede36db0ca5a7c072193c7943552c18` |
| `tests/test_01m6paj61d4pyap79adrpa6mwv_compose_run.py` | `96d4746bf49a912197fdf1c3f591c7ca0566d19ff4ccab24bdc9a90078cdc3d0` |
| `docs/codebase-map.md` | `dcbb1313e17556e0a9e54d044f398dda3739961f3f763a661c3ad12b37806cc2` |

## Код разовой проверки ANSWER-4

Полный текст для воспроизведения приведённых малых проверок (сохранить
во временный файл по имени из команд выше). Это документные свидетельства
текущего шага, не дополнение постоянного набора или зафиксированной планки.

```python
"""Разовые малые проверки ANSWER-4; без процессов, bind и ps."""
import importlib
import io
import subprocess
import sys
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path.cwd()))
MODULES = [importlib.import_module("tests." + name) for name in (
    "test_01m70s13qh8bae8jet84dpza7b_compose_paths",
    "test_01m6paj61d4pyap79adrpa6mwv_compose_run",
)]
if "--baseline" in sys.argv:
    sys.argv.remove("--baseline")
    import ast
    for module in MODULES:
        rel = "tests/" + module.__name__.split(".")[-1] + ".py"
        source = subprocess.check_output([
            "git", "show", "51a932fd7c5a12190043431a01399eb6c6df5139:" + rel
        ], text=True)
        node = next(n for n in ast.parse(source).body
                    if isinstance(n, ast.FunctionDef) and n.name == "await_docker_ready")
        exec(compile(ast.Module(body=[node], type_ignores=[]), rel, "exec"), module.__dict__)


class ReadyChecks(unittest.TestCase):
    def check_case(self, mode):
        for module in MODULES:
            with self.subTest(module=module.__name__, mode=mode), ExitStack() as stack:
                proc = Mock(pid=31415)
                proc.stdin, proc.stdout, proc.stderr = [io.BytesIO() for _ in range(3)]
                proc.poll.return_value = None
                clock = stack.enter_context(patch.object(module, "REAL_MONOTONIC", side_effect=[0, 0, 0]))
                select = stack.enter_context(patch.object(module.select, "select", return_value=([7], [], [])))
                read = stack.enter_context(patch.object(module.os, "read", return_value=b""))
                group = stack.enter_context(patch.object(module.os, "getpgid", return_value=proc.pid))
                kill = stack.enter_context(patch.object(module.os, "killpg"))
                wait = stack.enter_context(patch.object(module.REAL_POPEN, "wait", return_value=0))
                error, message = RuntimeError, "выход без готовности"
                if mode == "ready_after_empty_select":
                    select.side_effect = [([], [], []), ([7], [], [])]
                    read.return_value = b"R"
                    # Процесс уже завершился после R; poll не должен обогнать чтение.
                    proc.poll.return_value = 3
                    module.await_docker_ready(proc, 7)
                    read.assert_called_once_with(7, 1)
                    wait.assert_not_called()
                    kill.assert_not_called()
                    self.assertTrue(all(not s.closed for s in (proc.stdin, proc.stdout, proc.stderr)))
                    continue
                if mode == "exited":
                    proc.poll.return_value = 3
                elif mode == "foreign_group":
                    group.return_value = 999
                    message = "вне собственной группы"
                elif mode in ("permission_alive", "lookup_alive"):
                    error = PermissionError if mode == "permission_alive" else ProcessLookupError
                    kill.side_effect = error("live signal refused")
                    message = "live signal refused"
                elif mode in ("permission_exited", "lookup_exited"):
                    proc.poll.side_effect = [None, None, 3]
                    kill.side_effect = PermissionError() if mode == "permission_exited" else ProcessLookupError()
                elif mode == "exited_before_signal":
                    proc.poll.side_effect = [None, 3]
                elif mode == "exited_before_getpgid":
                    proc.poll.side_effect = [None, 3]
                    group.side_effect = ProcessLookupError()
                elif mode == "wait_error":
                    wait.side_effect = subprocess.TimeoutExpired("docker", 5)
                    error, message = subprocess.TimeoutExpired, "5 seconds"
                elif mode == "deadline":
                    clock.side_effect = [0, 0, 5.01]
                    select.return_value = ([], [], [])
                    message = "нет готовности за 5 с"
                with self.assertRaisesRegex(error, message):
                    module.await_docker_ready(proc, 7)
                wait.assert_called_once_with(proc, timeout=5)
                self.assertTrue(all(s.closed for s in (proc.stdin, proc.stdout, proc.stderr)))
                if mode in ("exited", "foreign_group", "exited_before_signal", "exited_before_getpgid"):
                    kill.assert_not_called()
                else:
                    kill.assert_called_once_with(proc.pid, module.signal.SIGKILL)
                if mode == "exited":
                    group.assert_not_called()
                if mode == "deadline":
                    select.assert_called_once_with([7], [], [], 5.0)
                    read.assert_not_called()

    def test_ready_after_empty_select(self):
        self.check_case("ready_after_empty_select")

    def test_exited(self):
        self.check_case("exited")

    def test_live_group(self):
        self.check_case("live_group")

    def test_foreign_group(self):
        self.check_case("foreign_group")

    def test_permission_alive(self):
        self.check_case("permission_alive")

    def test_lookup_alive(self):
        self.check_case("lookup_alive")

    def test_permission_exited(self):
        self.check_case("permission_exited")

    def test_lookup_exited(self):
        self.check_case("lookup_exited")

    def test_exited_before_signal(self):
        self.check_case("exited_before_signal")

    def test_exited_before_getpgid(self):
        self.check_case("exited_before_getpgid")

    def test_wait_error(self):
        self.check_case("wait_error")

    def test_deadline(self):
        self.check_case("deadline")


if __name__ == "__main__":
    unittest.main()
```


## Исправление по ANSWER-5

Исходный HEAD `8612895a1e1a492c8ca11461ae42254d2bbd9321`; БД перед записью
артефактов сверена командой `artel.py show`: `in_dev`, ветка задачи верна.
REVIEW отсутствует. Исходное дерево чистое. Этот шаг меняет только
`await_docker_ready` в двух файлах зон (paths:223, run:265) и производную карту.
Существующие тестовые функции, assert и параметры, планка не изменялись.

### Причина возврата и внешние свидетельства прежней версии

ANSWER-5: штатная планка на исходном HEAD — **54 passed, 2 failed / 236.66 с**,
код pytest 1; оба early_exit прошли. Обычный прогон двух модулей не проводился.
Прочитан полный `dev2.log` по адресу
`/Users/al.sidorenko/projects/artel/.artel/docker-ready-20261217/dev2.log`;
SHA256 `1b1e164bcd095eff526af57521355ef9f25b25ac6bbc0c61eafa45bf38c567e5`.
Протокол содержит только две строки EXPERIMENT упавших случаев; индивидуальные
длительности успешных опытов из общей длительности не выводятся.

| Опыт прежней версии | elapsed, с | emergency | before_cleanup | resources_before_cleanup | cleanup_elapsed, с | processes_absent / resources_absent |
|---|---:|---|---|---|---:|---|
| paths_config / old_pid | 11.913327958 | false | [32673] | [] | 0.051667834 | true / true |
| run_hang / old_pid | 11.572162458 | false | [32982] | [] | 0.050314916 | true / true |

`emergency=false` означает возврат проверяемого вызова до watchdog, а не
исправную уборку стенда: в каждом случае остался один процесс, снятый
независимой уборкой. Ошибка «процесс вне собственной группы» была перекрыта
`TimeoutExpired` от wait(5). Эти два опыта не засчитываются зелёными.
Они имели прежние независимые границы: опыт 48 с, отсечка 45 с,
намеренная неисправность 8 с, уборка 8 с.

### Изменение и сохранность

1. До ожидания готовности сохраняется реальный `own_group = os.getpgid(proc.pid)`
   живого конкретного Popen. Его вызов конструктора уже имеет
   `start_new_session=True`; создание нового сеанса завершено до возврата
   конструктора. Получение группы не основывается на равенстве PID/PGID.
2. После ошибки подготовки сигнал разрешён лишь живому Popen, чья текущая
   группа совпала с сохранённой, положительна и отличается от группы родителя.
   Непосредственно перед сигналом повторяются getpgid и poll; сменившаяся
   группа не получает сигнал. Между системными вызовами нет атомарной гарантии,
   поэтому прежняя обработка выхода между проверкой и сигналом сохраняется.
3. ProcessLookupError/PermissionError при получении исходной группы допустимы
   только после подтверждённого выхода. При уборке прежнее правило ошибок
   живого процесса сохранено. wait(timeout=5) и закрытие потоков остаются во
   вложенных finally; конструктор закрывает pipe. Ожидание R/EOF до абсолютного
   срока 5 с и отсутствие poll между select и чтением не изменены.
4. Защита не зависит от названия опыта, алиаса PID, содержимого планки или
   конкретных чисел из неё. Новых постоянных тестов и задержек нет. Боевой
   код, секундный предел исполнения, часы, лимиты CI не менялись.

Матрица сохранности выше действует: весь diff этого шага — только помощники
и карта, ни одна прежняя тестовая функция не затронута. К двум её строкам
добавляются свидетельства:

| Свойство | Проверка исправления ANSWER-5 | Ограничение свидетельства |
|---|---|---|
| Уборка своего запуска при PID ≠ PGID | Малые проверки обоих помощников проходят; прежние помощники красные | Реальные old_pid требуют внешней планки |
| Запрет сигнала родителю и другой группе | parent_group, invalid_group, changed_group, changed_before_signal | Модель системных вызовов |
| early_exit и finally | exited, exit_at_capture, exit_at_cleanup, exit_before_signal; ошибки сигнала и wait | Реальный early_exit предстоит повторить новой версии |
| Готовность и предел | ready, ready_after_empty, deadline | Проверка помощника без дочерних процессов |
| Прежние assert, argv, секунды и уборка paths | 22 существующих варианта зелёные; AC-5 зелёный | Не заменяет задержанные копии и compose_run |

### Проверки этого шага

Разовые малые проверки не запускают процессы, Docker, bind или ps.
Полный воспроизводимый текст сохранён ниже; постоянный набор не расширяется.

```sh
python3 /tmp/artel-docker-ready-answer5-check.py -v
python3 /tmp/artel-docker-ready-answer5-check.py --baseline ReadyChecks.test_aliased_pid_cleanup -v
```

Первая команда: **3 tests, OK / 0.012 с**, exit 0: 18 режимов каждого из
двух стендов, всего 36 случаев. Вторая подставляет в память отдельного
интерпретатора прежний помощник из исходного HEAD: **1 test, failures=2 /
0.002 с**, exit 1. В обоих стендах диагностируется запрет собственной группы
при отличающемся видимом PID. Worktree при красной фазе не менялся.

```sh
python3 -m pytest tests/test_01m70s13qh8bae8jet84dpza7b_compose_paths.py -k 'env_copy_removed_on_every_exit or second_config_failure_refused_with_argv' -p no:cacheprovider -p timeout -o timeout=120 -q
python3 /Users/al.sidorenko/projects/artel/orchestrator/artel.py plank-run 01MA2513R46NC4A65ZSC6VW5YK test_delivery.py
```

Первая команда: **22 passed, 123 deselected / 55.69 с**, exit 0.
Вторая: **1 passed / 0.06 с**, exit 0 по итогу пульта (pytest session 0.08 с).
`python3 scripts/codebase_map.py` и `git diff --check` — exit 0.
Недоступные bind/ps и полный набор tests/ не запускались. Новая реальная
планка и обычный прогон обоих модулей остаются Оператору по ANSWER-5.

Проверка итогового PLAN со статусом escalate:
`python3 scripts/guard.py /Users/al.sidorenko/projects/artel/.artel/projects/artel/tasks/01MA2513R46NC4A65ZSC6VW5YK/PLAN.md`
— `GUARD: ок (1 файлов)`, exit 0.

### Идентификация поставки ANSWER-5

Исходный HEAD выше — родитель будущего автокоммита. Незакоммиченный код
оставлен пульту; SHA исправленной версии нужно взять после его автокоммита.
Суммы проверенного рабочего дерева:

| Файл | SHA256 |
|---|---|
| `tests/test_01m70s13qh8bae8jet84dpza7b_compose_paths.py` | `3c8f1d8ba882e6d6483caf542b88d8093b2b77d5ee7ea9f28bd47ebfc15ec5e5` |
| `tests/test_01m6paj61d4pyap79adrpa6mwv_compose_run.py` | `b349f31199cdf6fe5c19b25c86ade52270c9b40b60882354a500c064a377ac0b` |
| `docs/codebase-map.md` | `bf668e11579d846f7a4e673d7dbd5a1c15ff5c0f64e00126682950b70b72431c` |

### Код разовых малых проверок ANSWER-5

Сохранить следующий блок как `/tmp/artel-docker-ready-answer5-check.py`,
исполнять из рабочего каталога задачи командами выше. Это документное
свидетельство, не дополнение зафиксированной планки или постоянного набора.

```python
"""Разовые малые проверки ANSWER-5: без процессов, bind и ps."""
import ast
import importlib
import io
import subprocess
import sys
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace

sys.path.insert(0, str(Path.cwd()))
MODULES = [importlib.import_module("tests." + name) for name in (
    "test_01m70s13qh8bae8jet84dpza7b_compose_paths",
    "test_01m6paj61d4pyap79adrpa6mwv_compose_run",
)]
if "--baseline" in sys.argv:
    sys.argv.remove("--baseline")
    for module in MODULES:
        rel = "tests/" + module.__name__.split(".")[-1] + ".py"
        source = subprocess.check_output([
            "git", "show", "8612895a1e1a492c8ca11461ae42254d2bbd9321:" + rel
        ], text=True)
        node = next(n for n in ast.parse(source).body
                    if isinstance(n, ast.FunctionDef) and n.name == "await_docker_ready")
        exec(compile(ast.Module(body=[node], type_ignores=[]), rel, "exec"), module.__dict__)


class ReadyChecks(unittest.TestCase):
    def check_case(self, mode):
        for module in MODULES:
            with self.subTest(module=module.__name__, mode=mode), ExitStack() as stack:
                proc = SimpleNamespace(pid=31415, stdin=io.BytesIO(),
                                       stdout=io.BytesIO(), stderr=io.BytesIO())
                state = dict(exited=False, groups=0, selected=0)
                group_id = 27182 if mode == "alias" else proc.pid
                if mode == "parent_group":
                    group_id = 999
                if mode == "invalid_group":
                    group_id = 0
                if mode == "exited":
                    state["exited"] = True
                events = []

                def poll():
                    events.append("poll")
                    return 3 if state["exited"] else None

                def getgroup(pid):
                    self.assertEqual(pid, proc.pid)
                    state["groups"] += 1
                    events.append("group")
                    n = state["groups"]
                    if mode == "exit_at_capture" and n == 1:
                        state["exited"] = True
                        raise ProcessLookupError()
                    if mode == "exit_at_cleanup" and n == 2:
                        state["exited"] = True
                        raise ProcessLookupError()
                    if mode == "exit_before_signal" and n == 3:
                        state["exited"] = True
                    if mode == "changed_group" and n >= 2:
                        return 55555
                    if mode == "changed_before_signal" and n >= 3:
                        return 55555
                    return group_id

                def select_ready(*args):
                    state["selected"] += 1
                    if mode == "ready_after_empty" and state["selected"] == 1:
                        state["exited"] = True
                        return ([], [], [])
                    return ([], [], []) if mode == "deadline" else ([7], [], [])

                def kill(group, sig):
                    events.append("kill")
                    self.assertEqual(group, group_id)
                    self.assertEqual(sig, module.signal.SIGKILL)
                    self.assertFalse(state["exited"])
                    if mode in ("permission_exit", "lookup_exit"):
                        state["exited"] = True
                    if mode.startswith("permission"):
                        raise PermissionError("signal refused")
                    if mode.startswith("lookup"):
                        raise ProcessLookupError("signal refused")

                proc.poll = poll
                stack.enter_context(patch.object(module.os, "getpgid", side_effect=getgroup))
                stack.enter_context(patch.object(module.os, "getpgrp", return_value=999))
                signal_mock = stack.enter_context(patch.object(module.os, "killpg", side_effect=kill))
                wait = stack.enter_context(patch.object(module.REAL_POPEN, "wait", return_value=0))
                stack.enter_context(patch.object(module.select, "select", side_effect=select_ready))
                ready = mode in ("ready", "ready_after_empty")
                stack.enter_context(patch.object(module.os, "read", return_value=b"R" if ready else b""))
                stack.enter_context(patch.object(module, "REAL_MONOTONIC",
                    side_effect=[0, 0, 5.01] if mode == "deadline" else [0, 0, 0]))
                error, message = RuntimeError, "выход без готовности"
                if mode in ("parent_group", "invalid_group", "changed_group"):
                    message = "вне собственной группы"
                elif mode == "changed_before_signal":
                    message = "группа процесса изменилась"
                elif mode == "permission_alive":
                    error, message = PermissionError, "signal refused"
                elif mode == "lookup_alive":
                    error, message = ProcessLookupError, "signal refused"
                elif mode == "wait_error":
                    wait.side_effect = subprocess.TimeoutExpired("docker", 5)
                    error, message = subprocess.TimeoutExpired, "5 seconds"
                elif mode == "deadline":
                    message = "нет готовности за 5 с"
                if ready:
                    module.await_docker_ready(proc, 7)
                    wait.assert_not_called()
                    signal_mock.assert_not_called()
                    self.assertTrue(all(not s.closed for s in (proc.stdin, proc.stdout, proc.stderr)))
                    continue
                with self.assertRaisesRegex(error, message):
                    module.await_docker_ready(proc, 7)
                wait.assert_called_once_with(proc, timeout=5)
                self.assertTrue(all(s.closed for s in (proc.stdin, proc.stdout, proc.stderr)))
                no_signal = ("exited", "exit_at_capture", "exit_at_cleanup", "exit_before_signal",
                             "parent_group", "invalid_group", "changed_group", "changed_before_signal")
                if mode in no_signal:
                    signal_mock.assert_not_called()
                else:
                    signal_mock.assert_called_once_with(group_id, module.signal.SIGKILL)
                    self.assertEqual(events[events.index("kill") - 1], "poll")
                if mode == "exited":
                    self.assertEqual(state["groups"], 0)

    def test_aliased_pid_cleanup(self):
        """Ловит мутацию: сравнение PGID с видимым PID оставляет своего ребёнка."""
        self.check_case("alias")

    def test_cleanup_safety(self):
        """Ловит мутацию: сигнал родительской или сменившейся группе либо вышедшему."""
        for mode in ("live", "parent_group", "invalid_group", "changed_group",
                     "changed_before_signal", "exited", "exit_at_capture",
                     "exit_at_cleanup", "exit_before_signal", "permission_alive",
                     "lookup_alive", "permission_exit", "lookup_exit", "wait_error"):
            self.check_case(mode)

    def test_readiness_and_deadline(self):
        """Ловит мутацию: poll опережает R или снимается предел подготовки."""
        for mode in ("ready", "ready_after_empty", "deadline"):
            self.check_case(mode)


if __name__ == "__main__":
    unittest.main()
```

## Эскалация

- **Вопросы** — выполнить ли предусмотренный ANSWER-5 внешний прогон новой
  версии после автокоммита пульта? Рекомендуемый ответ: выполнить обе команды
  ниже на коммите с указанными суммами, вернуть SHA, коды завершения, полные
  протоколы и все EXPERIMENT. Альтернатива: остановить задачу до доступной
  среды. Дефолт при молчании — остановка, локальные модели не заменяют AC-4.
- **Контекст** — устранено равенство видимого PID и PGID; собственная группа
  сохраняется до ожидания и сверяется перед сигналом, группа родителя
  исключается. Защита early_exit, пределы, finally сохранены. 36 малых случаев
  зелёные, прежний помощник красный для PID/PGID в обоих стендах. 22 варианта
  paths и AC-5 зелёные. Планка не менялась, ограничения среды не обходились.
- **Блокирует** — обычный прогон обоих модулей исправленной версии, реальные
  AC-1–AC-3 с отдельной проверкой штатной/аварийной уборки и завершение AC-4.
  Нельзя поставить ready по результатам отклонённого HEAD или малых моделей.

Команды Оператору из worktree после автокоммита:

```sh
git rev-parse HEAD
python3 -m pytest tests/test_01m70s13qh8bae8jet84dpza7b_compose_paths.py tests/test_01m6paj61d4pyap79adrpa6mwv_compose_run.py -p no:cacheprovider -p timeout -o timeout=120 -q
PYTEST_ADDOPTS=-s python3 /Users/al.sidorenko/projects/artel/orchestrator/artel.py plank-run 01MA2513R46NC4A65ZSC6VW5YK
```

Нужны результаты всех восьми случаев × 0/1.25 с и отрицательных опытов,
включая оба old_pid и оба early_exit, source_sha256/copy, elapsed, emergency,
before_cleanup, resources_before_cleanup, cleanup_elapsed,
processes_absent/resources_absent. Пределы независимой страховки 48/45/8/8 с
не меняются. Сигнал страховки либо остатки до независимой уборки нельзя
выдать за исправную уборку стендом. Полноту свидетельств AC-4 оценивает
Оператор после получения протоколов.
