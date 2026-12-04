---
task: 01M91E2HJ8ZD6YMBJQRVQWZZN1
type: spec
author_role: analyst
status: ready
schema_version: 5
zones: orchestrator/doctor/canary_pool.py, orchestrator/doctor/__init__.py, orchestrator/doctor/cli.py, orchestrator/config.py, tests/test_doctor_canary_pool.py, tests/test_doctor.py
budget_usd: 25
---

# SPEC: doctor — давность зелёного прогона канарейки с ожидаемой эскалацией

## Контекст
ADR-0019 (`docs/adr/0019-canary-classes-and-pin-condition.md:53`–`54`)
требует прогонять трудный класс канарейки — шаблон с неясностью ТЗ, чей
правильный исход эскалация, — не реже раза в две недели. Решение
Оператора 04.12.2026 (ответ 19): этот срок держит строка `doctor`,
которая смотрит на зелёные строки `canary_runs` набора по умолчанию с
меткой `expected_escalation = 'yes'`. Проверку класса в `pin-update` не
заводить (решение 30.11 в силе). Сейчас срок держится только памятью
Оператора. Признак ожидаемой эскалации уже хранится в строке прогона
(колонка `expected_escalation`, `orchestrator/store.py:2025`–`2032`),
зелёная строка с `'yes'` — прогон, где эскалация была ожидаема и
случилась (`orchestrator/canary.py:2316`). Готовый источник строк —
`store.green_canary_runs(conn)` (`orchestrator/store.py:2150`), самые
свежие первыми.

## Требования
1. `doctor` выводит новую строку с именем `canary-escalation-template`.
   Имя хранится константой `CANARY_ESCALATION_CHECK` в
   `orchestrator/doctor/canary_pool.py` и экспортируется фасадом
   `doctor` (`orchestrator/doctor/__init__.py`). Строка стоит в
   `all_checks` (`orchestrator/doctor/cli.py`) сразу после
   `canary-trigger`.
2. Проверка — публичная функция
   `check_canary_escalation_template(conn, now: datetime | None = None) -> doctor.Check`
   в `orchestrator/doctor/canary_pool.py`, экспортируется фасадом как
   `doctor.check_canary_escalation_template`. `now` — момент сверки,
   дата-время с часовым поясом UTC; `None` — текущий момент. В
   `all_checks` функция вызывается без `now`.
3. Засчитывается строка `canary_runs`, у которой одновременно
   `verdict = 'green'`, `set_name` равен `config.CANARY_DEFAULT_SET` и
   `expected_escalation = 'yes'`. Строки читаются через
   `doctor.store.green_canary_runs(conn)` без изменения этой функции.
   Строка, чей `created_at` не читается в формате
   `"%Y-%m-%d %H:%M:%SZ"`, не засчитывается — берётся следующая. Из
   засчитанных берётся самая свежая.
4. Предел — новая константа `CANARY_ESCALATION_MAX_AGE_DAYS = 14` в
   `orchestrator/config.py`, рядом с `CANARY_MAX_MERGES_SINCE_GREEN`. В
   комментарии — ссылка на ADR-0019 п.2 и ответ 19 решения Оператора
   04.12.2026 и пометка «меняет только Оператор (ADR-0002, класс
   «лимит»)». Проверка читает константу при каждом вызове через
   `doctor.config`.
5. Статусы:
   - засчитанных строк нет — `warn`; текст говорит, что зелёного
     прогона шаблона с ожидаемой эскалацией на наборе по умолчанию не
     было ни разу, и называет команду
     `artel.py canary --k 1 --template <имя>` с пояснением, что шаблон
     берётся с меткой `canary-expect-escalation: yes`;
   - `now − created_at` самой свежей засчитанной строки строго больше
     `CANARY_ESCALATION_MAX_AGE_DAYS` суток (сравнение полных моментов
     времени, а не календарных дат) — `warn`; текст называет
     `created_at` этой строки, её шаблон (`title`), возраст в целых
     сутках, предел и команду
     `artel.py canary --k 1 --template <title этой строки>`;
   - иначе — `ok`; текст называет `created_at`, шаблон, возраст в целых
     сутках и предел. Время записи из будущего (отрицательный возраст) —
     тоже `ok`.

   Статус `fail` эта проверка не выдаёт.
6. Алерт проверка не поднимает и строк в базу не пишет: это напоминание
   строкой, а не триггер. Ленивое заведение таблиц канарейки внутри
   `store.green_canary_runs` (`_ensure_canary_tables`) допускается.
7. Не меняются: `pin-update` и весь `orchestrator/pin.py`;
   `check_canary_trigger` и его порог; `store.green_canary_runs` и прочие
   функции `orchestrator/store.py`; запись строк прогона в
   `orchestrator/canary.py`; существующие тесты.

## Критерии приёмки
Новые тесты (из ТЗ): AC-1…AC-4 — методы, добавленные в существующий
класс `RoleLogPoolLeakCheckTest` файла тестов модуля
`tests/test_doctor_canary_pool.py` (ADR-0033 п.7; файл в стиле
unittest — функции уровня модуля получили бы отказ гейта формы,
ADR-0033 п.12, новый класс нарушил бы правило «только добавление»,
п.8); AC-5 — метод, добавленный в класс `DoctorCommandTest`
(`tests/test_doctor.py:198`). Существующий код этих файлов не меняется
(ADR-0033 п.8): импорты `datetime`/`timezone` — внутри тела метода.
Методы AC-1…AC-4 используют базу `self.conn` из `setUp` класса
(временный каталог), строки пишут через `store.insert_canary_run`, время
записи задают литералом через
`mock.patch.object(store, "now", return_value="<литерал>")`, `now`
проверки — литералом. Настоящая база пульта, сеть и пул шаблонов не
используются. Первым утверждением каждого метода AC-1…AC-4 (после
строки документации со строкой «Ловит мутацию») —
`assert hasattr(doctor, "check_canary_escalation_template")`, первым
утверждением AC-5 — `assert hasattr(doctor, "CANARY_ESCALATION_CHECK")`.

AC-1. Отбор засчитываемых строк (требования 3, 5). Пустая таблица —
`warn`, текст содержит «ни разу» и `--template`. Затем на той же базе
записаны четыре строки, ни одна из которых не засчитывается: зелёная
`default` с `expected_escalation="no"`; зелёная `default` без метки
(`None`) и с фактом эскалации (`actual_escalation` истинно); красная
`default` с `"yes"`; зелёная набора `c-other` с `"yes"`. Ответ тот же:
`warn`, текст содержит «ни разу».
Поверхность решения: orchestrator.doctor.canary_pool.check_canary_escalation_template(conn, now) -> Check(name, status, text)
Ловит мутацию: не учтена метка (засчитаны строки `no` и `None`); строка
засчитана по факту эскалации без метки; не учтён вердикт (красная
засчитана); не учтён набор (`green_canary_runs` вызван с другим набором
либо строки набора `c-other` засчитаны).

AC-2. Граница срока (требования 5, 6). Одна зелёная строка `default` с
`"yes"`, `created_at` «2026-11-20 10:00:00Z», шаблон `canary-t1`:
- `now` = 2026-12-04 10:00:00 UTC (ровно 14 суток) — `ok`;
- `now` = 2026-12-04 10:00:01 UTC — `warn`, текст содержит «2026-11-20»,
  `canary-t1`, `14` и `--template canary-t1`;
- `now` = 2026-11-19 10:00:00 UTC (запись из будущего) — `ok`.

Ни в одном случае не открыт алерт (`alerts.open_alerts(conn, "trigger")`
пуст).
Поверхность решения: orchestrator.doctor.canary_pool.check_canary_escalation_template(conn, now) -> Check(name, status, text)
Ловит мутацию: `>=` вместо `>`; разность календарных дат вместо моментов
(на 10:00:01 дала бы 14 и `ok`); проверка поднимает алерт; отрицательный
возраст считается превышением.

AC-3. Выбор самой свежей засчитанной строки (требование 3). Строки по
порядку записи (`created_at`; вердикт; набор; метка; шаблон):
- (1) «2026-10-01 10:00:00Z»; green; default; yes; `canary-old`
- (2) «2026-11-30 10:00:00Z»; green; default; yes; `canary-new`
- (3) «2026-12-03 10:00:00Z»; green; default; no; `canary-plain`
- (4) «2026-12-03 11:00:00Z»; red; default; yes; `canary-red`
- (5) «нечитаемая-дата»; green; default; yes; `canary-bad`

При `now` = 2026-12-04 10:00:00 UTC — `ok`, текст называет `canary-new`
и «2026-11-30» и не называет `canary-old`, `canary-plain`, `canary-red`,
`canary-bad`.
Поверхность решения: orchestrator.doctor.canary_pool.check_canary_escalation_template(conn, now) -> Check(name, status, text)
Ловит мутацию: берётся самая старая строка (`canary-old`, 64 суток — был
бы `warn`); берётся самая свежая зелёная без учёта метки
(`canary-plain`); нечитаемая дата роняет проверку исключением либо
засчитывается.

AC-4. Предел читается при вызове (требование 4). Одна зелёная строка
`default` с `"yes"`, `created_at` «2026-11-29 10:00:00Z», `now` =
2026-12-04 10:00:00 UTC (5 суток):
- при `mock.patch.object(config, "CANARY_ESCALATION_MAX_AGE_DAYS", 3)` —
  `warn`, текст содержит «3»;
- без подмены — `ok`;
- отдельным утверждением `config.CANARY_ESCALATION_MAX_AGE_DAYS == 14`.

Поверхность решения: orchestrator.doctor.canary_pool.check_canary_escalation_template(conn, now) -> Check(name, status, text)
Ловит мутацию: литерал 14 в коде проверки вместо константы; константа
захвачена при импорте подмодуля; значение константы не 14.

AC-5. Строка в выводе `doctor` (требования 1, 2). Метод в
`DoctorCommandTest` (`tests/test_doctor.py:198`) под его
`healthy_mocks()`: `doctor.all_checks(store.db())` на пустой таблице
прогонов несёт ровно одну строку с именем `doctor.CANARY_ESCALATION_CHECK`
со статусом `warn`; в списке она стоит сразу за строкой
`canary-trigger`. Критерий подключения без строки поверхности: решение
принимает функция AC-1…AC-4, здесь проверяется только её место в
`all_checks` (команда `doctor` от состояния задачи не зависит).
Ловит мутацию: проверка не добавлена в `all_checks`; добавлена дважды;
стоит не рядом со строками канарейки (не сразу за `canary-trigger`).

Случаи на границе нового правила: ровно 14 суток (AC-2), 14 суток и одна
секунда (AC-2), отрицательный возраст (AC-2), нечитаемая дата (AC-3),
пустая таблица (AC-1).

## Не входит
- Проверка класса прогона в `pin-update` и любые правки
  `orchestrator/pin.py` (решение 30.11 в силе, ответ 19).
- Правило для людей «перед сдвигом пина, меняющим запуск ролей, гейты,
  цикл задач, слияние, скилы, шаблоны, роли или модели, брать шаблон с
  эскалацией» — в редакцию «Пин и канарейка», коммит Оператора; там же —
  пометка в ADR-0019 о снятии таблицы классов.
- Описание новой строки в `docs/operator-session.md` и `docs/triggers.md`.
- Алерт и запись в журнал при `warn` (требование 6).
- Наборы, отличные от набора по умолчанию, и разбивка по шаблонам.
- Правки `orchestrator/store.py`, `orchestrator/canary.py`,
  `orchestrator/doctor/model_tariffs.py`, `orchestrator/doctor/orphans.py`
  и `check_canary_trigger` — только чтение по ТЗ.
- Только чтение: `docs/adr/0019-canary-classes-and-pin-condition.md`
  (источник срока).
- Существующие тесты не меняются; зелёный полный набор `tests/` и CI
  ветки — их держит пульт.

## Материалы
- ТЗ: `tasks/01M91E2HJ8ZD6YMBJQRVQWZZN1/TZ.md` (факты 1–11 с адресами кода).
- Образец предела в днях: `orchestrator/doctor/model_tariffs.py:59`
  `check_model_tariff_freshness` (строгое `age > horizon`, статус `warn`).
- Соседняя строка: `orchestrator/doctor/canary_pool.py:252`
  `check_canary_trigger`; место в списке — `orchestrator/doctor/cli.py:277`.
- Состояние базы пульта на 04.12: у набора `default` 43 зелёные строки с
  `'yes'`, последняя 2026-12-04 07:39:12Z — строка на сегодня ответит `ok`.
