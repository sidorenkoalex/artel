---
task: 01M8WSW1GDQ83175PH1JEKVTGJ
type: spec_audit
author_role: spec_auditor
status: ready
verdict: concerns
signals: "б) мандат в ANSWER: Ослабление тестов разрешено: tests/test_artifact_materialization.py::MaterializeTaskDirTest::test_checker_refuses_unreadable_source_file, tests/test_review_package.py::CmdRunReviewPackageTest::test_developer_step_has_no_package; в) пути-признаки (тесты): tests/fixtures.py, tests/sandbox.py, tests/test_01m5r45m0fqb2wvrhybrf81jm6_batched_reads.py, tests/test_artifact_materialization.py, tests/test_docs_batch.py, tests/test_review_package.py; в) пути-признаки (гейты): orchestrator/advance_gates/tests_writing.py; в) пути-признаки (песочница ролей): orchestrator/runner.py; г) budget_usd 60 ≥ 45; д) ТЗ ссылается на ADR: ADR-0033."
spec_sha: 9d2eedafc505aced235dd6dab326c873ca2188d1
schema_version: 5
---

# SPEC-AUDIT: меньше запусков git на чтение и запись документов задачи

Третий аудит; код сверен с рабочим каталогом на 97c8d1f3 (та же база, что у
аудита 2 и решений гейта). Опыты — git во временном каталоге `tempfile.mkdtemp`
вне репозитория пульта, с пределом 10 с на запуск.

## ТЗ и SPEC
- Требования ТЗ 1–7 → SPEC требования 1–8; критерии AC-1–AC-9 перенесены.
- Решения гейта №1.1–№1.6 отражены: зона и вторая функция мандата
  (SPEC:8 `zones`, требование 8), случаи (4)–(6) AC-6 (SPEC:232–252),
  вариант А записи и запасной путь при сбое `ls-tree` (требование 5,
  AC-2 SPEC:195–203, AC-7 SPEC:279–283), форма `missing` (требования 2, 4,
  AC-8 SPEC:289–300), адрес `SpyRun` :1326 (SPEC:265).
- Решение гейта №2.1 (режимы AC-7) — SPEC:259–278, по смыслу дословно.
- ANSWER-1 (мандат двух функций с границами) — требование 8 и «Матрица
  неослабления»; ANSWER-2 (утверждения о `file_dir_conflicts` — в AC-9,
  не в AC-6) — AC-6 SPEC:246–248, AC-9 SPEC:302–317.
- Отступления от ТЗ (вторая функция, вариант А, запасной путь) — все из
  решений гейта; требований сверх ТЗ и решений нет.
Расхождений нет.

## Факты против кода
Подтверждено на 97c8d1f3:
- `artifact_branch.write_commit` orchestrator/artifact_branch.py:264;
  `commit_files` :338; `_write` :434; `read_tree` :937; `_cat_blobs` :999;
  `_blob_text` :1034; `materialize_task_dir` :1069, голова :1097, список
  :1102, `show` по файлу :1110, `OSError` :1114.
- `acceptance.materialize_from_branch` orchestrator/acceptance.py:3635,
  `_docs_revision` :3680/:3711, `ls_tree` :3682, `show` по файлу :3690.
- `store.record_fixation` orchestrator/store.py:1445; `fixation.fix`
  :1467 → `_read_ref` → `artifact_branch.ref_head` (orchestrator/fixation.py:57, :65);
  `external_artifact_sha` :1475 → тот же `ref_head` (fixation.py:75).
- `SpyRun` tests/sandbox.py:1326; подделка `hash-object`/`write-tree`/
  `commit-tree` и `update-index`/`update-ref`/`read-tree` — :1373–1374;
  passthrough — :1422.
- Мандатные места: tests/test_artifact_materialization.py:104 (подмена
  `gitcmd.show`, `assertRaises(OSError)`, роль `spec_auditor`);
  tests/test_review_package.py:1140 (метод), :1212–1218 (комментарий),
  :1288–1289 (второй `rev-parse … ref` после `refs/heads/{code_branch}`).
- Опыт (git, временный репозиторий): `ls-tree -r -z <40×a>` → код 128
  «fatal: not a tree object» — запасной путь режима (в) AC-7 с поддельным
  родителем наступает; `cat-file --batch` на `<40×a>:p.md` → `… missing`,
  код 0 — режимы (г)/(д) получают `missing`, как сказано в SPEC:277.
Не учтено SPEC (см. «Проверяемость», К-2): обе лёгкие подмены отвечают
кодом 1 на `rev-parse --verify … refs/artifacts/…` — tests/sandbox.py:1310
(`_ABSENT_REF_PREFIXES`), :1396–1398 (SpyRun, проверка стоит ДО ветки
passthrough :1422), :1495–1497 (`fake_git`).

## Проверяемость критериев
| Критерий | Проверяем | Ловимая мутация |
|---|---|---|
| AC-1 | да; до кода — 8 запусков против ≤ 3, красный `assert`, без рекурсии и зависания (настоящий git `real_git`, только чтение) | чтение по файлу; пакет на файл; лишний файл не удалён |
| AC-2 | да; до кода 4 `update-index`, 1 `read-tree` — красный | строка на файл; удаление вне пакета; перекодировка байтов; `read-tree` вместо записей `ls-tree` |
| AC-3 | да; до кода 4 `show`, 0 `cat-file` — красный | планка по файлу |
| AC-4 | да; до кода 2 `rev-parse` ссылки — красный | голова читается дважды |
| AC-5 | да; B литералом после замера, L = ⌊0,75 B⌋; до кода B > L — красный | неисполнено одно из требований 2–6 (при B ≈ 45 экономия ≈ 14) |
| AC-6 | да, «Зелёный с рождения» верно (опыт гейта №1.2, `--cacheinfo` отказывает во всех шести случаях) | непроверенный stderr; нет проверки конфликта; конфликт внутри записи; `remove` вычтен из родителя |
| AC-7 | частично — см. К-2 | в режиме (а) и в случае «`ls-tree` → 128»: расхождение расшифровки, потеря файлов родителя, отказ вместо запасного пути; в режимах (б)–(д) для выкладки — ничего без подмены головы |
| AC-8 | да; до кода — `find_spec` красный | сверка со строкой запроса; `missing` обрывает; обрезанный blob; не blob как содержимое; `missing` из ≥ 3 слов |
| AC-9 | да; до кода — `find_spec` красный | одно направление; нет конфликта внутри записи/зависимость от порядка; префикс строки; несортированность |

Поверхность решения: у AC-8 и AC-9 есть (простые значения на входе и
выходе); AC-1–AC-7 — поведение, фраза «почему нет» стоит (SPEC:177–183).
Критерия подключения, сводимого к «команда вызывает функцию», нет: AC-6
проверяет исход `write_commit`/`commit_files`.

«Зелёный с рождения»: AC-6 и AC-7 проходят на базе (AC-6 — опыт гейта;
AC-7 — эталон равен коду базы); критериев нового поведения в перечне нет;
AC-1–AC-5, AC-8, AC-9 на базе красные — в перечень не входят верно.

**К-2 (отклонение).** AC-7, режимы (б)–(д) (SPEC:265–278), для
`materialize_task_dir` и `materialize_from_branch` пусты по построению:
- `materialize_task_dir` читает голову `gitcmd.branch_head_sha` —
  `rev-parse --verify --quiet refs/artifacts/<id>` (orchestrator/gitcmd.py:2074);
  `SpyRun` в ОБОИХ режимах (tests/sandbox.py:1396–1398 стоит раньше
  passthrough :1422) и `fake_git` (:1495–1497) отвечают кодом 1 → голова ""
  → возврат "" до списка и чтения (orchestrator/artifact_branch.py:1098–1100).
  В режиме (г) «в репозитории без объектов ссылки документов» `gitcmd.git`
  не подменён — настоящий `rev-parse` ссылки не находит, исход тот же.
- `materialize_from_branch`: `_docs_revision` зовёт `rev-parse --verify
  --quiet refs/artifacts/<id>^{commit}` (orchestrator/acceptance.py:3714) —
  тот же префикс → ревизия "" → прежнее чтение по имени (требование 3), а не
  пакет.
Итог: и эталон, и любая реализация пакета дают одинаковый исход, тест AC-7
в этих режимах зелёный при сломанном запасном пути и при пакете, обходящем
подмену, — заявленные в строке «Ловит мутацию» SPEC:283–285 «запасной путь по
файлу не работает в лёгкой песочнице; пакет обходит подмену» не ловятся.
Чтобы режимы (б)–(д) исполняли путь пакета, тест должен задать непустую
голову подменой `gitcmd.branch_head_sha` (или `artifact_branch.ref_head` и
`_docs_revision`-ответа), как это делают существующие тесты, подменяющие
голову и `gitcmd.show` (например tests/test_fsm_autogate.py,
tests/test_acceptance_tests_flow.py). SPEC этого не задаёт. Частичное
покрытие той же мутации есть: правленая функция мандата (запасной `show` на
настоящем git) и существующие тесты с подменой головы и `show` — они
покраснеют при сломанном запасном пути; поэтому `concerns`, не `fail`.
Для записи (`write_commit`) режимы (б)/(в) не пусты: `read-tree`/`ls-tree`
и плотницкие команды идут через шпион, сравнение возвратов осмысленно.

Безопасность красной фазы: все критерии — `real_git` во временном
каталоге или лёгкие песочницы; хуков, fsmonitor, порождения процессов и
меняющих команд против репозитория пульта формы не требуют.

## Зоны
- Требования меняют `orchestrator/artifact_branch.py` (2, 3, 5),
  `orchestrator/acceptance.py` (3), `orchestrator/store.py` (6),
  новый `orchestrator/docs_batch.py` (4), новый `tests/test_docs_batch.py`
  (AC-8, AC-9), мандатные `tests/test_artifact_materialization.py`,
  `tests/test_review_package.py` — все в `zones` (SPEC:8).
- Вызывающие (`runner.py:1475`, `pull.py:643`, `advance_gates/tests_writing.py:420`,
  `acceptance.py:3885`) не меняются — сигнатуры прежние; `gitcmd.carpentry`
  уже есть (orchestrator/gitcmd.py), правка `gitcmd.py` не нужна.
- Защищённых путей (`skills/`, `templates/`, `gates.yaml`, `roles.yaml`,
  `.github/`) задача не трогает; песочница ролей (`runner.role_env`) не
  расширяется.
- Карта кодовой базы: новый модуль и правки `*.py` требуют регенерации
  `docs/codebase-map.md` (conventions-core) — `docs/` в «Не входит» SPEC:369
  перечислен как только чтение; регенерация карты — штатное действие
  разработчика, гейт зон её, по практике прежних задач, не отклоняет —
  отмечаю без отклонения.

## Матрица неослабления
| Что меняется | Какое свойство сейчас держит (тест, гейт, лимит, проверка — файл:строка) | Остаётся ли свойство после изменения | Чем покрыто после (тест файл:строка) или «не покрыто» | Решение |
|---|---|---|---|---|
| tests/test_artifact_materialization.py::MaterializeTaskDirTest::test_checker_refuses_unreadable_source_file — подмена пакета через `gitcmd.carpentry` для `cat-file` | нечитаемый документ у проверяющей роли — `OSError` (orchestrator/artifact_branch.py:1114) | да | правленая функция (запасной `show` обязан вызываться); AC-7 (а) нерасшифрованный blob | ок (ANSWER-1) |
| tests/test_review_package.py::CmdRunReviewPackageTest::test_developer_step_has_no_package — удаление одного `rev-parse … ref` (:1288–1289) | точный список git шага разработчика (tests/test_review_package.py:1244–1291) | да | правленая функция; tests/test_01m484rnv3qbdy3b0m16j916zp_artel_docs_ref.py:244; AC-4 | ок (ANSWER-1) |
| `write_commit`: `--cacheinfo`/`--force-remove` → один `--index-info` | отказ на недопустимом пути и на конфликте «файл/каталог» (git 128) | да — проверка stderr/кода и `file_dir_conflicts` | AC-6, AC-9 | ок |
| `materialize_task_dir`/`materialize_from_branch`: чтение по файлу → пакет | зеркало ссылки на диске, `OSError` у проверяющей | да | AC-1, AC-3, AC-7 (а); лёгкие режимы — см. К-2 | concerns (К-2) |
Прочие существующие тесты: сверка аудита 2 (черновая реализация чтения,
три партии файлов, включая test_fsm_autogate, test_pull, test_amend*, test_invariants,
test_doctor — красна только функция под мандатом) и опыт гейта №1.1 (полный
набор с записью вариантом А и одним чтением головы — 11836 passed, 0 failed)
сделаны на той же базе 97c8d1f3, код базы с тех пор не менялся. Раздела
«Меняемое поведение» в SPEC нет — правки идут мандатом, верно (список —
контейнер, не скаляр).

## Пути обхода гейтов
- К-2: AC-7 в режимах (б)–(д) исполнитель проходит буквально, не проверив
  ни запасной путь, ни соблюдение подмен на выкладке документов.
- AC-5: B пишет автор тестов до кода, разработчик сверяет; «подбор
  сценария» SPEC запрещает (SPEC:225–229) — обхода не вижу.
- AC-1 «не больше трёх запусков» допускает реализацию, не читающую `ls-tree`
  прежним `gitcmd.ls_tree_files` (например `ls-tree` через `carpentry`):
  счёт тот же, а точка подмены лёгких песочниц потеряна. Требование 2/3
  это запрещает текстом; ловят существующие тесты с подменой
  `ls_tree_files` — отклонением не считаю.

## Вердикт
`concerns` — одно отклонение, решаемое Оператором на гейте:

- **К-2.** AC-7, режимы (б)–(д) (SPEC:265–278, строка «Ловит мутацию»
  SPEC:283–285) для выкладки документов и планки пусты: `SpyRun` (оба
  режима, tests/sandbox.py:1396–1398) и `fake_git` (:1495–1497) отвечают
  отказом на `rev-parse --verify … refs/artifacts/…`, режим (г) без подмены
  `gitcmd.git` не находит ссылку → `materialize_task_dir` выходит до чтения
  (orchestrator/artifact_branch.py:1098–1100), `materialize_from_branch`
  читает по имени (orchestrator/acceptance.py:3680–3681, :3714). Мутации
  «запасной путь не работает в лёгкой песочнице», «пакет обходит подмену» в
  этих режимах не ловятся. Исправление — одна фраза: в режимах (б)–(д)
  голова и ревизия задаются подменой (`gitcmd.branch_head_sha` → sha;
  ответ `rev-parse … ^{commit}` → тот же sha), чтобы путь пакета
  исполнялся.
