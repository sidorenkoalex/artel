---
task: 01MA8X7X9F75DY0AHFX09X3G2F
type: plan
author_role: developer
status: ready
schema_version: 5
---

# PLAN: Раздельный учёт тарифных начислений и факта CLI до планки

## Подход

Актуальный итог: причина потери цены исправлена, недоступный опыт и AC-4–5 подтверждены Оператором в ANSWER-3 на текущем дереве. Контрольные суммы и дифф совпали; эскалация закрыта, PLAN ready. Итоговая сверка приведена в разделе «Закрытие эскалации по ANSWER-3»; прежние результаты и пакет передачи сохранены ниже как история.

Сохранить `rounds.count` и прежнюю CLI-статистику. Добавить чистое чтение записанной тарифной цены KNOWN/PARTIAL в `spend.py`, отдельный подсчёт известных частей и покрытия в `rounds.py`, представление в `report.py`. Денежные тарифные значения складывать как Decimal; отсутствующее измерение хранить отдельно от нуля. Источник доказывается маркером журнала, цена читается только из основного поля начисления, без пересчёта по токенам или каталогу.

В таблице сохранить CLI-столбец и добавить тарифную пару с пояснениями каждой половины. Статистика тарифов считается по суммам задач с измерением; у каждой половины свои n, число неполных и исключённых задач. Публичная `rounds_html` и прежний `_rounds_html` ведут в одно представление, используемое готовым отчётом.

## Шаги

1. Добавить чтение тарифной цены и независимый подсчёт покрытия по ролям, сохранив пишущие ветви и `rounds.count`.
2. Подключить отдельные пары и статистику известных частей к таблице отчёта; пояснить точность, окно, неполноту и отсутствие измерения.
3. Прогнать закреплённые проверки и тесты затронутых модулей, обновить карту кода и проверить PLAN через guard.

Шаги 1–3 выполнены, включая исправление разбора двоеточий в модели. Недоступный в среде роли опыт подтверждён Оператором в ANSWER-3 на итоговом содержимом дерева. В текущем шаге закрытия эскалации реализация и закреплённые тесты не менялись.

## Покрытие требований

| Требование | Шаг |
|---|---|
| 1: прежняя CLI-пара и источник | 1, 2, 3 |
| 2: записанные KNOWN/PARTIAL, без finished и дедупликации сумм | 1, 3 |
| 3: точность и различение неполных измерений | 1, 2, 3 |
| 4: статистика известных частей по задачам | 2, 3 |
| 5: прежние окно, проекты и прочие показатели | 1, 2, 3 |
| 6: изолированные малые проверки и неизменность прежних тестов | 3 |

## Влияние на систему

БД сверена командой `artel.py show 01MA8X7X9F75DY0AHFX09X3G2F`: задача in_dev, ветка и проект соответствуют миссии. Исходный HEAD `02d4202606a76e014c8db6289fa1237d1154ec74`, база SPEC `4e0f3b6c2a8e04369a7adcab640df477e942623a`; рабочее дерево чистое. REVIEW отсутствует.

Меняется только чтение переданных строк и HTML блока. Роль Оператора получает явно подписанную прежнюю CLI-пару и отдельную тарифную пару вместо единственного денежного столбца. Контракт задан требованиями 1–6 SPEC и ANSWER-1; команды и инструкции ролей не меняются. Входы `tasks`/`steps`, окно по `created_at`, группировка проектов и маршрут команды report сохраняются. Начисление spent_usd, писатели KNOWN/PARTIAL, калибровка, пороги и гейты не меняются. Откат — revert изменения кода и карты.

Дополнительных правок тестов нет: свойства AC-1–3 уже покрыты закреплёнными методами `MetricsHtmlTest.test_ac1_rounds_tariff_sources_and_repeated_completion`, `test_ac2_rounds_tariff_zero_missing_and_partial_history`, `test_ac3_rounds_tariff_statistics_use_measured_task_populations` в `tests/test_report.py`. Дубликаты не добавляются. Сохранённые свойства проверяются существующими файлами из AC-5. Разовые свидетельства подключения AC-4 и совместимости AC-5 на итоговом дереве переданы Оператором в ANSWER-3; приёмка отдельно сверяет итоговый SHA. Зелёные малые тесты не заменяют эти свидетельства.

## Риски

Деньги в хвосте повреждённой записи не должны становиться ценой; PARTIAL с причиной обрыва должна читаться полностью. Ноль, отсутствующая цена и частичная цена различаются до суммирования. Общая пометка частичности не должна переносить сбой developer на половину «до планки».

## Предложения системе

На исправленном дереве текущего шага повторился отказ test_step_cost.py:857 из-за запрета /bin/ps и недоступного kern.maxprocperuid: 1 failed, 179 passed, 508 subtests passed in 9.07s. Старое ANSWER-2 не подтверждает изменённое дерево; потребуется новое свидетельство Оператора. Ограничения и тесты сохранены.

В PATH шага отсутствует `cat` (два чтения завершились command not found); для чтения достаточно доступного `sed`. Стоит согласовать перечень базовых утилит с окружением роли.

Выборочный прогон пяти модулей: `test_step_cost.py::CmdRunCostTest::test_no_warning_below_the_threshold` падает из-за предупреждений runner о недоступных kern.maxprocperuid и `/bin/ps` (Operation not permitted), а не предупреждения бюджета. Остальные 179 тестов и 508 subtests прошли. Требуется изоляция проверки предупреждения бюджета от диагностики процессов либо подтверждение этого теста Оператором в разрешённой среде; тест и ограничения роли не изменяются.

`plank-run <id>` без имени файла сообщает «планки нет» для задачи с закреплёнными методами и manual-маркерами; штатный `plank-run <id> tests/test_report.py` успешно проверяет их. Предложение: подсказка отказа должна называть доступные долгоживущие файлы задачи.

## Проверки

Ниже сохранены результаты первого шага. Актуальное подтверждение того же содержимого и закрытие ограничения среды приведены в разделе «Закрытие эскалации по ANSWER-2».

Проверено незакоммиченное дерево на HEAD `02d4202606a76e014c8db6289fa1237d1154ec74` в worktree задачи. Python 3.13.12 из `.artel/venv`, macOS, pytest 9.1.1, pytest-timeout 2.4.0; песочница workspace-write, подтверждения запрещены. Приложений PLAN нет. Полный набор не запускался.

1. `python3 -m pytest tests/test_report.py tests/test_rounds.py tests/test_01m59dp2gv3san54m562cqy42r_rounds.py tests/test_step_cost.py tests/test_token_rate_divergence.py -q -p no:cacheprovider -p timeout -o timeout=120` — **1 failed, 179 passed, 508 subtests passed in 9.08s**, exit 1. Единственное падение — `tests/test_step_cost.py::CmdRunCostTest::test_no_warning_below_the_threshold`, строка 857. Предел каждого теста — 120 секунд; процесс завершился штатно. Новые AC-1–3 и исторические проверки CLI, окна, порогов, итогов, проектов прошли.
2. `python3 /Users/al.sidorenko/projects/artel/orchestrator/artel.py plank-run 01MA8X7X9F75DY0AHFX09X3G2F` — отказ до pytest: в зафиксированном источнике нет `test_*.py`; только manual-маркеры и перечни долгоживущих методов. Затем штатный адресный маршрут: `python3 /Users/al.sidorenko/projects/artel/orchestrator/artel.py plank-run 01MA8X7X9F75DY0AHFX09X3G2F tests/test_report.py` — **77 passed**, exit 0, timeout 120 секунд. Прогон долгоживущего файла без ручной выкладки планки; команда завершилась штатно.
3. `python3 scripts/codebase_map.py` — exit 0; карта обновлена. `git diff --check` — exit 0. В diff только `orchestrator/spend.py`, `orchestrator/rounds.py`, `orchestrator/report.py`, `docs/codebase-map.md`; тесты не менялись.
4. `python3 scripts/guard.py /Users/al.sidorenko/projects/artel/.artel/projects/artel/tasks/01MA8X7X9F75DY0AHFX09X3G2F/PLAN.md` — `GUARD: ок (1 файлов)`, exit 0.

Диагностика единственного падения (копия stdout; отдельного файла stdout выборочного запуска нет):

```text
tests/test_step_cost.py:857: AssertionError
self.assertNotIn("ВНИМАНИЕ", out)
ВНИМАНИЕ: kern.maxprocperuid не прочитан — предел процессов шага 3000 посчитан от значения по умолчанию 4000
ВНИМАНИЕ: счёт процессов пользователя недоступен: [Errno 1] Operation not permitted: '/bin/ps' — шаг идёт с пределом 3000 без сверки запаса
developer завершил (rc=0, стоимость $0.6900)
```

SHA256 сдаваемых файлов и незакоммиченного diff:

| Объект | SHA256 |
|---|---|
| orchestrator/spend.py | a4c0e6c34281bc568414f69489215da9a0aae724fcc1f96122e7a54cc00ab255 |
| orchestrator/rounds.py | 46b7738682ac47021896d75a5bec45ca88b4c349e758a5a45ac6208a6fb6aa71 |
| orchestrator/report.py | 4eed4b646ac49960660d26d411244a8486cde1193072d0c6714d70d2735d6182 |
| docs/codebase-map.md | 9edb58835779518c7ed0d104cc19f43bbf9fe137080b71ff0b864d58b44cdc5f |
| git diff --binary от HEAD | 90b62a434adde8d5294d620d1010535b4fcff555b470e6f42db80e3ce1de31a9 |
| tests/test_report.py (не изменён) | a7638e999e106f4a5cc04f0d1ff39637a73b0b0ca14d10150b897188221aef0c |
| acceptance_tests/markers.py | fcfcdf2a3ae7e000330904cce17501cfd3f8594bba7f10525e4b35d5e631c59a |
| acceptance_tests/long_lived.sha256.txt (пуст) | e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855 |
| acceptance_tests/long_lived_functions.sha256.txt | 11d274a74803e5f5082da52ac85b9e5279828637e40c80e0bc0fe0918b81b985 |

Перечень функций содержит ровно три метода MetricsHtmlTest, названных в разделе «Влияние на систему». Дополнительных проверок разработчик не добавлял, закреплённые проверки не редактировал; отдельная выписка SHA лока для правки тестов не запрашивалась, поскольку таких правок нет.

## Закрытие эскалации по ANSWER-2

20.12.2026 повторно сверена карточка через `python3 /Users/al.sidorenko/projects/artel/orchestrator/artel.py show 01MA8X7X9F75DY0AHFX09X3G2F`: состояние in_dev, проект artel, ветка соответствует миссии; REVIEW отсутствует. Текущий HEAD `aa5551db2cded505a6ee2da284685f4db19f262f`, дерево `845b99e7d0f9c78408a9be6827f647630434f6b9`; `git status --short` пуст. Реализация прошлого шага сохранена штатным коммитом пульта.

Все восемь SHA256 файлов из таблицы выше совпали. SHA256 `git diff --binary 02d4202606a76e014c8db6289fa1237d1154ec74` равен прежнему `90b62a434adde8d5294d620d1010535b4fcff555b470e6f42db80e3ce1de31a9`. Это точное содержимое, проверенное Оператором в ANSWER-2; лок по его свидетельству `c2c1fb8e78d2c016f9c8b00f6dd735735f332233`. Приложений нет. В этом шаге меняются только PLAN.md и собственная NOTE-developer.md в каталоге документов задачи.

ANSWER-2 подтверждает следующие результаты вне ограниченной среды роли, без изменения привилегий роли, тестов и ограничений runner:

- `python3 -m pytest tests/test_step_cost.py::CmdRunCostTest::test_no_warning_below_the_threshold -q -p no:cacheprovider -p timeout -o timeout=120` — **1 passed in 0.78s**, предупреждения нет. `/bin/ps` доступен, `sysctl kern.maxprocperuid = 4000`. Причина эскалации снята.
- `python3 -m pytest tests/test_report.py tests/test_rounds.py tests/test_01m59dp2gv3san54m562cqy42r_rounds.py tests/test_step_cost.py tests/test_token_rate_divergence.py -q -p no:cacheprovider -p timeout -o timeout=120` — **180 passed, 508 subtests passed in 5.64s**. Сверены CLI, алерты, окно, метрики, калибровка, начисление и границы диффа (AC-5).
- AC-4: реальная `cmd_report` с изолированной БД и синтетическими T801–T803, подменами `store.db` и `token_rate_divergence` — **1 passed**. Готовый HTML содержит тот же блок, что публичная `rounds_html`: CLI $0.75 / $2.00, тариф $1.3456 / $3.3456, частичность, различение нуля и отсутствия измерения, n=2 / 2 и пояснения точности/охвата. Входы и команда опыта приведены в ANSWER-2.

Повтор подтверждённого отказа среды и повторные прогоны неизменной реализации не выполнялись. Код, карта и тесты не редактировались; регенерация карты в этом шаге не требуется. PLAN переведён в ready по фактам ANSWER-2 и сверке текущего дерева. Мерж не выполнялся.

Проверки текущего шага: `python3 scripts/guard.py /Users/al.sidorenko/projects/artel/.artel/projects/artel/tasks/01MA8X7X9F75DY0AHFX09X3G2F/PLAN.md` — `GUARD: ок (1 файлов)`, exit 0; `git diff --check` — exit 0; рабочая копия кода остаётся чистой.

## Исправление возврата из verifying: двоеточия в модели

Актуальный шаг начинается на aa5551db2cded505a6ee2da284685f4db19f262f; рабочее дерево чистое. Карточка БД через show подтверждает in_dev, ветку задачи и проект artel; REVIEW отсутствует. Предыдущие свидетельства ANSWER-2 относятся к прежнему дереву.

План исправления: (1) в recorded_tariff_cost отличать внутреннее двоеточие идентификатора от разделителя `: ` как в прежнем контракте journal_model; исправить префикс попытки и модель PARTIAL; (2) воспроизвести обе формы штатными писателями для example и arn:aws:bedrock:model/x, проверить нечитаемую основную цену с денежным хвостом; (3) прогнать закреплённые и прежние проверки затронутых модулей, регенерировать карту, проверить guard. Тестовые файлы и закрепление не меняются: выполняется разовый локальный пример из причины возврата; постоянное покрытие AC-1–3 остаётся за тремя методами MetricsHtmlTest.

Изменение ограничено читателем spend.recorded_tariff_cost. Пишущие ветви, источник цены, списания, калибровка, лимиты и гейты сохраняются. Риск — слишком широкий поиск разделителя мог бы присвоить цену из хвоста; проверка по-прежнему должна быть привязана к началу основного поля. AC-4–5 на новом дереве повторяет Оператор по причине возврата.

### Результаты исправления

В spend.py:624–631 изменены две регулярки: префикс попытки снимается до первого разделителя `: `, а токен модели PARTIAL допускает внутренние двоеточия и исключает пробелы/запятые. re.match основного поля цены и проверка источника сохранены. Дополнительно только регенерирована docs/codebase-map.md (built_at_sha); новых правок rounds.py, report.py, писателей или тестов нет. Откат текущего исправления — возврат этих двух регулярок и строки карты.

До изменения прямой пример дал example: 1.2345/0.1111, ARN: None/None. После изменения воспроизводимый пример ниже использовал настоящие runner._numbered_with_model, spend.charge_step и spend.charge_missing_result с подменами тарифа и store в памяти. Обе задачи получили по 1.3456 начислений; обе формы читаются как 1.2345 и 0.1111. rounds_html показывает строки 1.3456/1.3456 и итог 2.6912/2.6912, n=2/2, PARTIAL. Для обеих причин обрыва проверены неизменность цены при денежном хвосте, отсутствие суммы при повреждённом основном поле и удалённом источнике, сохранение известной части смешанной истории. Это локальная проверка исправления; не замена свидетельства Оператора о cmd_report.

Команды и исходы текущего шага (Python 3.13.12, pytest 9.1.1, timeout 2.4.0, macOS, песочница workspace-write, подтверждения never):

1. `python3 -m pytest tests/test_report.py tests/test_rounds.py tests/test_01m59dp2gv3san54m562cqy42r_rounds.py tests/test_step_cost.py tests/test_token_rate_divergence.py -q -p no:cacheprovider -p timeout -o timeout=120`: **1 failed, 179 passed, 508 subtests passed in 9.07s**, exit 1. Только CmdRunCostTest.test_no_warning_below_the_threshold, tests/test_step_cost.py:857. Процесс завершён; повтор отказа не выполнялся. Полный набор не запускался.
2. `python3 /Users/al.sidorenko/projects/artel/orchestrator/artel.py plank-run 01MA8X7X9F75DY0AHFX09X3G2F tests/test_report.py`: **77 passed**, exit 0, timeout 120 секунд. Закреплённые тесты не менялись.
3. Локальный пример: `python3 - <<'PY'` с кодом ниже, затем `PY`: exit 0, 0.054 s; без БД, файлов тарифов, Git и процессов провайдера. В первом запуске ошибочная проверка количества 1.3456 во всём HTML захватила также среднее/медиану; исправлено адресное наблюдение строк каждой задачи, код реализации при этом не менялся.
4. `python3 scripts/guard.py /Users/al.sidorenko/projects/artel/.artel/projects/artel/tasks/01MA8X7X9F75DY0AHFX09X3G2F/PLAN.md`: **GUARD: ок (1 файлов)**, exit 0.
5. `python3 scripts/codebase_map.py`: exit 0; `git diff --check`: exit 0. Дифф текущего шага: два файла, 5 добавлений / 3 удаления.

Диагностика п.1 сохранена здесь из stdout инструмента шага (отдельный файл лога выборочного pytest не создавался):

```text
tests/test_step_cost.py:857: self.assertNotIn("ВНИМАНИЕ", out)
ВНИМАНИЕ: kern.maxprocperuid не прочитан — предел процессов шага 3000 посчитан от значения по умолчанию 4000
ВНИМАНИЕ: счёт процессов пользователя недоступен: [Errno 1] Operation not permitted: '/bin/ps' — шаг идёт с пределом 3000 без сверки запаса
developer завершил (rc=0, стоимость $0.6900)
1 failed, 179 passed, 508 subtests passed in 9.07s
```

### Воспроизводимый локальный пример текущего шага

```python
import re
from contextlib import ExitStack
from decimal import Decimal
from tests.test_report import _frozen_today
from types import SimpleNamespace
from unittest.mock import patch
from orchestrator import models, report, rounds, runner, spend, store

steps, tasks, charged = [], [], []
def journal(conn, task_id, actor, action, detail):
    steps.append(dict(id=len(steps)+1, task_id=task_id, actor=actor,
                      action=action, detail=detail, ts="2026-12-20 01:00:00Z"))

for number, model in enumerate(("example", "arn:aws:bedrock:model/x"), 1):
    task_id = f"T90{number}"
    tasks.append(dict(id=task_id, target="example", state="spec_writing",
                      created_at="2026-12-20 00:00:00Z", review_iters=0))
    tariff = SimpleNamespace(input=1, output=0, cache_write=0, cache_read=0)
    effective = models.EffectiveTariff(model, tariff, "catalog", "2026-12-01", "example")
    numbered = runner._numbered_with_model(
        "попытка 1/1", "analyst", model, SimpleNamespace(name="example"))
    with ExitStack() as stack:
        for name, kwargs in (
            ("model_tariff", dict(return_value=effective)),
            ("role_tariff", dict(return_value=effective)),
            ("record_tariff", dict(return_value=False)),
        ):
            stack.enter_context(patch.object(spend, name, **kwargs))
        stack.enter_context(patch.object(store, "get_task", return_value=tasks[-1]))
        stack.enter_context(patch.object(store, "journal", side_effect=journal))
        stack.enter_context(patch.object(
            store, "charge", side_effect=lambda c, t, usd: charged.append((t, usd))))
        spend.charge_step(None, task_id, "analyst",
                          dict(usd=None, tokens_by_type=dict(input=1234500)), numbered)
        spend.charge_missing_result(None, task_id, "spec_auditor", numbered,
                                   "таймаут шага", dict(input=111100), True)
    pair = [s for s in steps if s["task_id"] == task_id]
    assert [spend.recorded_tariff_cost(s["action"], s["detail"]) for s in pair] == [
        Decimal("1.2345"), Decimal("0.1111")]
    assert abs(sum(usd for t, usd in charged if t == task_id) - 1.3456) < 1e-10
    for s, amount in zip(pair, ("1.2345", "0.1111")):
        for reason in ("таймаут шага", "обрыв stdout-пайпа"):
            detail = s["detail"].replace("таймаут шага", reason)
            tail = ", тариф input=$88.0000, note=$7.7777, стоимость $9.9999"
            assert spend.recorded_tariff_cost(s["action"], detail + tail) == Decimal(amount)
            broken = detail.replace("$" + amount, "не разобрана", 1) + tail
            assert spend.recorded_tariff_cost(s["action"], broken) is None
            assert spend.recorded_tariff_cost(
                s["action"], detail.replace(", " + spend.SOURCE_TARIFF, "") + tail) is None
            mixed = [dict(s, detail=broken), *pair]
            assert [c.tariff_usd for c in rounds.cost_coverage(mixed)] == [
                Decimal("1.3456"), Decimal("1.3456")]
    print(model, "KNOWN=1.2345 PARTIAL=0.1111; damaged/missing source: no amount")

# Дата блока фиксирована существующим малым помощником.
with _frozen_today("2026-12-20"):
    html = report.rounds_html(tasks, steps)
assert "сумма $2.6912 / $2.6912" in html
assert "n=2 / 2" in html
for task in tasks:
    row = next(row for row in re.findall(r"<tr[^>]*>(.*?)</tr>", html, re.S)
               if f'<td>{task["id"]}</td>' in row)
    assert row.count("$1.3456") == 2
assert "PARTIAL" in html
assert "нечитаемая цена" not in html
print("rounds_html: sum=2.6912/2.6912; n=2/2; both tasks=1.3456/1.3456")

```

### Версия исправленного дерева

HEAD aa5551db2cded505a6ee2da284685f4db19f262f плюс незакоммиченный дифф текущего шага; база SPEC 4e0f3b6c2a8e04369a7adcab640df477e942623a. Приложений нет. Пин из доставленного ANSWER-2: 2ad8627a7ba9ce31ab957c54721d04a7b965741d; лок по тому же свидетельству c2c1fb8e78d2c016f9c8b00f6dd735735f332233. Самостоятельно ссылка лока не читалась. Содержимое закреплённых файлов и перечней совпало с доставленными суммами; дополнительных проверок в tests/ нет.

| Объект текущего шага | SHA256 |
|---|---|
| orchestrator/spend.py | f7daeaf40a95b802629a3d0900e236e0ab5aeb2432c75ea2d822c7e4aa145f18 |
| orchestrator/rounds.py | 46b7738682ac47021896d75a5bec45ca88b4c349e758a5a45ac6208a6fb6aa71 |
| orchestrator/report.py | 4eed4b646ac49960660d26d411244a8486cde1193072d0c6714d70d2735d6182 |
| docs/codebase-map.md | e55dca2cce1ba57491a345d92563ae78fbb6fde552fcbc3e64fa8e7b8a8da3e0 |
| tests/test_report.py | a7638e999e106f4a5cc04f0d1ff39637a73b0b0ca14d10150b897188221aef0c |
| acceptance_tests/markers.py | fcfcdf2a3ae7e000330904cce17501cfd3f8594bba7f10525e4b35d5e631c59a |
| acceptance_tests/long_lived.sha256.txt | e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855 |
| acceptance_tests/long_lived_functions.sha256.txt | 11d274a74803e5f5082da52ac85b9e5279828637e40c80e0bc0fe0918b81b985 |
| git diff --binary HEAD | efd7caa9dfa3b974d79208b3caa71e883c950fe7548e8285e2865537432ba69f |

Перечень целых файлов long_lived.sha256.txt пуст; перечень отдельных функций содержит только три MetricsHtmlTest.test_ac1/2/3_rounds_tariff_* из раздела «Влияние на систему». Ни функции, ни код вне них не менялись.

## Эскалация предыдущего шага (закрыта ANSWER-3)

Исторический пакет передачи; актуальный результат закрытия приведён ниже.

**Вопросы**

1. Подтвердить на исправленном дереве недоступный в песочнице тест tests/test_step_cost.py::CmdRunCostTest::test_no_warning_below_the_threshold и повторить операторские свидетельства AC-4–5, включая две модели из причины возврата? Вариант А: Оператор выполняет опыт вне запрета ps, сверяет HEAD + хеш диффа/файлов из текущего раздела и возвращает актуальные результаты через ANSWER-n.md. Вариант Б: оставить проверку неподтверждённой и задачу на эскалации. Дефолт при отсутствии ответа — Б; прежнее ANSWER-2 не переносится на новое дерево.

**Контекст**

Причина возврата закрыта кодом spend.py:624–631 и локальным примером; зафиксированные 77 тестов прошли. Единственный отказ выборочного прогона — запрет /bin/ps и недоступность sysctl в текущей среде, диагностирован выше. Передан точный дифф (две регулярки, комментарий и built_at_sha карты), суммы файлов/планки, входы и команды. Недостающий тест: `python3 -m pytest tests/test_step_cost.py::CmdRunCostTest::test_no_warning_below_the_threshold -q -p no:cacheprovider -p timeout -o timeout=120`; ожидается 1 passed без предупреждений. Для сверки AC-5 доступна та же команда пяти файлов из результатов; AC-4 — штатный cmd_report в изоляции на примерах SPEC и двух моделях текущего возврата. Источники цены, списания, калибровка, лимиты и гейты не меняются.

**Блокирует**

Сдачу PLAN ready до получения актуального подтверждения недоступного опыта. Канал задан скилом coding-standards из брифа («При штатной эскалации нужен актуальный результат через ANSWER») и docs/operator-session.md#verification-handoff: разработчик передаёт такой отказ через PLAN со status: escalate. Повышение привилегий, ослабление теста и повтор того же отказа не выполнялись. Код оставлен в worktree для штатного сохранения пультом; мерж не выполнялся.


## Закрытие эскалации по ANSWER-3

20.12.2026 карточка БД повторно сверена штатной командой `python3 /Users/al.sidorenko/projects/artel/orchestrator/artel.py show 01MA8X7X9F75DY0AHFX09X3G2F`: состояние in_dev, проект artel, ветка соответствует миссии; REVIEW отсутствует. `git status --short` пуст. HEAD `e95de4ff7ca1a5eec82228b9b0af2d70306306d1`, дерево `6cfbb1ba3d0006039259ee544ec3f7132885f0ae` совпадают с ANSWER-3.

Сверены все восемь SHA256 из раздела «Версия исправленного дерева»: четыре файла поставки, tests/test_report.py, markers.py и оба перечня. Все совпали. SHA256 `git diff --binary aa5551db2cded505a6ee2da284685f4db19f262f` равен `efd7caa9dfa3b974d79208b3caa71e883c950fe7548e8285e2865537432ba69f`, как в PLAN и ANSWER-3. База SPEC `4e0f3b6c2a8e04369a7adcab640df477e942623a`; пин и лок по доставленному свидетельству Оператора соответственно `2ad8627a7ba9ce31ab957c54721d04a7b965741d` и `c2c1fb8e78d2c016f9c8b00f6dd735735f332233`. Приложений нет.

ANSWER-3 подтверждает на этом содержимом вне ограничения среды роли:

- `python3 -m pytest tests/test_step_cost.py::CmdRunCostTest::test_no_warning_below_the_threshold -q -p no:cacheprovider -p timeout -o timeout=120` — **1 passed in 0.77s**, предупреждения нет. Ограничения runner и тест не менялись.
- `python3 -m pytest tests/test_report.py tests/test_rounds.py tests/test_01m59dp2gv3san54m562cqy42r_rounds.py tests/test_step_cost.py tests/test_token_rate_divergence.py -q -p no:cacheprovider -p timeout -o timeout=120` — **180 passed, 508 subtests passed in 5.54s**. AC-5 подтверждён прежним покрытием и сверкой диффа: пишущие ветви, count, пороги, калибровка и начисление сохранены.
- AC-4: реальная cmd_report с изолированной БД, синтетическими T801–T803 и подменами store.db/token_rate_divergence — **1 passed**. Готовый HTML содержит тот же блок, что rounds_html: CLI $0.75 / $2.00, тариф $1.3456 / $3.3456, частичность, различение нуля и отсутствия измерений, n=2 / 2, пояснения источника и точности.
- Дополнительный операторский пример со штатными писателями и моделями example и arn:aws:bedrock:model/x — **1 passed**. Каждая задача получила 1.3456; готовый HTML показывает 2.6912 / 2.6912 и n=2 / 2. Исправление причины возврата подтверждено также на маршруте готового отчёта.

Причина текущего возврата — отсутствие актуального подтверждения недоступного опыта — закрыта свидетельством ANSWER-3 и сверкой версии. В этом шаге меняются только PLAN.md и собственная NOTE-developer.md. Код, карта и тесты остаются неизменными; регенерация карты не требуется. Повтор подтверждённого отказа среды и повторные прогоны неизменного кода не выполнялись. Полный набор не запускался, мерж не выполнялся. PLAN переведён в ready.

Проверки закрывающего шага: `python3 scripts/guard.py /Users/al.sidorenko/projects/artel/.artel/projects/artel/tasks/01MA8X7X9F75DY0AHFX09X3G2F/PLAN.md` — **GUARD: ок (1 файлов)**, exit 0; `git diff --check` — exit 0. Кодовая рабочая копия остаётся чистой.
