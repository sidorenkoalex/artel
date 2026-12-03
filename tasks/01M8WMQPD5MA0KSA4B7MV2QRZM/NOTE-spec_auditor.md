# Записка spec_auditor — 01M8WMQPD5MA0KSA4B7MV2QRZM

## Выяснено
- Адреса SPEC «Материалы» сверены с веткой (f98e95c3a): все верны (sandbox.py:434, 959, 1178, 1264, 1527, 1539, 1940, 2018, 2093, 2096; setUp Gitignore — 2103).
- Опыт git 2.50.1 во временном каталоге: `remote add` + `push origin main:main` меняют в клоне ровно `.git/config` (url+fetch), `refs/remotes/origin/main` (= HEAD) и reflog; reftable — HEAD `ref: refs/heads/.invalid`, в config `refstorage = reftable` (нижний регистр).
- `count_git_launches`, `no_stand_templates`, `stand_state`, `stand_git` на базе нет → AC-1 без `assert hasattr` падает AttributeError, не провалом (tests_writing.py:1343).
- `add_synced_origin` кладёт origin в отдельный `mkdtemp()`, не под `self.root` (sandbox.py:2029).
- Шаблон требования 3 копируется в `RealGitSandbox.setUp` до `isolate_keychain_and_role` (sandbox.py:1965 vs 1983).
- OutcomeGateSandbox зовёт add_synced_origin под шпионами run/Popen (outcome_gate_sandbox.py:287-297) — шпионы git не считают, безвредно.

## Не сработало
- Составные bash-команды и `cd` в шаге отклоняются — опыт git делал через `python3 -c`.

## Где остановился
- Вердикт concerns, SPEC-AUDIT.md записан.

## Чего не хватило
- Как гейт tests_writing собирает «код базы» (с sandbox.py ветки или нет) — искал в tests_writing.py:1396.
