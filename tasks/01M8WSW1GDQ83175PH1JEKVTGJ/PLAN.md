---
task: 01M8WSW1GDQ83175PH1JEKVTGJ
type: plan
author_role: developer
status: ready
schema_version: 5
---

# PLAN: меньше запусков git на чтение и запись документов задачи

## Подход

Профиль «до» (требование 1) снят до правки кода: шпион `subprocess.run`
модуля `gitcmd` (как `git_argv_spy` планки), сценарий S AC-5 дословно,
счёт по подкомандам на каждом этапе. База — голова ветки 56695c40 (код
зон тот же, что на 97c8d1f3 планки).

| Этап S | до | подкоманды «до» | после | подкоманды «после» |
|---|---|---|---|---|
| `commit_files` двух документов | 10 | rev-parse 1, read-tree 1, hash-object 2, update-index 2, write-tree 1, commit-tree 1, update-ref 1, remote 1 | 9 | rev-parse 1, ls-tree 1, hash-object 2, update-index 1, write-tree 1, commit-tree 1, update-ref 1, remote 1 |
| `materialize_task_dir` | 13 | rev-parse 1, ls-tree 1, show 11 | 3 | rev-parse 1, ls-tree 1, cat-file 1 |
| `materialize_from_branch` | 9 | rev-parse 3, ls-tree 1, show 4, merge-base 1 | 6 | rev-parse 3, ls-tree 1, cat-file 1, merge-base 1 |
| `append_passport_line` | 9 | show 1, rev-parse 1, read-tree 1, hash-object 1, update-index 1, write-tree 1, commit-tree 1, update-ref 1, remote 1 | 9 | read-tree заменён ls-tree, прочее то же |
| `record_fixation` | 3 | rev-parse 3 | 2 | rev-parse 2 |
| **Итого** | **44** | rev-parse 9, show 16, read-tree 2, update-index 3, … | **29** | rev-parse 8, show 1, cat-file 2, ls-tree 4, update-index 2, … |

B = 44 совпадает с литералом `BASE_RUNS_S` планки; L = 33; после — 29
(−34 %), порога 25 % хватает без расширения зоны. Сценарий «`new` →
`advance` → запись → бриф» для справки отдельно не замерялся: его
стенд в песочнице несёт десятки посторонних запусков (скилы, карта,
гейты), а решение по AC-5 принимает S; экономия на нём — те же узлы
(выкладка документов на старте шага, запись, фиксация на переходе).

Решения:
- `orchestrator/docs_batch.py` — две чистые функции без git:
  `batch_blobs` (разбор `cat-file --batch` по порядку запросов, признак
  `missing` — окончание строки, после оборванного/неразобранного — всё
  `None`; тело найденного не-blob пропускается по размеру, разбор
  продолжается) и `file_dir_conflicts` (каталоги-предки всех путей
  родителя и записи против записываемых путей, в обе стороны,
  отсортированно).
- Чтение: `artifact_branch.read_files(task_id, rev, paths)` —
  публичная обёртка над `_read_files(repo, rev, paths)`
  (`materialize_task_dir` уже знает репозиторий). Пакет — один
  `cat-file --batch` через `gitcmd.carpentry` на `<rev>:<путь>`; путь в
  кавычках в пакет не идёт; путь без blob в ответе — `gitcmd.show(rev,
  путь)`; blob — `_blob_text` (не расшифровался — `None`, без
  `show`, как в `read_tree`). `_cat_blobs`/`read_tree` не тронуты.
- `acceptance.materialize_from_branch`: разрешённая ревизия —
  `read_files`; не разрешилась — прежний `artifact_branch.show` по имени
  ссылки по файлу.
- Запись (вариант А): `write_commit` → `_stage_index`. Нет файлов и
  удалений — прежний `read-tree`. Иначе `ls-tree -r -z <родитель>`
  (`_parent_entries`); ненулевой код (и неразобранная запись) — прежний
  код целиком (`_stage_by_files`: `read-tree`, `--cacheinfo` на файл,
  `--force-remove`). Затем `file_dir_conflicts` (пути `remove` не
  вычитаются) — отказ; `hash-object` на файл; один `update-index -z
  --index-info`: записи родителя, файлы `100644`, удаления `0 <нули>`
  (ширина нулей — по длине sha, sha-256 репозиторий не ломается).
  Ненулевой код или непустой stderr — отказ (путь с `..` git пропускает
  с кодом 0 и предупреждением).
- `store.record_fixation`: `артефакты=` — тот же `sha` фиксации, без
  второго `ref_head`. `fixation.external_artifact_sha` остаётся (снятие —
  вне задачи, см. «Предложения системе»).

## Шаги

1. Профиль «до» сценария S (готово, таблица выше).
2. `orchestrator/docs_batch.py` (`batch_blobs`, `file_dir_conflicts`).
3. `artifact_branch`: `read_files`/`_read_files`/`_cat_paths`,
   `materialize_task_dir` через них.
4. `acceptance.materialize_from_branch` через `read_files`.
5. `artifact_branch.write_commit`: `_stage_index`, `_parent_entries`,
   `_hash_blob`, запасной `_stage_by_files`.
6. `store.record_fixation`: одно чтение головы.
7. Мандатные правки двух тестов (ANSWER-1): подмена `cat-file` через
   `gitcmd.carpentry` в `test_checker_refuses_unreadable_source_file`
   (без смены модульного кода — ответ `mock.Mock`), удаление второго
   `rev-parse … ref` и слов комментария в
   `test_developer_step_has_no_package`.
8. Карта `docs/codebase-map.md`, профиль «после», прогоны.

## Покрытие требований

| Требование | Шаг |
|---|---|
| 1 | 1, 8 |
| 2 | 3 |
| 3 | 3, 4 |
| 4 | 2 |
| 5 | 5 |
| 6 | 6 |
| 7 | 3–6 (поведение: планка AC-6/AC-7 — эталон прежнего кода) |
| 8 | 7 |
| 9 | долгоживущий `tests/test_docs_batch.py` (test_author), планка |

Проверки шага:
- `plank-run 01M8WSW1GDQ83175PH1JEKVTGJ` — 124 passed (AC-1–AC-7).
- `python3 -m pytest tests/test_docs_batch.py tests/test_artifact_materialization.py tests/test_review_package.py tests/test_01m5r45m0fqb2wvrhybrf81jm6_batched_reads.py` — 196 passed.
- `tests/test_acceptance.py tests/test_artifact_branch_*.py tests/test_git_fixation.py tests/test_gitcmd_carpentry.py tests/test_step_refixation.py` и тесты ссылки документов (`*docs_ref*`, `test_retro_artifact_branch_reads.py`, `test_workspace_clone_docs_refs.py`) — 141 passed.
- Сторож правленого теста: временная мутация «отказ `cat-file` → пустые
  байты вместо `None`» в `_cat_paths` — `test_checker_refuses_unreadable_source_file`
  красный; мутация снята.

## Влияние на систему

- Точки подмены сохранены: список — `gitcmd.ls_tree_files`, запасное
  чтение — `gitcmd.show`, пакет и запись — `gitcmd.carpentry` (запись 33
  `docs/invariants.md`). Лёгкие песочницы (`SpyRun`, `fake_git`, подмена
  `show`) получают тот же исход, что от прежнего кода — это держит AC-7
  по режимам (а)–(д).
- Отказы записи не ослаблены: конфликт «файл против каталога» ловит
  `file_dir_conflicts` до `update-index` (`--index-info` сам его не
  отвергает), невалидный путь — stderr/код `update-index`; сбой
  `ls-tree` родителя ведёт в прежний код, а не в пустой список.
- Существующие тесты: правлены только две функции под мандатом
  ANSWER-1, утверждения `assertRaises(OSError)`/`assertEqual` прежние;
  модульный код файлов не тронут.
- Вызывающие (`runner`, `pull`, `tests_writing`, гейты) не тронуты;
  сигнатуры `write_commit`, `materialize_task_dir`,
  `materialize_from_branch`, `record_fixation` прежние.
- Откат — revert одного merge-коммита задачи; данных и схем не меняет.

## Риски

- git старше 2.x с иным поведением `--index-info` на невалидном пути:
  проверка stderr консервативна — лишний отказ, а не потеря файла.
- Не-ASCII пути `ls-tree` отдаёт в кавычках (core.quotepath) — они, как
  и прежде у `read_tree`, читаются `show`; на числе запусков это видно
  только для таких путей.

## Предложения системе

- `fixation.external_artifact_sha` после этой задачи без пользователей
  в коде (только упоминание в докстринге `default_code_sha`) — снять
  отдельной правкой.
- `append_passport_line` по-прежнему читает паспорт `show` по имени
  ссылки и отдельно разрешает голову в `_write` (9 запусков на строку) —
  кандидат на следующий шаг «git 4» (чтение по уже разрешённому sha).
- Bash роли не пускает `cat`/`ls` и `find` после `cd` — профиль
  пришлось снимать временным pytest-файлом с записью в каталог
  документов; команды пульта для профиля запусков git на сценарии нет.
