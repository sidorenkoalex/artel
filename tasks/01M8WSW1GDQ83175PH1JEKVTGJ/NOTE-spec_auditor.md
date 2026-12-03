# Записка spec_auditor (аудит 2, spec_sha 877c1ddb)

## Выяснено
- Решения гейта 1–6 и ANSWER-2 перенесены в SPEC полностью (зоны, треб. 5 вариант А + запасной путь, AC-6 (1)–(6), AC-9 входы, AC-8 форма missing, SpyRun :1326).
- Адреса сверены на 97c8d1f3: write_commit :264, read-tree :293, cacheinfo :306-308, force-remove :312-313; materialize_task_dir :1069/:1097/:1102/:1110/:1114; materialize_from_branch acceptance.py:3635; record_fixation store.py:1445/:1467/:1475; test_review_package :1140, :1288-1289 (rev-parse ref после refs/heads), комментарий :1212-1218; SpyRun :1326, _PLUMBING_* :1373-1374.
- Опыт git 2.50.1: удаления несуществующих путей/каталога, пробелы в пути — --index-info = база. cat-file --batch: путь в кавычках (не ASCII) — `<sha>:"..." missing`; симлинк — blob цели.
- Опыт: черновая реализация чтения (треб. 2–3: read_files + batch_blobs) в копии дерева — первый батч тестов (materialization, acceptance, plank_helper, docs_dir_layout, batched_reads, branch_freshness_gate): краснеет только функция под мандатом (:115).

- Батч 2–3 (24 файла, вкл. test_review_package, fsm_autogate, pull, amend*): 592 passed.
- Находка К-1: AC-7 в режиме SpyRun passthrough с НАСТОЯЩИМ родителем — D/F-деревья: эталон даёт поддельный "f"*40 (update-index фейк), новая реализация отказывает по настоящему ls-tree → равенство невозможно; режимы подмены show/fake_git не задают состояние git.
- SPEC-AUDIT.md черновик записан: verdict concerns, К-1.

## Не сработало
- pytest -n в шаге запрещён сторожем роли — только последовательные прогоны файлов.

- Батч 4 (28 файлов, вкл. test_invariants, test_doctor): 680 passed — путь чтения других тестов не ломает.

## Где остановился
SPEC-AUDIT.md сдан: verdict concerns (К-1), status ready, guard ок; скрипты опыта убраны task-rm.

## Чего не хватило
ls/cat недоступны в Bash — опыты python-скриптами exp_audit2*.py в каталоге документов (убрать task-rm).
