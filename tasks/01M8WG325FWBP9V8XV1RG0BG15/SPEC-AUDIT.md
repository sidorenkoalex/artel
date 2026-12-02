---
task: 01M8WG325FWBP9V8XV1RG0BG15
type: spec_audit
author_role: spec_auditor
status: ready
verdict: pass
signals: "б) мандат в ANSWER: Ослабление тестов разрешено: tests/sandbox.py::TmpRootTest::setUp, tests/sandbox.py::RealGitSandbox::setUp; в) пути-признаки (тесты): tests/sandbox.py, tests/test_01m5m675f6k2te7ttjn3aet4pp_worktrees_prune.py, tests/test_projects_target_set.py, tests/test_prune.py; в) пути-признаки (гейты): orchestrator/fsm_merge_gate.py; д) ТЗ ссылается на ADR: ADR-0002, ADR-0033."
spec_sha: c610b27b48500f80acf94a8d7aa1167a778f205d
schema_version: 5
---

# SPEC-AUDIT: prune для логов канарейки, итогов прогона, копий записи проектов и временных каталогов

Аудит четвёртой редакции SPEC (после третьего решения Оператора на гейте
SPEC). Код сверен с рабочим каталогом на `a2ee7b283`.

## ТЗ и SPEC
- Требования ТЗ 1–8 перенесены в SPEC 1–9 (ТЗ 2 разделено на SPEC 2
  `aged_files` и SPEC 3 «виды»); «Не входит», зоны, сроки (90 дней, сутки),
  константа `config.PRUNE_TEMP_MIN_AGE_SEC = 86400` — совпадают.
- Отступления SPEC от буквы ТЗ — только по решениям Оператора на гейте:
  ТЗ 2в «последняя по имени» → пара (метка, числовой суффикс) (№1.2);
  только обычные файлы формы `targets-<метка>[-<n>].yaml` (№2.4);
  `artel-merge-carpentry-*` с `.git` только перечисляются (№1.1, SPEC 4, 8);
  AC-1 методом класса на `TmpRootTest` вместо «без песочницы» (№1.3);
  `budget_usd: 30` вместо «Рамка: $15» (№1.7).
- Третье решение отражено полностью: №3.1 — SPEC 6 (строки «оставлен — есть
  .git» не отменяют «нечего убирать») и отдельный случай AC-4; №3.2 — SPEC 5
  и случай ссылки в AC-5; №3.3 — преамбула критериев (вторая строка
  `prune.temp_root()` ≠ системный временный каталог).
- Мандат ANSWER-1 (две подготовки `tests/sandbox.py`) соответствует SPEC 7 и
  «Материалам». Требований вне ТЗ и решений нет.

## Факты против кода
Подтвердилось:
- `orchestrator/prune.py:353` `cmd_prune`; `:67` `_log_candidates` — только
  верхний уровень `config.LOGS` и суффиксы `.log`/`.prompt.txt` (`:60`, `:78`);
  `:101` `_newest_mtime` (у пустого — `lstat` каталога); `:266`
  `_canary_diag_candidates`; `:297` `_print_report`; `:306` — признак
  «нечего убирать», который СЕЙЧАС подавляется парами «оставлено»
  (`abolished_left`, `worktrees_left`) — решение №3.1 ссылается на него как на
  образец признака, а SPEC 6 прямо задаёт обратное для новых строк `.git`;
  мутация «скопировал образец» ловится отдельным случаем AC-4.
- В `prune.py` нет `tempfile` (поиск пуст) — довод SPEC 7 о падении подмены
  `mock.patch.object(prune, "tempfile", …)` на базе верен.
- `orchestrator/projects.py:1050` `_backup_copy`, `:1060` имя
  `targets-{stamp}{suffix}.yaml`, суффикс с `-1` (`:1059`), `open(..., "xb")`
  (`:1062`); `:392` `_backup_stamp`; вызывающие — `:523`, `:563`.
- `orchestrator/acceptance.py:4698` `suite_results_dir`, `:4704`
  `saved_failures`, `:4716` `save_failures`; временные каталоги
  `artel-pycache-` (`:93`), `artel-pycache-cwd-` (`:398`),
  `artel-pycache-build-` (`:466`), `artel-pycache-` (`:741`) — все под префикс
  `TEMP_PREFIXES`. Префикс живого прогона наполняется записью заново
  (`_copy_into`, `:566`–`:577`, `open(dest, "wb")`), mtime не наследуется от
  шаблона — живой каталог не выглядит «старше суток». Место шаблонов
  `pycache-templates-<uid>` (`orchestrator/config.py:145`–`:157`) под префикс не
  попадает.
- `orchestrator/fsm_merge_gate.py:268`–`:269` — `mkdtemp(prefix=
  "artel-merge-carpentry-")` и `git worktree add --detach` (файл `.git` в
  рабочей копии).
- `orchestrator/artel.py:713`–`:715` — строка справки `prune`.
- `orchestrator/config.py:596` `LOG_RETENTION_DAYS = 90`; `:16` `LOGS`;
  `PRUNE_TEMP_MIN_AGE_SEC` на базе нет.
- `tests/sandbox.py:623` `_SYSTEM_TEMP`, `:626` `TempfileInTestRoot`
  (`gettempdir` отдаёт свой `mkdtemp` теста, если тест не увёл
  `tempfile.tempdir`), `:655` `isolate_orphan_sweep`, `:1633`/`:1644`
  подготовка `TmpRootTest`, `:1947` `RealGitSandbox.setUp` без
  `super().setUp()` — вызов изоляции нужен в обеих подготовках, как в SPEC 7.
- `tests/test_prune.py:28` — классы на `TmpRootTest`;
  `tests/test_projects_target_set.py` — функциональный стиль (`:1`–`:40`).

Опытом во временном каталоге вне репозитория (python3, darwin, предел 20 с):
`Path.glob("*")` отдаёт скрытый `.g.tmp`; `os.utime(f.txt, (1000, 1000),
follow_symlinks=False)` даёт `lstat` 1000 при `stat` 2000 — случай `f.txt`
AC-1 различает мутацию «ссылка по lstat»; `os.open(O_WRONLY|O_CREAT|O_EXCL,
0o600)` при umask 0o022 — права 0o600.

## Проверяемость критериев
Красная фаза: у каждого критерия первая строка — `hasattr` новой функции
(на базе ложь), у AC-3/AC-4/AC-5 вторая — `prune.temp_root()` ≠
`tempfile.gettempdir()` теста; до кода и до изоляции песочницы тест
останавливается до `cmd_prune --execute` и системного временного каталога
не касается. Рекурсии git, порождения процессов, меняющих команд против
настоящих репозиториев критерии не задают: всё — каталог теста, лёгкая
песочница или `RealGitSandbox`. Критериев, зелёных на базе, нет —
раздел «Зелёный с рождения» не нужен.

| Критерий | Проверяем | Ловимая мутация |
|---|---|---|
| AC-1 | да | «<=» вместо «<» (`b.txt` при cutoff 2000; [] при cutoff 1000); рекурсия (`d/`); ссылка по давности цели (`e.txt`) и по lstat (`f.txt`); пропуск скрытых (`.g.tmp`); шаблон не применяется; несуществующий каталог — исключение |
| AC-2 | да | права от umask (0644 вместо 0600); перезапись копии/потеря суффикса `-1` |
| AC-3 | да | отбор мимо `aged_files` (подкаталог, ссылка, `.x.tmp`); сравнение суффикса строкой (`-2`/`-10`); ссылка или имя другой формы как самая свежая; удаление единственной старой копии; сужение прав по ссылке; изменение прав без `--execute`; сбой одного вида (каталог 0o500) останавливает прочие или молчит; «нечего убирать» на повторе не учитывает новые виды |
| AC-4 | да | ссылка на старый каталог удалена; каталог с `.git` удалён; чужой префикс (`artel-canary-w`) удалён; порог 90 дней или без порога (двухсуточный/часовой каталоги); оставленный `.git` подавляет «нечего убирать» |
| AC-5 | да | удаление содержимого `.artel/runners` при `--execute`; строка объёма отсутствует в плане/исполнении; строка подавляет «нечего убирать»; обход ссылки на каталог вне пульта |
| AC-6 | да | изоляция подключена только к одной из двух песочниц |

Поверхность решения (ADR-0032): AC-1, AC-2, AC-4, AC-6 — с публичным именем,
вход и выход простыми значениями; AC-3 и AC-5 — с фразой, почему отдельной
функции решения нет; AC-3 утверждает равенство исхода команды выводу
`aged_files` на тех же входах (критерий подключения).

Замечание (не отклонение): безопасная форма сравнивает с
`tempfile.gettempdir()` теста; тест, который сам уведёт `tempfile.tempdir` в
свой корень, получит от `TempfileInTestRoot` тот же каталог
(`tests/sandbox.py:643`–`:645`) и упадёт на второй строке навсегда. Очевидный
путь посева — каталог `prune.temp_root()` — этого не делает; автору тестов —
не уводить `tempfile.tempdir`.

## Зоны
Зоны SPEC = зоны ТЗ: `orchestrator/prune.py`, `orchestrator/projects.py`,
`orchestrator/artel.py`, `orchestrator/config.py`, `docs/retention.md`,
`tests/sandbox.py`, `tests/test_prune.py`, `tests/test_projects_target_set.py`.
Покрывают все требования (SPEC 1 — `projects.py`; 2–6 — `prune.py`, константа —
`config.py`; 7 — `tests/sandbox.py`; 8 — `docs/retention.md`; 9 — `artel.py`).
Регенерация `docs/codebase-map.md` (новые открытые функции) — общая зона
`config.COMMON_ZONES` (`orchestrator/config.py:988`). Защищённых путей
(`orchestrator/config.py:866`) задача не трогает; песочница ролей не
расширяется. Файлы «только чтение» ТЗ менять не требуется.

## Матрица неослабления

| Что меняется | Какое свойство сейчас держит (тест, гейт, лимит, проверка — файл:строка) | Остаётся ли свойство после изменения | Чем покрыто после (тест файл:строка) или «не покрыто» | Решение |
|---|---|---|---|---|
| `tests/sandbox.py::TmpRootTest::setUp` (`:1633`) — вызов `isolate_prune_temp` | пути `config` и уборка сирот `doctor` в каталоге теста (`tests/sandbox.py:1644`) | да — прежние подмены не меняются | `tests/test_prune.py:178` и тесты `prune` на `TmpRootTest` остаются зелёными; разовый AC-6 | мандат ANSWER-1 |
| `tests/sandbox.py::RealGitSandbox::setUp` (`:1947`) — вызов `isolate_prune_temp` | своя песочница с настоящим git | да | `tests/test_01m5m675f6k2te7ttjn3aet4pp_worktrees_prune.py:394`, `tests/test_pin_prune_orphan_guards.py:86` остаются зелёными; разовый AC-6 | мандат ANSWER-1 |
| `projects._backup_copy` (`orchestrator/projects.py:1050`) — через `backup_copy` и `os.open(..., 0o600)` | создание без перезаписи (`:1062` `"xb"`) | да, права сужаются (усиление) | AC-2 долгоживущий в `tests/test_projects_target_set.py` | ок; прямых вызовов `_backup_copy` в `tests/` нет |
| новый лимит `config.PRUNE_TEMP_MIN_AGE_SEC = 86400` | — (новый, ADR-0002 «лимит») | — | AC-4 (двухсуточный/часовой каталоги) | утверждён Оператором 03.12 |
| `_print_report` — новые строки и признак «нечего убирать» | существующие строки и «нечего убирать» (`orchestrator/prune.py:306`) | да — новые строки дописываются, утверждения существующих тестов (`tests/test_prune.py:183`, `tests/test_01m5kbqgmz051enrvs8f42ma4v_prune_retention.py:187`, `tests/test_prune_abolished_rules.py:68`) ищут свои строки через `splitlines()`/`assertIn` | существующие тесты остаются зелёными: в песочницах нет `.artel/runners`, логов канарейки и копий, временный каталог изолирован | ок |

Существующие тесты, вызывающие `cmd_prune`, — только на `TmpRootTest`,
`InitializedTmpRootTest` и `RealGitSandbox` (в т.ч.
`tests/test_pin_prune_orphan_guards.py:101`); подмена `prune.cmd_prune` в
`tests/test_01m3xtf5506gf43hd51ece230t_role_refusal.py:57` от изменений не
зависит. Ломающихся тестов без мандата не найдено. Раздела «Меняемое
поведение» SPEC не несёт — смен ожиданий нет.

## Пути обхода гейтов
- `backup_copy` с `open("xb")` и последующим `chmod 0o600` пройдёт AC-2, хотя
  SPEC 1 требует `os.open` с режимом: окно между созданием и `chmod` с
  правами 0644. Поведенчески тест это не различает; сверка — на ревью
  (SPEC 1 задаёт способ явно).
- Изоляция только через `TempfileInTestRoot` не исключает, что `temp_root()`
  вызовет `mkdtemp()` без `dir` (ANSWER-1, «Независимая проверка») — сверка
  на ревью; AC-6 ловит лишь подключение к обеим песочницам.
Иных путей выполнить SPEC буквально в обход смысла критериев не найдено.

## Вердикт
pass — отклонений нет. Решения Оператора на гейте SPEC №1–№3 отражены в
SPEC и не противоречат друг другу; утверждения о коде подтверждены
(`orchestrator/prune.py:297`, `:306`; `orchestrator/projects.py:1050`, `:1060`;
`orchestrator/acceptance.py:4698`; `orchestrator/fsm_merge_gate.py:268`;
`tests/sandbox.py:626`, `:1644`, `:1947`), поведение инструментов — опытом.
Для ревью: способ создания копии (`os.open` с 0o600, SPEC 1) и отсутствие
`mkdtemp()` без `dir` в `prune.temp_root()`; автору тестов — не уводить
`tempfile.tempdir` в тестах AC-3/AC-4/AC-5 (`tests/sandbox.py:643`).
