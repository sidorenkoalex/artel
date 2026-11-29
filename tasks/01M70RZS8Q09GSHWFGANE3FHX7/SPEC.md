---
task: 01M70RZS8Q09GSHWFGANE3FHX7
type: spec
author_role: analyst
status: ready
schema_version: 5
zones: orchestrator/config.py, orchestrator/project_profile.py, orchestrator/targets.py, tests/
budget_usd: 35
---

# SPEC: Защищённые пути: маски со звёздочкой в no_paths действительно защищают

## Контекст
Единая формула сверки защищённых путей `config.is_protected_path(path, protected)`
(`orchestrator/config.py:883-914`) понимает только записи `**/<имя>`,
`**/<имя>/` и префикс. Звёздочка в другой позиции не раскрывается:
`is_protected_path("ci/dev/.env.dist", ("ci/**",))` — `False`,
`is_protected_path("vars-a.yml", ("vars*.yml",))` — `False`. Записи `no_paths`
внешних проектов (перечень — `repo_context.protected_paths`) несут маски вида
`ci/**`, `vars*.yml`, `<каталог>/**`, `<каталог>/<имя>.config.*`,
`<каталог>/.env*` — пути под ними роли сейчас не защищены. Та же семантика масок
уже есть в `project_profile.mask_matches(mask, path)`
(`orchestrator/project_profile.py:46-62`); формулы нужно свести в одну.

Термин: **прежние формы** записи — `**/<имя>` и `**/<имя>/`, где `<имя>` — один
компонент пути без звёздочки и без косой черты (решение Оператора 29.11, 1).
Запись со звёздочкой, не подходящая под прежние формы (например `ci/**`,
`**/*.env`, `**/a/b`), — **запись-маска**.

## Требования

1. `config.is_protected_path` сверяет запись-маску по семантике `mask_matches`
   целиком: `*` — любые символы внутри одного сегмента пути, `**` — любое число
   сегментов, включая ноль; запись `<каталог>/**` покрывает пути `<каталог>/…`
   на любой глубине. Символы `?`, `[`, `{` в записи-маске — обычные символы
   пути (как в `mask_matches` сейчас).
2. Реализация — в `orchestrator/config.py` без импорта модулей пульта.
   `project_profile.mask_matches` и сверка записи-маски — одна формула:
   `mask_matches` зовёт функцию `config`, либо обе зовут общую функцию `config`.
   Равенство ответов `mask_matches(mask, path)` и
   `is_protected_path(path, (mask,))` требуется только для записей-масок; для
   записей прежних форм действует требование 3, и с `mask_matches` они
   расходиться вправе (например, `mask_matches("**/.claude/", "a/.claude/x")` —
   `False`, `is_protected_path("a/.claude/x", ("**/.claude/",))` — `True`).
3. Записи прежних форм и записи без звёздочки дают те же ответы
   `is_protected_path`, что на `a3b4fc004`.
4. Запись без звёздочки сверяется как прежде — началом пути (путь равен записи
   либо начинается с неё); символы `?`, `[…]`, `{…}` в ней шаблоном не
   считаются.
5. Проверка записи внешнего проекта (`orchestrator.targets.check`) отказывает
   `TargetsError` записи, у которой элемент `no_paths` содержит `?`, `[` или
   `{`; текст отказа называет поле `no_paths` и само значение: маска, которую
   формула не понимает, не должна выглядеть защитой. Требование относится к
   проверке записи; при чтении файла записи потоковым списком YAML отказ может
   случиться раньше, в разборщике, с иным текстом (`[`) либо назвать часть
   значения (`{a,b}` делится запятой) — это допустимо, требований к тексту отказа
   разборщика YAML задача не вводит (решение Оператора 29.11, 6).
6. Тесты задачи — в новом долгоживущем файле задачи в `tests/`; формула
   вызывается напрямую, перечни защищённых путей — литералы теста; настоящие
   записи `.artel/targets.yaml` главной копии тесты не читают. Каждый тест несёт
   строку «Ловит мутацию: …».
7. Существующие тесты `tests/` не меняются. Если существующий тест ждёт, что
   маска со звёздочкой не защищает путь, — эскалация с именем теста, а не правка
   теста.
8. Проверка записи внешнего проекта (`orchestrator.targets.check`) отказывает
   `TargetsError` записи, у которой элемент `no_paths` оканчивается косой чертой
   и при этом содержит звёздочку вне прежней формы `**/<имя>/` либо имеет вид
   `**/<несколько компонентов>/` (после `**/` до завершающей косой черты есть ещё
   косая черта); текст отказа называет поле `no_paths` и само значение — тем же
   порядком, что требование 5. Основание: такая запись не совпадает ни с одним
   путём файла и выглядит защитой, ничего не защищая (решение Оператора 29.11,
   5). Отдельного поведения формулы `is_protected_path` для таких записей вне
   проверки записи (перечень артели, обвязка) нет: действуют требования 1 и 3.

## Критерии приёмки

AC-1. Запись `ci/**`: `is_protected_path` возвращает `True` для `ci/a` и
`ci/dev/.env.dist`, `False` для `cix/a` и `a/ci/b`.
Поверхность решения: orchestrator.config.is_protected_path(path: str, protected: tuple[str, ...]) -> bool
Размер проверки: малый

AC-2. Запись `vars*.yml`: `True` для `vars.yml` и `vars-a.yml`, `False` для
`a/vars-a.yml` и `vars-a.yaml`.
Поверхность решения: orchestrator.config.is_protected_path(path: str, protected: tuple[str, ...]) -> bool
Размер проверки: малый

AC-3. Запись `frontend/vite.config.*`: `True` для `frontend/vite.config.js`,
`False` для `frontend/sub/vite.config.js`; запись `frontend/.env*`: `True` для
`frontend/.env` и `frontend/.env.local`; запись `harness/**`: `True` для
`harness/a.py`.
Поверхность решения: orchestrator.config.is_protected_path(path: str, protected: tuple[str, ...]) -> bool
Размер проверки: малый

AC-4. Прежние формы и запись без звёздочки: ответы `is_protected_path(path,
(запись,))` записаны в тесте литералами (ответы функции на `a3b4fc004`) — набор
не меньше следующего:
- `**/conftest.py`: `conftest.py` — `True`, `a/b/conftest.py` — `True`,
  `a/conftest.pyc` — `False`, `conftest.py/x` — `False`, `a/xconftest.py` —
  `False`;
- `**/.claude/`: `a/.claude/x` — `True`, `.claude/x` — `True`, `a/.claude` —
  `False`, `a/x.claude/y` — `False`;
- `.github/`: `.github/workflows/ci.yml` — `True`, `.github` — `False`,
  `a/.github/x` — `False`;
- `CLAUDE.md`: `CLAUDE.md` — `True`, `CLAUDE.mdX` — `True` (сверка началом
  пути), `a/CLAUDE.md` — `False`.

Набор ловит мутацию «прежняя форма ушла в семантику `mask_matches`» (пара
`**/.claude/` и `a/.claude/x`: `True`, тогда как `mask_matches` даёт `False`) и
мутацию «сверка началом пути заменена точным равенством» (пара `CLAUDE.md` и
`CLAUDE.mdX`).
Поверхность решения: orchestrator.config.is_protected_path(path: str, protected: tuple[str, ...]) -> bool
Размер проверки: малый

AC-5. Одна формула: на одном наборе записей-масок и путей (не меньше 30 пар,
включая крайние случаи — пустой сегмент `**` в начале, середине и конце маски,
`*` в начале и конце сегмента, путь глубже и мельче маски)
`project_profile.mask_matches(mask, path)` и `config.is_protected_path(path,
(mask,))` дают одинаковый ответ. Набор не содержит записей прежних форм
(`**/<имя>`, `**/<имя>/`) и записей без звёздочки. В набор входит хотя бы одна
запись со звёздочкой и символом `?`: `a?*.yml` — путь `a?b.yml` совпадает
(`True`), путь `axb.yml` — нет (`False`), обе функции.
Поверхность решения: orchestrator.project_profile.mask_matches(mask: str, path: str) -> bool; orchestrator.config.is_protected_path(path: str, protected: tuple[str, ...]) -> bool
Размер проверки: малый

AC-6. Критерий подключения: гейт зон на переходе `in_dev -> verifying` в
песочнице проекта (временный дублёр с собственным `origin`, образец —
`tests/test_01m45fk56dwmnbrka1vwm12h19_in_dev_gates.py`), чья запись несёт
`no_paths: [ci/**]`, во всех состояниях ниже:
- дифф ветки задачи меняет два пути, оба в зонах задачи, — `ci/dev/x` и
  `cix/x`: гейт отказывает отказом о защищённом пути, который называет
  `ci/dev/x` и не называет `cix/x`; перечень путей в отказе равен множеству путей
  диффа, на которых `config.is_protected_path` с перечнем проекта отвечает
  `True`;
- дифф меняет только `cix/x`: отказа о защищённом пути нет.

При отказе состояние задачи в БД не меняется. Проверяется настоящий гейт через
команду пульта, не функция (ловит место сверки, обходящее формулу).
Размер проверки: средний

AC-7. `targets.check` записи внешнего проекта с `no_paths: [a?.yml]`, отдельно
с `no_paths: [a[bc].yml]` и отдельно с `no_paths: [a{b}.yml]` отказывает
`TargetsError`, текст которого содержит имя поля `no_paths` и значение
(`a?.yml`, `a[bc].yml`, `a{b}.yml` соответственно); запись с
`no_paths: [ci/**]` проходит без отказа. Записи — словари-литералы теста, не
`.artel/targets.yaml` главной копии.
Поверхность решения: orchestrator.targets.check(name: str, entry: dict) -> None | исключение TargetsError(текст)
Размер проверки: малый

AC-8. `targets.check` записи внешнего проекта с `no_paths: [src/*/]`, отдельно
с `no_paths: [**/node*/]` и отдельно с `no_paths: [**/a/b/]` отказывает
`TargetsError`, текст которого содержит имя поля `no_paths` и значение
(`src/*/`, `**/node*/`, `**/a/b/` соответственно); записи с
`no_paths: [**/.claude/]` и с `no_paths: [ci/]` проходят без отказа. Записи —
словари-литералы теста, не `.artel/targets.yaml` главной копии.
Поверхность решения: orchestrator.targets.check(name: str, entry: dict) -> None | исключение TargetsError(текст)
Размер проверки: малый

## Оценка объёма и деление

Сработавший сигнал: `budget_usd` ≥ $30 (значение $35 — рамка ТЗ; критериев 8,
файлов зоны кода 3 плюс `tests/`).

монолит принят Оператором 29.11.2026: одна формула в `config.is_protected_path`, сведение к ней `mask_matches` и одна проверка поля в `targets.check`; части по отдельности оставляют ту дыру, которую закрывает задача.

## Не входит

- Правка записей проектов: маски записей начнут защищать сами, Оператор сверяет
  `doctor` после мержа.
- `config.PROTECTED_PATHS` артели и его зеркало `no_paths` в `targets.yaml`.
- Правка `docs/invariants.md`: если описание формулы там расходится с новым
  поведением — роль пишет это в «Предложения системе».
- `.artel/targets.yaml` главной копии (настоящие записи — тесты их не читают) и
  каталог `.github/` (только литерал прежней формы в AC-4); оба не правятся.
- Правка модулей только для чтения: `orchestrator/repo_context.py`,
  `orchestrator/doctor/project_checks.py`, `scripts/guard.py`,
  `scripts/ci_protected_paths.py`.
- Смена существующих тестов `tests/` (требование 7).
- Требования к тексту отказа разборщика YAML (`orchestrator/yamlmini.py`) при
  чтении файла записи (требование 5).
- Маски с `?`, `[`, `{` в поле `agent_wrapper` (находка P2 аудита; записана
  строкой копилки 29.11).

## Материалы

- ТЗ: `tasks/01M70RZS8Q09GSHWFGANE3FHX7/TZ.md`; строка копилки `e895cc3e6`
  (приоритет 1); решения Оператора на гейте SPEC 29.11.2026 (1–8) по аудиту
  редакции `aaf2d5f40`.
- Формула: `orchestrator/config.py:883-914`; маска профиля:
  `orchestrator/project_profile.py:46-62`; проверка записи:
  `orchestrator/targets.py:971` (`check`), `TargetsError` — `:232`.
- Гейт зон: `orchestrator/advance_gates/zones.py:37-44`
  (`_protected_paths_touched`), зовётся из `orchestrator/fsm_advance.py:852`.
- Сверено прогоном 29.11 на текущем коде: ответы AC-4 совпадают с действующей
  функцией (тело `is_protected_path` с `a3b4fc004` не менялось);
  `mask_matches("**/.claude/", "a/.claude/x")` — `False`;
  `mask_matches("a?*.yml", "a?b.yml")` — `True`, `("a?*.yml", "axb.yml")` —
  `False`; `mask_matches("ci/**", "ci/dev/x")` — `True`, `("ci/**", "cix/x")` —
  `False`; `mask_matches("src/*/", "src/a/b")` и
  `mask_matches("**/node*/", "x/node1/y")` — `False`;
  `is_protected_path("x/a/b/c", ("**/a/b/",))` — `False`.
