---
task: 01M8WG325FWBP9V8XV1RG0BG15
type: plan
author_role: developer
status: ready
schema_version: 5
---

# PLAN: prune для логов канарейки, итогов прогона, копий записи проектов и временных каталогов

## Подход
- `projects.backup_copy(path, stamp)` — вынос тела `_backup_copy`: файл
  создаётся `os.open(O_WRONLY|O_CREAT|O_EXCL, 0o600)` + `os.fdopen`;
  перебор суффикса `-<n>` прежний; `_backup_copy` зовёт её с
  `_backup_stamp()`.
- `prune.aged_files(root, cutoff, pattern)` — `iterdir` верхнего уровня +
  `fnmatchcase` (скрытые файлы не пропускаются), только `S_ISREG` по
  `lstat` (ссылки — мимо), `st_mtime < cutoff`, сортировка по имени.
- Новые виды `cmd_prune` (порог `LOG_RETENTION_DAYS`, без «последних N»):
  `aged_files(LOGS/"canary")`, `aged_files(acceptance.suite_results_dir())`;
  копии `targets-*.yaml` — `aged_files(LOGS, cutoff, "targets-*.yaml")`,
  отфильтрованные регуляркой `targets-<\d{8}T\d{6}Z>[-<n>].yaml`; самая
  свежая копия — максимум пары (метка, int(n или 0)) по всем обычным
  файлам этой формы, она не удаляется никогда; у оставшихся обычных копий
  с битами вне 0600 — сужение `chmod 0600` (без `--execute` — строка плана).
- Временные каталоги: `prune.tempfile` (ссылка модуля), `temp_root()`,
  `TEMP_PREFIXES`, `temp_orphans(root, cutoff)` на `_tree_files`/
  `_newest_mtime`; ссылки и не-каталоги мимо; с `.git` (`lexists`) —
  оставленная пара «есть .git»; сбой `lstat` по гонке — каталог пропускается.
  Порог — новая константа `config.PRUNE_TEMP_MIN_AGE_SEC = 86400`.
- `.artel/runners/<имя>` — только строка объёма (МиБ по `lstat` файлов
  `_tree_files`, дата самого свежего), ссылки не обходятся.
- `_print_report`: новые виды в формате существующих; «нечего убирать»
  считает новые удаляемые виды и сужения, но не строки «оставлен — есть
  .git» временных каталогов и строки `.artel/runners` — их печать идёт
  после признака. Сбой `unlink`/`rmtree`/`chmod` — строка «не удалён»/«не
  сужены», остальные продолжаются.
- `tests/sandbox.py`: `isolate_prune_temp(testcase)` (подмена
  `orchestrator.prune.tempfile` на `TempfileInTestRoot`) и два вызова по
  мандату ANSWER-1: в `TmpRootTest.setUp` рядом с `isolate_orphan_sweep`,
  в `RealGitSandbox.setUp` после подмены путей.
- Справка `artel.py` и `docs/retention.md` — новые виды.

## Шаги
1. `projects.backup_copy` + `_backup_copy` через неё.
2. `config.PRUNE_TEMP_MIN_AGE_SEC`; `prune`: `aged_files`, виды логов
   канарейки/итогов/копий targets, `temp_root`/`TEMP_PREFIXES`/
   `temp_orphans`, строки `.artel/runners`, отчёт.
3. `tests/sandbox.py::isolate_prune_temp` и два вызова.
4. Справка `prune` в `artel.py`, `docs/retention.md`, карта кода.
5. Прогон: планка `plank-run`, `tests/test_prune.py`,
   `tests/test_projects_target_set.py` и существующие тесты prune
   (`test_01m5kbqgmz051enrvs8f42ma4v_prune_retention.py`,
   `test_01m5m675f6k2te7ttjn3aet4pp_worktrees_prune.py`,
   `test_prune_abolished_rules.py`, `test_01m6kbd9fc36warwsy9z0jdmg5_target_set.py`).

## Покрытие требований

| Требование | Шаг |
|---|---|
| 1 | 1 |
| 2 | 2 |
| 3 | 2 |
| 4 | 2 |
| 5 | 2 |
| 6 | 2 |
| 7 | 3 |
| 8 | 4 |
| 9 | 4 |

## Влияние на систему
- Существующие виды `prune` и их строки не меняются; добавляются новые
  кандидаты. Тесты «нечего убирать» в песочницах не видят системный
  временный каталог (требование 7) — их ожидания прежние.
- `prune --execute` на машине Оператора теперь удаляет каталоги
  `artel-pycache-*`/`artel-merge-carpentry-*` без `.git` старше суток в
  системном временном каталоге; каталоги живого процесса старше суток без
  обновлений файлов тоже попадут (принято SPEC, порог — Оператора).
- Права копий `targets-*.yaml` 0600 — только сужение, данные не меняются.
- `tests/sandbox.py` — только по мандату ANSWER-1 (новая функция, два
  вызова); `TempfileInTestRoot`/`isolate_orphan_sweep` не трогаются.
- Новый лимит `PRUNE_TEMP_MIN_AGE_SEC` утверждён Оператором (класс
  «лимит», ADR-0002). Откат — revert merge-коммита.

## Итог реализации
- `plank-run` — 14 passed; `tests/test_prune.py`,
  `tests/test_projects_target_set.py`, существующие тесты prune и записи
  проектов — 80 passed; `test_sandbox_determinism_helpers.py`,
  `test_01m8nkd6gpkexyksn6n7gssgpy_unsent_doctor.py`,
  `test_codebase_map.py` — 63 passed.
- Свой файл `tests/test_prune_retention_kinds.py` (2 теста: права копии
  0600 при umask 0; файл с префиксом временного каталога — не сирота);
  обе заявки мутации проверены временной мутацией — красные, код возвращён.
- Карта кода регенерирована.

## Риски
- Гонка: файл временного каталога исчезает между обходом и `lstat` —
  каталог пропускается без исключения.

## Предложения системе
- Проверка «Ловит мутацию» временной мутацией в шаге: восстановление
  файла той же длины в ту же секунду оставляет устаревший `.pyc` мутанта
  (ложный красный соседнего теста). Скил coding-standards / `mutation-run`
  — советовать `-p no:cacheprovider` вместе с `PYTHONDONTWRITEBYTECODE=1`.
