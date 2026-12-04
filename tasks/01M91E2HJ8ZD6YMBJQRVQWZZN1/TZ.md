---
task: 01M91E2HJ8ZD6YMBJQRVQWZZN1
type: tz
author_role: operator
status: draft
schema_version: 2
---

# ТЗ: doctor: давность зелёного прогона канарейки с ожидаемой эскалацией

# Строка `doctor` о давности зелёного прогона канарейки с ожидаемой эскалацией на наборе по умолчанию

## Факты

Канарейка — учебная задача, которой проверяют пульт перед сдвигом пина (пин — зафиксированный коммит пульта, которым исполняются задачи). Каждая учебная задача прогона оставляет строку в таблице прогонов канарейки `canary_runs`.

1. Признак «шаблон с ожидаемой эскалацией» хранится в самой строке прогона. Выводить его из имени шаблона не нужно.
   - В шаблоне пула признак записан HTML-комментарием в теле: `orchestrator/canary.py:341` `MARK_EXPECT_ESCALATION_YES = "<!-- canary-expect-escalation: yes -->"`, `orchestrator/canary.py:342` — вариант `no`.
   - Признак читает функция `orchestrator/canary.py:435` `_expected_escalation`: `True`, `False` или `None`, если метки нет.
   - Значение снимается с текста шаблона при ведении задачи: `orchestrator/canary.py:2269`.
   - В строку прогона оно попадает колонкой `expected_escalation` со значениями `"yes"`, `"no"` или `NULL`. Обе записи прогона пишут его так: `orchestrator/canary.py:2556` (обычная строка) и `orchestrator/canary.py:2786` (красная строка сбоя процесса клона).
   - Колонка объявлена в схеме таблицы: `orchestrator/store.py:2025`–`2032`.
2. Вердикт строки прогона — колонка `verdict`. Её считает `orchestrator/canary.py:2079` `_run_verdict`:
   - `"green"` — штатный исход без расхождения метки с фактом;
   - `"red"` — иначе;
   - `VERDICT_CEILING_EXHAUSTED = "ceiling"` (`orchestrator/canary.py:269`) — исчерпан поднятый потолок.

   Расхождение метки с фактом — `orchestrator/canary.py:2316` (`mismatch = expected is not None and expected != actual`). Значит, зелёная строка с `expected_escalation = 'yes'` — прогон, где эскалация была ожидаема и действительно случилась.
3. Набор ролей по умолчанию — константа `orchestrator/config.py:525` `CANARY_DEFAULT_SET = "default"`. Это имя пишется в колонку `set_name`; прогон без флага `--set` идёт этим набором (докстринг модуля, `orchestrator/canary.py:64`–`65`). Строки, заведённые до появления колонки, миграция относит к этому набору: `orchestrator/store.py:2066`–`2068`. Остальные наборы задаются в локальном слое (файлы настроек пульта вне репозитория). Его я не читал, для этой задачи он не нужен.
4. Готовый источник строк уже есть: `orchestrator/store.py:2150` `green_canary_runs(conn, set_name=config.CANARY_DEFAULT_SET)`. Он отдаёт строки с `verdict='green'` и `set_name` набора, самые свежие первыми (`ORDER BY created_at DESC, id DESC`, `orchestrator/store.py:2168`). Таблицу при необходимости заводит сам — через `_ensure_canary_tables`, `orchestrator/store.py:2006`.
5. Время строки — колонка `created_at`. Её значение — `store.now()` в момент записи (`orchestrator/store.py:2146`). Формат — `"%Y-%m-%d %H:%M:%SZ"` в UTC (`orchestrator/store.py:37`–`38`). Время вызывающий не передаёт: `orchestrator/store.py:2105` `insert_canary_run` берёт его только из `now()`.
6. Соседняя проверка канарейки в `doctor` — `orchestrator/doctor/canary_pool.py:252` `check_canary_trigger(conn)`. Она возвращает `doctor.Check(имя, статус, текст)` с именем `"canary-trigger"`:
   - `"ok"` — число мержей с последнего зелёного прогона ниже порога;
   - `"warn"` — порог достигнут; текст называет sha и команду `artel.py canary --k 1 …`, и проверка поднимает алерт `trigger/canary` (`orchestrator/doctor/canary_pool.py:299`–`320`).

   Порог задан в `orchestrator/config.py:588` `CANARY_MAX_MERGES_SINCE_GREEN = 10` и читается при вызове через `doctor.config`.
7. Образец предела «в днях» — `orchestrator/doctor/model_tariffs.py:59` `check_model_tariff_freshness`:
   - предел `orchestrator/config.py:805` `MODEL_TARIFF_MAX_AGE_DAYS = 90` читается при вызове (`orchestrator/doctor/model_tariffs.py:72`);
   - превышение — строгое `age > horizon` (`orchestrator/doctor/model_tariffs.py:90`);
   - статус превышения — `"warn"`, а не `"fail"`.
8. Как строка попадает в вывод:
   - подмодуль пакета `doctor` обращается к коллаборантам через фасад (`doctor.store`, `doctor.config`), сами функции подмодулей экспортируются фасадом: `orchestrator/doctor/__init__.py:162`–`166`;
   - порядок строк задаёт `orchestrator/doctor/cli.py:120` `all_checks(conn)`; строки канарейки стоят подряд в `orchestrator/doctor/cli.py:276`–`280`;
   - `cmd_doctor` завершается ненулевым кодом только при `"fail"` (`orchestrator/doctor/cli.py:383`–`387`).
9. Срок взят из `docs/adr/0019-canary-classes-and-pin-condition.md:53`–`54`: «Трудный класс … не реже раза в две недели». Трудный класс — шаблон с неясностью ТЗ, правильный исход которого — эскалация (там же, таблица классов, строка 48). Решение Оператора 04.12.2026 (ответ 19): `doctor` считает зелёные строки набора по умолчанию с меткой ожидаемой эскалации; проверку класса в `pin-update` не заводить (решение 30.11 в силе).
10. Как тесты `doctor` подставляют базу:
    - `tests/test_doctor_canary_pool.py:35`–`46`: `config.ROOT` и `config.DB` подменяются на временный каталог через `mock.patch.object`, затем `store.create_schema(store.db())`;
    - `tests/test_doctor.py:198` `DoctorCommandTest`: полный `doctor.all_checks`/`cmd_doctor` в песочнице `TmpRootTest` с подменой внешних процессов (`healthy_mocks`, `tests/test_doctor.py:227`);
    - строки канарейки тесты заводят через `store.insert_canary_run` (`tests/test_doctor.py:736`–`742`).
11. Состояние сейчас (база пульта, только чтение): у набора `default` 43 зелёные строки с `expected_escalation='yes'`, последняя — 2026-12-04 07:39:12Z (шаблон `canary-status-sort`). Новая строка `doctor` на сегодня ответит `ok`.

## Требуется

1. `doctor` выводит новую строку с именем `canary-escalation-template`. Имя хранится константой `CANARY_ESCALATION_CHECK` в `orchestrator/doctor/canary_pool.py` и экспортируется фасадом `doctor`. Строка стоит в `all_checks` сразу после `canary-trigger`.
2. Проверка — публичная функция `check_canary_escalation_template(conn, now: datetime | None = None) -> doctor.Check` в `orchestrator/doctor/canary_pool.py`, экспортируется фасадом как `doctor.check_canary_escalation_template`.
   - `now` — момент сверки, дата-время с часовым поясом UTC; `None` — текущий момент.
   - В `all_checks` функция вызывается без `now`.
3. Засчитывается строка `canary_runs`, у которой одновременно `verdict = 'green'`, `set_name` равен `config.CANARY_DEFAULT_SET` и `expected_escalation = 'yes'`. Строки читаются через `doctor.store.green_canary_runs(conn)` без изменения этой функции.
   - Строка, чей `created_at` не читается в формате `"%Y-%m-%d %H:%M:%SZ"`, не засчитывается. Берётся следующая.
   - Из засчитанных берётся самая свежая.
4. Предел — новая константа `CANARY_ESCALATION_MAX_AGE_DAYS = 14` в `orchestrator/config.py`, рядом с `CANARY_MAX_MERGES_SINCE_GREEN`. В комментарии — ссылка на ADR-0019 п.2 и ответ 19 решения Оператора 04.12.2026 и пометка «меняет только Оператор (ADR-0002, класс «лимит»)». Проверка читает константу при каждом вызове через `doctor.config`.
5. Статусы:
   - засчитанных строк нет — `warn`; текст говорит, что зелёного прогона шаблона с ожидаемой эскалацией на наборе по умолчанию не было ни разу, и называет команду `artel.py canary --k 1 --template <имя>` с пояснением, что шаблон берётся с меткой `canary-expect-escalation: yes`;
   - `now − created_at` самой свежей засчитанной строки строго больше `CANARY_ESCALATION_MAX_AGE_DAYS` суток (сравнение полных моментов времени, а не календарных дат) — `warn`; текст называет `created_at` этой строки, её шаблон (`title`), возраст в целых сутках, предел и команду `artel.py canary --k 1 --template <title этой строки>`;
   - иначе — `ok`; текст называет `created_at`, шаблон, возраст в целых сутках и предел. Время записи из будущего (отрицательный возраст) — тоже `ok`.

   Статус `fail` эта проверка не выдаёт.
6. Алерт проверка не поднимает и строк в базу не пишет: это напоминание строкой, а не триггер. Ленивое заведение таблиц канарейки внутри `store.green_canary_runs` (`_ensure_canary_tables`) допускается.
7. Не меняются: `pin-update` и весь `orchestrator/pin.py`; `check_canary_trigger` и его порог; `store.green_canary_runs` и прочие функции `orchestrator/store.py`; запись строк прогона в `orchestrator/canary.py`; существующие тесты.

## Критерии приёмки

Новые тесты:
- AC-1…AC-4 — методы, добавленные в существующий класс `RoleLogPoolLeakCheckTest` файла тестов модуля `tests/test_doctor_canary_pool.py` (ADR-0033 п.7). Файл написан в стиле unittest: функции уровня модуля смешали бы стили и получили бы отказ гейта формы тестов (ADR-0033 п.12), а новый класс нарушил бы правило «только добавление» (п.8);
- AC-5 — метод, добавленный в класс `DoctorCommandTest` в `tests/test_doctor.py`.

Существующий код файлов не меняется (ADR-0033 п.8): нужные импорты (`datetime`, `timezone`) делаются внутри тела метода. Методы AC-1…AC-4 используют базу `self.conn`, которую заводит `setUp` класса во временном каталоге, и пишут строки через `store.insert_canary_run`. Время записи задаётся литералом через `mock.patch.object(store, "now", return_value="<литерал>")`, `now` проверки — литералом. Настоящая база пульта, сеть и пул шаблонов не используются. Первым утверждением каждого метода AC-1…AC-4 (после строки документации со строкой «Ловит мутацию») — `assert hasattr(doctor, "check_canary_escalation_template")`, первым утверждением AC-5 — `assert hasattr(doctor, "CANARY_ESCALATION_CHECK")` (скил test_author, «Краснота — провалом проверки»: на коде базы тест падает провалом проверки, а не `AttributeError`).

- AC-1 (поверхность — `check_canary_escalation_template`). Пустая таблица — `warn`, текст содержит «ни разу» и `--template`. Затем, на той же базе, четыре строки, ни одна из которых не засчитывается: зелёная `default` с `expected_escalation="no"`; зелёная `default` без метки (`None`) и с фактом эскалации (`actual_escalation` истинно); красная `default` с `"yes"`; зелёная набора `c-other` с `"yes"`. Ответ тот же: `warn` с «ни разу».
  Ловит мутацию: не учтена метка (засчитаны строки `no` и `None`); строка засчитана по факту эскалации без метки; не учтён вердикт (красная засчитана); не учтён набор (`green_canary_runs` вызван с другим набором либо строки набора `c-other` засчитаны).
- AC-2 (граница срока). Одна зелёная строка `default` с `"yes"`, `created_at` «2026-11-20 10:00:00Z», шаблон `canary-t1`.
  - `now` = 2026-12-04 10:00:00 UTC (ровно 14 суток) — `ok`;
  - `now` = 2026-12-04 10:00:01 UTC — `warn`, текст содержит «2026-11-20», `canary-t1`, `14` и `--template canary-t1`;
  - `now` = 2026-11-19 10:00:00 UTC (запись из будущего) — `ok`.

  Ни в одном случае не открыт алерт (`alerts.open_alerts(conn, "trigger")` пуст).
  Ловит мутацию: `>=` вместо `>`; разность календарных дат вместо моментов (на 10:00:01 дала бы 14 и `ok`); проверка поднимает алерт; отрицательный возраст считается превышением.
- AC-3 (выбор самой свежей засчитанной строки). Строки, по порядку записи (`created_at`; вердикт; набор; метка; шаблон):
  1. «2026-10-01 10:00:00Z»; green; default; yes; `canary-old`
  2. «2026-11-30 10:00:00Z»; green; default; yes; `canary-new`
  3. «2026-12-03 10:00:00Z»; green; default; no; `canary-plain`
  4. «2026-12-03 11:00:00Z»; red; default; yes; `canary-red`
  5. «нечитаемая-дата»; green; default; yes; `canary-bad`

  При `now` = 2026-12-04 10:00:00 UTC — `ok`, текст называет `canary-new` и «2026-11-30» и не называет `canary-old`, `canary-plain`, `canary-red`, `canary-bad`.
  Ловит мутацию: берётся самая старая строка (`canary-old`, 64 суток — был бы `warn`); берётся самая свежая зелёная без учёта метки (`canary-plain`); нечитаемая дата роняет проверку исключением либо засчитывается.
- AC-4 (предел читается при вызове). Одна зелёная строка `default` с `"yes"`, `created_at` «2026-11-29 10:00:00Z», `now` = 2026-12-04 10:00:00 UTC (5 суток):
  - при `mock.patch.object(config, "CANARY_ESCALATION_MAX_AGE_DAYS", 3)` — `warn`, текст содержит «3»;
  - без подмены — `ok`;
  - отдельным утверждением `config.CANARY_ESCALATION_MAX_AGE_DAYS == 14`.

  Ловит мутацию: литерал 14 в коде проверки вместо константы; константа захвачена при импорте подмодуля; значение константы не 14.
- AC-5 (строка в выводе `doctor`). Метод в `DoctorCommandTest` (`tests/test_doctor.py:198`) под его `healthy_mocks()`: `doctor.all_checks(store.db())` на пустой таблице прогонов несёт ровно одну строку с именем `doctor.CANARY_ESCALATION_CHECK` со статусом `warn`; в списке она стоит сразу за строкой `canary-trigger`.
  Ловит мутацию: проверка не добавлена в `all_checks`; добавлена дважды; стоит не рядом со строками канарейки.

Случаи на границе нового правила: ровно 14 суток (AC-2), 14 суток и одна секунда (AC-2), отрицательный возраст (AC-2), нечитаемая дата (AC-3), пустая таблица (AC-1).

Зоны: `orchestrator/doctor/canary_pool.py`, `orchestrator/doctor/__init__.py`, `orchestrator/doctor/cli.py`, `orchestrator/config.py`, `tests/test_doctor_canary_pool.py`, `tests/test_doctor.py`.

Только чтение (не менять): `orchestrator/doctor/orphans.py`, `orchestrator/store.py`, `orchestrator/canary.py`, `orchestrator/pin.py`, `orchestrator/doctor/model_tariffs.py`, `docs/adr/0019-canary-classes-and-pin-condition.md`, `docs/adr/0033-test-suite-rules.md`, `skills/test-authoring.md`.

Не входит:
- Проверка класса прогона в `pin-update` и любые правки `orchestrator/pin.py` (решение 30.11 в силе, ответ 19).
- Правило для людей «перед сдвигом пина, меняющим запуск ролей, гейты, цикл задач, слияние, скилы, шаблоны, роли или модели, брать шаблон с эскалацией» — в редакцию «Пин и канарейка», коммит Оператора. Там же — пометка в ADR-0019 о снятии таблицы классов.
- Описание новой строки в `docs/operator-session.md` и `docs/triggers.md`.
- Алерт и запись в журнал при `warn` (требование 6).
- Наборы, отличные от набора по умолчанию, и разбивка по шаблонам.

Приоритет: 3 — напоминание о сроке ADR-0019; ущерба сейчас нет: последний зелёный прогон с ожидаемой эскалацией на наборе по умолчанию — 2026-12-04. Без строки срок держится только памятью Оператора.

Рамка: $25. Набор моделей — по умолчанию.
