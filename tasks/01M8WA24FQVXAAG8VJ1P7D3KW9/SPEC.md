---
task: 01M8WA24FQVXAAG8VJ1P7D3KW9
type: spec
author_role: analyst
status: ready
schema_version: 5
zones: orchestrator/brief.py, scripts/codebase_map.py, tests/test_brief.py, tests/test_01m4jmmh70nwjg72g422bfy1kc_brief_map_interpreter.py, tests/test_codebase_map.py, docs/codebase-map.md
budget_usd: 45
---

# SPEC: сборка брифа не пишет карту кодовой базы в главную копию

## Контекст
Карту кодовой базы для брифа трёх ролей (разработчик, аудитор SPEC,
аналитик) даёт `brief._fresh_map_text_and_note` (`orchestrator/brief.py:403`).
При расхождении по git (`brief._stale_paths`, `orchestrator/brief.py:331`)
она запускает генератор дочерним процессом (`brief._regenerate_map`,
`orchestrator/brief.py:353`), генератор пишет `docs/codebase-map.md` в
рабочее дерево главной копии (`scripts/codebase_map.py:357`), бриф читает
файл и откатывает его `git checkout --` (`orchestrator/brief.py:383`); при
неудаче отката — алерт `brief.codebase_map_restore`. Блокировки нет, запись
неатомарна. Закоммиченная карта коммитится после слияния только при смене
содержимого без строки `built_at_sha` (`orchestrator/fsm_postmerge.py:50`),
поэтому её `built_at_sha` почти всегда отстаёт от HEAD, и генератор
запускается почти на каждой сборке брифа (по замеру ревизии 02.12 — 197 из
200 последних коммитов `main`). Следы: строка копилки 30.10, находка
CR-2026-12-02-9, алерт `brief.codebase_map_restore` от 29.11. Чистота
главной копии — условие канарейки и базы веток `new`.

## Требования

1. Сборка брифа любой роли не пишет в рабочее дерево и индекс главной
   копии: нет дочернего запуска генератора, нет записи
   `docs/codebase-map.md`, нет `git checkout --`. `brief._regenerate_map`
   вместе с откатом и алертом `brief.codebase_map_restore` удаляется.
2. В `scripts/codebase_map.py` появляются две публичные функции без новых
   импортов (сценарий остаётся самостоятельным, без пакета `orchestrator`):
   - `build_text(root: Path, sha: str) -> str` — текст карты из
     `build_modules` и функции отрисовки `render`;
   - `content_without_sha(text: str) -> str` — текст без строк,
     начинающихся с `built_at_sha:`; правило — как у
     `fsm_postmerge._map_content_without_sha` (оставшиеся строки склеены
     переводом строки, хвостовой перевод строки не сохраняется).
   `codebase_map.main` пишет ровно `build_text` от своего корня и sha его
   HEAD: вывод генератора байт в байт прежний.
3. Сверка свежести в `brief._fresh_map_text_and_note`:
   а) расхождения по git нет — карта с диска без сборки и без пометки (как
      сейчас; требование 5 и AC-6 задачи T028);
   б) расхождение есть — sha HEAD главной копии читается вызовом
      `gitcmd.in_repo(config.ROOT, "rev-parse", "HEAD")` (не помощниками
      чтения sha головы `gitcmd` и генератора); карта строится в памяти
      `codebase_map.build_text` от корня главной копии (`config.ROOT`) и
      этого sha; если `content_without_sha` построенной и закоммиченной
      карты совпадают — роль получает закоммиченный текст без пометки;
      если отличаются — построенный текст без пометки;
   в) не удалась сверка по git, не прочитан HEAD главной копии (ненулевой
      код `rev-parse HEAD` или пустой вывод — сбой) или сборка бросила
      исключение — закоммиченный текст, пометка «КАРТА НЕАКТУАЛЬНА» с
      использованным `built_at_sha` и путями расхождения и алерт
      `brief.codebase_map` с причиной (требование 7 задачи T028
      сохраняется).
   Свойство «роль получает свежую карту либо пометку и алерт» не
   ослабляется ни в одной ветке.
4. Результат сборки кэшируется на время процесса в словаре уровня модуля
   `brief._MAP_BUILD_CACHE` по ключу (корень главной копии, sha HEAD):
   повторная сборка брифа при том же HEAD карту не строит. Сбой сборки не
   кэшируется. Сброс — публичная функция `brief.reset_map_build_cache()`.
5. Не меняются: опись компонента карты (размер и sha256, R1-F4 задачи
   T028), проекция `codebase_map.project_for_brief`, предупреждение о
   размере, порядок пометки и компонента у трёх ролей. Задача внешнего
   проекта по-прежнему не сверяет и не строит карту пульта.
6. Долгоживущие тесты Факта 7 ТЗ правятся под требования 1–4 по мандату
   Оператора (ADR-0033, поправка 02.12, А7а), новый долгоживущий код
   тестов — только малые тесты двух функций генератора в
   `tests/test_codebase_map.py` (unittest, без песочницы, на фиксированных
   входах). Перечень правок — раздел «Правка долгоживущих тестов».

## Критерии приёмки

Общее для AC-1–AC-9 (из ТЗ): тест каждого критерия на коде базы падает
провалом проверки — отсутствие `build_text`/`content_without_sha` тест
сначала проверяет `assert hasattr(codebase_map, ...)` и только потом
подменяет или вызывает. Заглушка git в правленых функциях AC-1–AC-3
отвечает на `rev-parse` фиксированным sha, заданным внутри самой функции
(свой словарь для `fake_git_for`); общий помощник `fake_git_stale` уровня
модуля не меняется.

AC-1. (правка `tests/test_brief.py::FreshMapTextTest::test_regeneration_restores_the_working_tree_after_reading`)
Карта стухла по git, содержимое построенной карты отличается от
закоммиченной: `brief.fresh_map_text` возвращает построенный текст без
пометки, байты `docs/codebase-map.md` в корне песочницы до и после
совпадают, среди вызовов git нет `checkout`, `subprocess.run` не зван.
Ловит мутацию: сборка снова идёт генератором с записью файла; откат
`git checkout --` остался. Критерий — поведение (последовательность
действий с файлом и git), отдельного решения в нём нет; форма теста задана
ТЗ правкой существующей функции, строки поверхности нет.

AC-2. (правка `tests/test_brief.py::FreshMapTextTest::test_stale_map_is_regenerated_and_the_new_text_is_used`)
Карта стухла по git; при `codebase_map.build_text`, подменённом
фиксированным текстом с отличным содержимым, бриф получает этот текст; при
тексте, отличающемся от закоммиченного только строкой `built_at_sha`, —
закоммиченный текст байт в байт. Второй случай не берёт результат первого
из кэша: перед ним функция зовёт `brief.reset_map_build_cache()` либо
заглушка git отвечает на `rev-parse` другим фиксированным sha. Ловит
мутацию: сверка содержимым не сделана (всегда построенный текст) либо
сравнение учитывает `built_at_sha`. Критерий подключения: правило сравнения
держит поверхность AC-6 (`scripts.codebase_map.content_without_sha`), здесь
проверяется, что сборка брифа выбирает текст по её выводу; форма теста
задана ТЗ.

AC-3. (правка `tests/test_brief.py::FreshMapTextTest::test_failed_regeneration_marks_the_text_and_raises_an_alert`)
`codebase_map.build_text` бросает исключение с фиксированным текстом —
бриф получает закоммиченную карту, пометку «КАРТА НЕАКТУАЛЬНА» с путём
расхождения и заводится алерт `brief.codebase_map` с текстом исключения.
Ловит мутацию: исключение проглочено и карта отдана как свежая;
исключение уронило сборку брифа. Критерий — поведение ветки сбоя через
сборку брифа (форма теста задана ТЗ правкой существующей функции), строки
поверхности нет.

AC-4. (правка `tests/test_brief.py::FreshMapTextTest::test_no_regeneration_call_when_map_is_fresh`)
Расхождения по git нет — `codebase_map.build_text` не зван. Ловит мутацию:
карта строится на каждой сборке брифа. Критерий — поведение (вызова нет),
отдельного решения нет; строки поверхности нет.

AC-5. (правка `tests/test_01m4jmmh70nwjg72g422bfy1kc_brief_map_interpreter.py::BriefMapInterpreterTest::test_ac3_brief_gets_regenerated_map_with_fake_python3`, настоящий git, `setUp` не меняется)
Карта стухла, первым в PATH подложный `python3`; бриф получает карту с
разделом `## orchestrator/m0.py` без пометки, `git status --porcelain`
песочницы пуст. Ловит мутацию: сборка снова идёт дочерним процессом или
пишет файл в рабочее дерево. Критерий — поведение на настоящем git, строки
поверхности нет.

AC-6. (малые тесты в `tests/test_codebase_map.py`)
`build_text` на фиксированном дереве из двух модулей начинается строкой
`built_at_sha: <sha>` и несёт разделы обоих модулей; `content_without_sha`
двух сборок с разными sha совпадает, а при разном содержимом модуля — нет.
Ловит мутацию: `build_text` не передаёт sha в функцию отрисовки;
`content_without_sha` снимает лишнее или ничего.
Поверхность решения: scripts.codebase_map.build_text(root, sha) -> str
Поверхность решения: scripts.codebase_map.content_without_sha(text) -> str

AC-7. (разовый тест в документах задачи; начинается с `brief.reset_map_build_cache()`)
Два вызова `brief.fresh_map_text` при одном HEAD строят карту один раз,
после смены HEAD — второй раз; сбой сборки не кэшируется. Ловит мутацию:
кэша нет; ключ без HEAD; сбой положен в кэш. Критерий — поведение кэша
(число вызовов сборки), отдельного решения в нём нет; строки поверхности
нет.

AC-8. (разовый тест в документах задачи)
Сборка брифов трёх ролей (разработчик — `brief.developer_brief`, аудитор
SPEC — `brief.spec_auditor_brief`, аналитик — `brief.analyst_map_component`)
одной задачи при стухшей по git карте — у каждой одна и та же карта,
рабочее дерево главной копии песочницы не меняется. Ловит мутацию: одна из
трёх ролей идёт старым путём. Критерий — поведение трёх входов, строки
поверхности нет.

AC-9. (разовый тест в документах задачи)
Сборка брифов четырёх ролей задачи внешнего проекта при стухшей карте
пульта — `codebase_map.build_text` не зван ни разу (шпион), `rev-parse
HEAD` в корне пульта не вызывается. Ловит мутацию: сборка карты в памяти
стоит до развилки по проекту. Нужен потому, что
`tests/test_01m5634e094qf7jx8hd3ksg4kn_external_brief.py::PultMapUntouchedTest::test_ac11_no_map_freshness_check_or_regeneration`
ловит пересборку только по дочернему запуску `codebase_map.py` и после
правки эту часть проверяет пусто. Критерий — поведение (вызовов нет),
строки поверхности нет.

## Правка долгоживущих тестов

Мандат Оператора — правка пяти функций и удаление одной из Факта 7 ТЗ ровно
под требования 1–4 и AC-1–AC-5; подаётся строкой мандата в ANSWER на гейте
SPEC с матрицей неослабления и строкой независимой проверки (ADR-0033,
А7а). Это смена подменяемого объекта и вида утверждений, не смена
литерала, поэтому раздел «Меняемое поведение» не применяется.

- `tests/test_brief.py::FreshMapTextTest::test_regeneration_restores_the_working_tree_after_reading` — правка → AC-1 (утверждение «откат вызван» заменяется на «записи и отката нет»);
- `tests/test_brief.py::FreshMapTextTest::test_stale_map_is_regenerated_and_the_new_text_is_used` — правка → AC-2 (подменяется `codebase_map.build_text` вместо `subprocess.run`);
- `tests/test_brief.py::FreshMapTextTest::test_failed_regeneration_marks_the_text_and_raises_an_alert` — правка → AC-3 (сбой задаётся исключением `build_text`, не кодом возврата процесса);
- `tests/test_brief.py::FreshMapTextTest::test_no_regeneration_call_when_map_is_fresh` — правка → AC-4 (утверждается, что не зван `build_text`);
- `tests/test_01m4jmmh70nwjg72g422bfy1kc_brief_map_interpreter.py::BriefMapInterpreterTest::test_ac3_brief_gets_regenerated_map_with_fake_python3` — правка → AC-5 (метка генератора-заглушки заменяется разделом модуля песочницы);
- `tests/test_brief.py::FreshMapTextTest::test_failed_restore_after_regeneration_raises_an_alert` — удаление: проверяемого отката больше нет, свойство «главная копия не остаётся грязной» держат AC-1 и AC-5 сильнее (записи нет вовсе).

Без правки остаются и обязаны пройти:
`tests/test_brief.py::FreshMapTextTest::test_fresh_map_returns_the_file_as_is`,
`tests/test_brief.py::FreshMapTextTest::test_failed_freshness_check_marks_the_text_and_raises_an_alert`,
`tests/test_brief.py::DeveloperBriefStaleMapManifestTest`,
`tests/test_brief.py::DeveloperBriefTest`,
`tests/test_brief.py::AnalystMapComponentTest`,
`tests/test_01m5634e094qf7jx8hd3ksg4kn_external_brief.py::PultMapUntouchedTest`.

Код уровня модуля мандатом не покрывается и остаётся как есть: докстринг
файла `tests/test_01m4jmmh70nwjg72g422bfy1kc_brief_map_interpreter.py`
(историческая запись задачи 01M4JMMH70NWJG72G422BFY1KC; новое описание
сценария несёт докстринг правленой функции) и помощник
`fake_git_checkout_fails` в `tests/test_brief.py` (после удаления теста
отката без пользователей; уборка — строкой «Предложений системе» в
артефакте роли).

### Обоснование правки функций песочницы (ADR-0033, А2)

Правленых функций песочницы пять (больше двух): четыре в
`tests/test_brief.py::FreshMapTextTest` и одна в
`tests/test_01m4jmmh70nwjg72g422bfy1kc_brief_map_interpreter.py`. Правка
вынуждена сменой механизма: все пять подменяют или наблюдают дочерний
запуск генератора и откат `git checkout --`, которых после требования 1
нет; новых сценариев песочницы не добавляется. Случайный вход AC-5:
`setUp` файла `tests/test_01m4jmmh70nwjg72g422bfy1kc_brief_map_interpreter.py`
берёт зерно и строит от одного до трёх модулей; ветка `setUp` не меняет
(А5 его не видит), а утверждение о разделе `## orchestrator/m0.py` от
зерна не зависит — модуль `m0` есть при любом зерне.

## Оценка объёма и деление

Сработавшие сигналы: число затрагиваемых файлов зоны — 6 (≥ 5); прогноз
диффа дан ниже.

Прогноз диффа: 30 КиБ

**Обоснование монолита.** Зона — один механизм: код (`orchestrator/brief.py`
и две функции `scripts/codebase_map.py`), тесты этого же механизма и
регенерируемая карта. Разрезать нельзя: `brief.py` опирается на
`codebase_map.build_text`/`content_without_sha`, а правка пяти
долгоживущих тестов неотделима от смены механизма — на старом коде
правленые тесты красны, на новом коде прежние тесты красны (они ждут
дочернего запуска и отката). Часть «только генератор» мержима, но без
смысла (новые функции без пользователей), а `docs/codebase-map.md` —
общая зона, регенерируемая в любой части. Четыре из шести путей — файлы
тестов; кодовых файлов два.

Бюджет по калибровке `config.BUDGET_CALIBRATION_TABLE`: 9 критериев и 6
файлов зоны — уровень ~$45 (две итерации ревью заложены). Строка ТЗ
«Рамка: $25» ниже калибровки; она — подсказка `new`
(`orchestrator/catalog.py:137`), потолок задачи не задаёт; сузить потолок
до рамки вправе Оператор на гейте SPEC.

## Не входит

- Регенерация и коммит карты после слияния
  (`fsm_postmerge._regenerate_and_commit_map`) и перевод
  `fsm_postmerge._map_content_without_sha` на общую функцию генератора —
  только предложением в артефакте роли.
- Регенерация карты в рабочей копии задачи при подтяжке в
  `orchestrator/pull.py` — пишет в свою рабочую копию, не в главную.
- Проекция карты по зонам задачи и рост карты (отдельная строка копилки).
- Задание CI `codebase-map` (`.github/workflows/ci.yml`) и правило
  регенерации карты в `skills/conventions-core.md`.
- Устаревшие после правки комментарии в файлах «Только чтение»: ссылка на
  `brief._regenerate_map` в комментарии `orchestrator/fsm_postmerge.py`
  (строка 94) и упоминание регенерации в докстринге помощника
  `fake_git_for` в `tests/sandbox.py`.
- Закрытие строк `docs/backlog.md` (30.10 и CR-2026-12-02-9) и открытого
  алерта `brief.codebase_map_restore` — Оператор после слияния.
- Правка файлов только для чтения: `orchestrator/role_prompt.py`,
  `orchestrator/fsm_postmerge.py`, `orchestrator/fsm_merge_gate.py`,
  `orchestrator/gitcmd.py`, `orchestrator/context_package.py`,
  `orchestrator/alerts.py`, `orchestrator/config.py`,
  `orchestrator/store.py`, `orchestrator/runner.py`, `tests/sandbox.py`,
  `tests/test_01m5634e094qf7jx8hd3ksg4kn_external_brief.py`,
  `tests/test_01m4g8kpp8dvnbcpgcapsvmakz_codebase_map_root.py`,
  `tests/test_fsm_map_regen.py`, `.github/workflows/ci.yml`,
  `skills/test-authoring.md`, `docs/adr/0033-test-suite-rules.md`.
- Ускорение первой сборки при новом HEAD в процессе (≈3,4 с, разбор того же
  числа файлов): кэш снимает только повторные сборки при том же HEAD в
  одном процессе.

## Материалы

- ТЗ: `tasks/01M8WA24FQVXAAG8VJ1P7D3KW9/TZ.md`, адреса сверены по
  `origin/main` 4d336523.
- Черновик мандата Оператора — `ANSWER-CR9-mandate.md` (у Оператора).
- Самостоятельность генератора держит
  `tests/test_01m4g8kpp8dvnbcpgcapsvmakz_codebase_map_root.py:95` (копия
  сценария запускается процессом).
- Находка ревизии: `docs/audits/code-revision-2026-12-02.md`,
  CR-2026-12-02-9.
