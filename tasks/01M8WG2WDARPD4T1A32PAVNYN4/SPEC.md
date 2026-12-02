---
task: 01M8WG2WDARPD4T1A32PAVNYN4
type: spec
author_role: analyst
status: ready
schema_version: 5
zones: orchestrator/reference_cache.py, orchestrator/config.py, orchestrator/doctor/core_reference_volume.py, orchestrator/doctor/__init__.py, orchestrator/doctor/cli.py, docs/triggers.md, tests/test_reference_cache.py, tests/test_doctor_core_reference_volume.py
budget_usd: 45
---

# SPEC: ранний сигнал doctor о заполнении предела объёма исходников справочника ядра

## Контекст
Справочник ядра собирается по исходникам `.py` коммита в клоне проекта; до
чтения содержимого `_read_commit` (`orchestrator/reference_cache.py:317`)
сверяет число записей с `config.CORE_REFERENCE_MAX_FILES` (2000) и их
суммарный объём с `config.CORE_REFERENCE_MAX_SOURCE_BYTES` (32 МиБ), строго
(`>`). Превышение — сбой `OVER_LIMITS`, справочник пропадает из брифа
разработчика и автора тестов; сигнал появляется только в момент поломки.
По замеру ревизии 02.12 (CR-2026-12-02-19) предел объёма артели заполнен на
81 % (25,8 из 32 МиБ, 1072 файла), до предела 3–5 недель работы. Предел —
класс «лимит» ADR-0002, не трогается: задача добавляет только наблюдение —
строку `doctor` по образцу `suite-cost:<проект>` и алерт-триггер у предела.

## Требования

1. `orchestrator/reference_cache.py` несёт две новые публичные функции и
   одно новое публичное исключение:
   а) `source_volume(clone: Path, sha: str) -> tuple[int, int]` — (число
   файлов, суммарный объём в байтах) тех же записей и тем же отбором, что
   `_read_commit` сравнивает с пределами: вызов `_list_tree` со сроком
   `config.CORE_REFERENCE_GIT_TIMEOUT_SEC`, без чтения содержимого blob;
   б) сбой `source_volume` — исключение `reference_cache.VolumeUnavailable`
   (подкласс `Exception`) с атрибутом `reason` — текст прежнего сбоя
   (`SOURCE_FAILED`, `OVER_LIMITS` или `DEADLINE`) с подробностью;
   внутреннее исключение сборки (`_Failure`) из `source_volume` наружу не
   выходит;
   в) `source_fill_level(files: int, total: int) -> str` — `over`, если
   `files > config.CORE_REFERENCE_MAX_FILES` или
   `total > config.CORE_REFERENCE_MAX_SOURCE_BYTES`; иначе `alert`, если
   хотя бы одна доля не меньше `config.CORE_REFERENCE_SOURCE_ALERT_RATIO`;
   иначе `warn`, если не меньше `config.CORE_REFERENCE_SOURCE_WARN_RATIO`;
   иначе `ok`. Сравнение умножением (`total >= limit * ratio`), без деления
   и округления; доля — по каждому пределу отдельно, уровень — по большей.
2. `_read_commit` проверку пределов не меняет: строгое сравнение, порядок
   (сначала число файлов, затем объём) и тексты `_Failure` остаются
   прежними. Переиспользовать `source_fill_level` для решения «сверх
   пределов» допустимо (предпочтение ТЗ), но не обязательно.
3. `orchestrator/config.py` рядом с пределами справочника несёт
   `CORE_REFERENCE_SOURCE_WARN_RATIO = 0.75` и
   `CORE_REFERENCE_SOURCE_ALERT_RATIO = 0.85` с комментарием «доли пределов
   чтения справочника ядра для строки doctor; значения утверждены
   Оператором 03.12.2026, класс ADR-0002 „лимит“». Значения
   `CORE_REFERENCE_MAX_FILES`, `CORE_REFERENCE_MAX_SOURCE_BYTES`,
   `CORE_REFERENCE_MAX_BYTES` и прочих пределов справочника не меняются.
4. Новый подмодуль `orchestrator/doctor/core_reference_volume.py` с функцией
   `check_core_reference_volume(conn, name: str, entry: dict) -> list`,
   доступной через фасад `doctor` (импорт в `orchestrator/doctor/__init__.py`,
   как у прочих подмодулей). По проекту — одна строка
   `core-reference-volume:<проект>` либо ни одной:
   а) справочник у проекта выключен (`targets.core_reference(name)` —
   `None`) — строки нет; запись проектов не прочитана — строки нет (о
   сломанной записи сообщает другая проверка);
   б) клона нет или коммит базы не узнан (`reference_cache.branch_commit(clone,
   entry["base"])` вернул `None` с причиной; ветка базы — из записи проекта,
   как у команды `reference`), либо `source_volume` бросил
   `VolumeUnavailable` — строка `skip` с причиной; исключение наружу не
   выходит;
   в) иначе — строка с текстом «исходники .py коммита базы <sha12>: <байт>
   байт из <предел> (<доля> %), файлов <n> из <предел> (<доля> %) —
   <уровень>», доля — `f"{share * 100:.1f}"`; уровень `ok` — «в норме»,
   `warn` — «предупреждение: при росте справочник перестанет строиться»,
   `alert` — «тревога: до предела чтения меньше 15 %», `over` — «сверх
   предела: справочник не строится и в бриф не идёт». Статус строки `ok`
   при уровне `ok`, `warn` — при остальных;
   г) при уровнях `alert` и `over` — алерт вида `trigger` проекта с
   источником `core_reference.volume` и текстом без чисел и sha:
   «справочник ядра проекта <проект>: объём исходников у предела чтения —
   строка `core-reference-volume:<проект>` в `doctor`». Повторный прогон
   при открытом алерте второго не заводит; после подтверждения алерта
   (`alert-ack`) каждый следующий прогон на уровне не ниже `alert` заводит
   алерт заново.
5. `orchestrator/doctor/cli.py` вызывает проверку в цикле по проектам
   следом за строками конвенций проекта (`check_project_conventions`).
6. `docs/triggers.md` несёт строку триггера №34 «Задача о составе или
   пределах справочника ядра» в формате строки №33: условие — уровень
   `alert` или `over` строки `core-reference-volume:<проект>`; с 75 % —
   только строка `doctor`; источник — строка `doctor` и алерт
   `core_reference.volume`, один открытый на проект, после подтверждения
   следующее превышение поднимает новый; действие — решение Оператора при
   подтверждении (сокращение отбора исходников, деление, пересмотр предела
   только отдельным решением, ADR-0002); кто смотрит — `doctor`, алерты
   `trigger`.
7. Предел «не трогать: лимит» соблюдается: ни значения пределов, ни
   поведение сборки при превышении не меняются.

## Критерии приёмки

Форма тестов (из ТЗ, ADR-0033 с поправкой 02.12): долгоживущих сценариев
два — AC-1 и AC-2, оба малые тесты функций поверхности на фиксированных
входах, оба файла новые, стиль pytest, варианты — параметризацией pytest
литералами. Долгоживущие тесты обращаются только к открытым именам
(`reference_cache.source_fill_level`, `reference_cache.source_volume`,
`reference_cache.branch_commit`, `reference_cache.VolumeUnavailable`,
`check_core_reference_volume`) — без закрытых имён, без подмены закрытых,
без git и без импорта модуля git пульта; настоящий git нужен только
разовому AC-3. Тест каждого критерия и каждый вариант параметризации на
коде базы падают провалом проверки: первой строкой
`assert hasattr(reference_cache, "source_fill_level")` (у AC-2 и AC-4 —
`assert importlib.util.find_spec("orchestrator.doctor.core_reference_volume") is not None`,
импорт в теле теста), затем вызов.

AC-1. (долгоживущий, новый файл `tests/test_reference_cache.py`, без
песочницы) `source_fill_level` на входах (files, total) даёт: (0, 0) —
`ok`; (0, 25165823) — `ok`; (0, 25165824) — `warn`; (0, 28521267) — `warn`;
(0, 28521268) — `alert`; (0, 33554432) — `alert`; (0, 33554433) — `over`;
(1499, 0) — `ok`; (1500, 0) — `warn`; (1700, 0) — `alert`; (2000, 0) —
`alert`; (2001, 0) — `over`; (1700, 25165824) — `alert` (уровень по большей
доле). Ловит мутации: деление с округлением доли; `>` вместо `>=` у
порогов; `>=` вместо `>` у предела; учёт только байт или только файлов;
уровень по меньшей доле.
Поверхность решения: orchestrator.reference_cache.source_fill_level(files: int, total: int) -> str

AC-2. (долгоживущий, новый файл `tests/test_doctor_core_reference_volume.py`,
лёгкая песочница с БД через фикстуру; проект со включённым справочником)
при `reference_cache.source_volume`, подменённом фиксированным ответом
(1072, 27053261), и `reference_cache.branch_commit` — фиксированным sha
`"a" * 40` — `check_core_reference_volume` возвращает ровно одну строку
`core-reference-volume:<проект>` со статусом `warn`, в тексте —
«27053261 байт из 33554432» и «80.6 %», открытого алерта с источником
`core_reference.volume` нет; при ответе (1072, 28521268) — статус `warn`,
открыт ровно один алерт `trigger` с источником `core_reference.volume`;
второй вызов на том же уровне с ответом (1072, 28521300) и sha `"b" * 40`
— по-прежнему ровно один открытый алерт. Проверка обращается к
`source_volume` и `branch_commit` как к атрибутам модуля
`reference_cache` в момент вызова (иначе подмена открытых имён не
действует). Ловит мутации: строка не подключена к уровню; алерт на уровне
`warn`; числа или sha в тексте алерта; доля не в формате одного знака после
точки.
Поверхность решения: orchestrator.doctor.core_reference_volume.check_core_reference_volume(conn, name: str, entry: dict) -> list

AC-3. (разовый, в документах задачи; настоящий git во временном каталоге)
коммит с тремя `.py` разного размера, одним файлом не `.py` и одним `.py`
крупнее подменённого `config.CORE_REFERENCE_MAX_BLOB_BYTES` —
`source_volume` возвращает (3, сумма размеров трёх `.py`); тот же коммит
при `config.CORE_REFERENCE_MAX_SOURCE_BYTES`, подменённом этой суммой минус
1, — `_read_commit` бросает сбой с текстом `OVER_LIMITS`; несуществующий
sha — `source_volume` бросает `VolumeUnavailable` с непустым `reason`, а не
внутреннее исключение сборки. Ловит мутацию: `source_volume` считает иначе,
чем проверка пределов сборки.
Поверхность решения: orchestrator.reference_cache.source_volume(clone: Path, sha: str) -> tuple[int, int]

AC-4. (разовый) `check_core_reference_volume`: проект без настройки
справочника (`targets.core_reference(name)` — `None`) — пустой список;
`branch_commit` вернул (`None`, «клона проекта нет») — одна строка `skip` с
этой причиной; `source_volume` бросает `VolumeUnavailable` — одна строка
`skip` с текстом сбоя, исключение наружу не выходит; уровень `over`
(например ответ (2001, 0)) — текст «сверх предела: справочник не строится
и в бриф не идёт», статус `warn` и открытый алерт `core_reference.volume`;
после подтверждения алерта следующий вызов на уровне `alert` заводит новый
открытый алерт.
Поверхность решения: orchestrator.doctor.core_reference_volume.check_core_reference_volume(conn, name: str, entry: dict) -> list

AC-5. (разовый) после правки `config.CORE_REFERENCE_MAX_FILES == 2000`,
`config.CORE_REFERENCE_MAX_SOURCE_BYTES == 32 * 1024 * 1024`,
`config.CORE_REFERENCE_MAX_BYTES == 16_384`,
`config.CORE_REFERENCE_SOURCE_WARN_RATIO == 0.75`,
`config.CORE_REFERENCE_SOURCE_ALERT_RATIO == 0.85`. Ловит мутацию: предел
ослаблен вместо сигнала. Критерий — факт значений констант, решения в нём
нет, поэтому строки поверхности нет.

AC-6. (разовый, критерий подключения к команде `doctor`, требование 5) для
проекта со включённым справочником строки `doctor` (`all_checks`) несут
строку `core-reference-volume:<проект>`, совпадающую по статусу и тексту с
выводом `check_core_reference_volume` на том же входе, и стоят следом за
строками конвенций проекта. Критерий — подключение уже названной
поверхности AC-2/AC-4 к команде, своего решения в нём нет, поэтому строки
поверхности нет.

## Оценка объёма и деление
Сработавшие сигналы: «число затрагиваемых модулей/файлов» (в тексте SPEC
названо не меньше 5 путей `orchestrator/*.py`, из них правятся 4 модуля и
1 новый: `reference_cache.py`, `config.py`, `doctor/__init__.py`,
`doctor/cli.py`, `doctor/core_reference_volume.py`) и, как следствие,
«прогноз диффа не дан» — закрыт строкой ниже.

Прогноз диффа: 16 КиБ

**Обоснование монолита** (материал для решения Оператора на гейте SPEC):
задача узкая — две функции и исключение в `reference_cache.py`, две
константы, один подмодуль `doctor` в ~60 строк, одна строка регистрации,
одна строка таблицы триггеров и два новых файла тестов. Формально её можно
разрезать на «поверхность в `reference_cache.py` + константы» и «строка
`doctor` + триггер», но первая часть без второй не даёт Оператору сигнала,
ради которого задача заведена (предел будет достигнут через 3–5 недель), а
цена второго цикла шагов (аналитик, аудит, автор тестов, разработчик,
ревью) превышает весь объём правки. Промежуточное состояние не сломано, но
бесполезно: функции без потребителя.

## Не входит
- Изменение пределов справочника ядра и поведения сборки при их превышении
  (класс «лимит», решение Оператора).
- Сокращение состава исходников справочника (исключение тестов и сценариев
  из отбора `_list_tree`) — отдельное решение.
- Прогноз даты достижения предела по журналу сборок.
- Хранение вне `prune` — вторая задача находки
  (`TZ-CR19-retention-and-early-signal-b.md`).
- Предупреждение о пределе текста справочника в брифе
  (`config.CORE_REFERENCE_MAX_BYTES`) — оно уже есть
  (`orchestrator/brief.py:1155`, `orchestrator/projects.py:1070`) и к
  пределу объёма исходников не относится.
- Правка модулей «только чтения» ТЗ: `orchestrator/brief.py`,
  `orchestrator/projects.py`, `orchestrator/suite_cost.py`,
  `orchestrator/doctor/suite_cost.py`, `orchestrator/alerts.py`,
  `orchestrator/targets.py`, `orchestrator/repo_context.py`,
  `scripts/core_reference.py`, существующие тесты справочника и прочие пути
  перечня «Только чтение» ТЗ.

## Материалы
- ТЗ: `tasks/01M8WG2WDARPD4T1A32PAVNYN4/TZ.md` (адреса сверены по
  `origin/main` 4d336523 и по рабочей копии задачи).
- Образец сигнала у предела: `orchestrator/suite_cost.py:36` (`limit_level`),
  `orchestrator/doctor/suite_cost.py` (`_alert_message`, `_leveled`),
  `orchestrator/alerts.py:93` (`raise_alert` — дедуп среди неподтверждённых
  по проекту, виду, источнику и тексту).
- Строка триггера-образца: `docs/triggers.md`, №33.
- Находка: `docs/audits/code-revision-2026-12-02.md`, CR-2026-12-02-19.
- Бюджет: калибровка по 8 зонам ТЗ дала бы $85, но три из них — общие
  зоны (`orchestrator/config.py`, два новых файла в `tests/`); по пяти
  необщим файлам и 6 критериям — уровень $45. Рамка ТЗ $15 ниже пола
  калибровки $25 и не покрывает двух итераций ревью.
- Основание порогов: решение Оператора 03.12.2026 («Утверждаю») — 75 % и
  85 %.
