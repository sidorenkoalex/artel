---
task: 01M8WG325FWBP9V8XV1RG0BG15
type: review
author_role: reviewer
status: approved
iteration: 1
schema_version: 5
---

# REVIEW: prune для логов канарейки, итогов прогона, копий записи проектов и временных каталогов

## Фаза A — план
- Таблица покрытия полна: требования 1–9 → шаги 1–4, шаг 5 — прогоны.
- Шаги размера MR, не микрооперации; подход ложится на существующие
  помощники `prune` (`_tree_files`, `_newest_mtime`, `_remove_dirs`) и
  прежний формат отчёта — с архитектурой не конфликтует.
- «Влияние на систему» совпадает с diff: `prune.py`, `projects.py`,
  `config.py` (одна константа), `artel.py` (справка), `docs/retention.md`,
  `tests/sandbox.py` (функция и два вызова по ANSWER-1), тесты. Сверх
  заявленного — новый файл `tests/test_prune_retention_kinds.py`, он
  упомянут в «Итоге реализации». Откат — revert merge-коммита.

## Соответствие SPEC

| Требование | Вердикт | Комментарий |
|---|---|---|
| 1 | OK | `projects.backup_copy`: `os.open(O_WRONLY\|O_CREAT\|O_EXCL, 0o600)` + `fdopen`, перебор `-<n>` прежний; `_backup_copy` зовёт её с `_backup_stamp()` |
| 2 | OK | `prune.aged_files`: `iterdir` + `fnmatchcase` (скрытые не отсекаются), `S_ISREG` по `lstat`, `<` cutoff, сортировка по имени, нет каталога — `[]` |
| 3 | OK | а) `aged_files(LOGS/"canary")`; б) `aged_files(suite_results_dir())`; в) `_TARGETS_COPY` = форма `targets-<%Y%m%dT%H%M%SZ>[-<n≥1>].yaml` (сверено с `projects._backup_stamp`, projects.py:396), самая свежая — `max` по (метка, int(n)), только обычные файлы; сужение `mode & ~0o600` только у оставшихся обычных копий, план без `--execute` |
| 4 | OK | `temp_root()` через `prune.tempfile.gettempdir()` (без `mkdtemp`, как просил ANSWER-1); `TEMP_PREFIXES`; `temp_orphans` — ссылки и не-каталоги мимо, `.git` по `lexists` → «есть .git»; порог `config.PRUNE_TEMP_MIN_AGE_SEC = 86400`; другие префиксы не трогаются |
| 5 | OK | `_runner_lines`: только строки, без удаления; ссылки (и сам `runners`-ссылка) не обходятся; печать после «нечего убирать» |
| 6 | OK | строки новых видов в формате существующих; `return` после «нечего убирать» снят, признак не учитывает `temp_left`/`runner_lines` — их строки идут после него; сбой `unlink`/`chmod`/`rmtree` — строка и продолжение |
| 7 | OK | `isolate_prune_temp` + вызовы в `TmpRootTest.setUp` (рядом с `isolate_orphan_sweep`) и `RealGitSandbox.setUp` (после подмены путей) — ровно мандат ANSWER-1; прочие строки подготовок не тронуты |
| 8 | OK | разделы `docs/retention.md` для всех видов, ограничение `.git`, `.artel/runners`, ссылки `origin`; первая фраза дополнена |
| 9 | OK | справка `prune` в `artel.py` дополнена |

## Замечания

Блокирующих и major-замечаний нет. Два наблюдения ниже записаны не
замечаниями: они не требуют итерации, но важны Оператору.

- Наблюдение (ADR-0020 п.4, повтор долгоживущего) —
  `tests/test_prune_retention_kinds.py:18` `BackupCopyModeTest` повторяет
  свойство долгоживущего `tests/test_projects_target_set.py::test_ac2_backup_copy_is_0600_and_never_overwrites`.
  Временная мутация `0o600 → 0o666` в `projects.py:1063` роняет оба
  теста сразу (см. «Проверено исполнением»). Срез umask 0 не ловит ни
  одной мутации сверх AC-2. Вреда нет, тест можно убрать при следующей
  правке файла.
- Наблюдение Оператору (ADR-0018 п.3) — сторожа после мержа в `tests/`
  нет у правил безопасности `prune --execute`: каталог с `.git` не
  удаляется; ссылка `artel-pycache-*` не обходится; самая свежая копия
  `targets-*.yaml` хранится всегда; суффикс сравнивается числом.
  SPEC (одобрен Оператором) сам отнёс AC-3/AC-4 к разовым, поэтому
  разработчику это замечанием не ставлю. Разработчик дописал лишь срез
  «файл с префиксом — не сирота» (`tests/test_prune_retention_kinds.py:41`).
  Если регрессия снимет проверку `.git`, она пройдёт CI молча. Смягчает
  то, что `shutil.rmtree` на ссылке сам падает.

## Реестр замечаний

| id | статус | файл/строка | суть | последствие | решение |
|---|---|---|---|---|---|

(Замечаний нет.)

## Вердикт
approved — все требования 1–9 реализованы так, как требует SPEC.
Планка зелёная, тесты задачи и существующие тесты `prune` зелёные.
Мандат ANSWER-1 соблюдён: в `tests/sandbox.py` добавлены только новая
функция и два вызова, утверждения существующих тестов не менялись (в
diff `tests/` только дописывания). Карта кода свежая: после регенерации
отличается только строкой `built_at_sha`.

## Проверено исполнением
- `artel.py plank-run 01M8WG325FWBP9V8XV1RG0BG15` — 14 passed, код выхода pytest 0.
- `PYTHONDONTWRITEBYTECODE=1 python3 -m pytest -p no:cacheprovider -q tests/test_prune.py tests/test_projects_target_set.py tests/test_prune_retention_kinds.py tests/test_01m5kbqgmz051enrvs8f42ma4v_prune_retention.py tests/test_01m5m675f6k2te7ttjn3aet4pp_worktrees_prune.py tests/test_prune_abolished_rules.py tests/test_01m6kbd9fc36warwsy9z0jdmg5_target_set.py` — 82 passed, 35 subtests passed.
- Временная мутация `orchestrator/projects.py:1063` `0o600 → 0o666`:
  `test_ac2_backup_copy_is_0600_and_never_overwrites` и
  `BackupCopyModeTest::test_copy_is_0600_under_zero_umask` — оба
  FAILED. Код возвращён, `git status` чист.
- `python3 scripts/codebase_map.py` → `git diff docs/codebase-map.md`:
  отличается только `built_at_sha`, файл возвращён.

## Предложения системе
- Шаг ревью: мутация через `sed -i` в одной составной команде Bash
  требует подтверждения, которого в шаге нет. Работают только правка
  через Edit, прогон и обратный Edit. Стоит прямо сказать об этом в
  review-checklist («Сторож — проверен временной мутацией»).
- review-checklist / templates/REVIEW.md: у minor-замечаний нет пути к
  `approved`. Любая строка реестра не в статусе `accepted` блокирует
  гейт, а при создании записи статус может быть только `open`. Отсюда
  противоречие с правилом «0 blocker/major → approved». Нужен статус
  или пометка «не блокирует» для minor.
