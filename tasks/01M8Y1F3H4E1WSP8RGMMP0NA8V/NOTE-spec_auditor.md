# Записка spec_auditor

## Выяснено
- Адреса ТЗ/SPEC подтверждены: fsm.py:1718/1724/1758/1775/1969/1971; fsm_autogate.py:57/108/137/179/284/392; verify.py:41/67/159/189; lease.py:145/383; artel.py:875/2638/2686/2795; runner.py:1369; answer.py:290; store.py:1556/1662; canary.py:1398/1409; gitcmd.py:1698; workspace.py:64; guard.py:833.
- store.set_state пишет «state -> <state>» (store.py:1364) — VISIT_ACTION верен.
- Пути к done мимо _approve_merge_gate нет: mr_sync._close только из awaiting_human (туда — через гейт мержа); canary — свой путь (не входит).
- Подтяжка на приёмке/гейте мержа: merge --no-ff (pull.py:558), конфликт карты — тем же коммитом слияния; не-слияние на ветке задачи — только чекпоинт WIP перед merge (pull.py:540) и сжатие/перебазирование (только in_dev, fsm_advance.py:903). Факт 8 держится.
- Опыт git: rev-list --first-parent --parents печатает всех родителей слияния.
- Модель (худший случай) на существующих тестах approve: красный только test_ac2_closing… (факт 12). Стенд DocsSandbox снимает ARTEL_ROLE (merge_closing.py:172-175) — manual-check в нём не откажет признаком роли. make_task отдаёт task["head"].
- Свип test_invariants не сверяет полноту с таблицей диспетчера; тест справки (help_registry:76,93) потребует строку в «Команды:» — SPEC её требует.
- Гейт FAIL_TO_PASS берёт только добавленные (A) долгоживущие файлы (tests_writing.py:1081) — правленый test_merge_closing туда не попадает.

## Находки (в вердикт)
1. approve_refuses: откуда номера без pass и голова — не задано (approve_refusal отдаёт строку); AC-14 подменяет approve_refusal и head_chain, но не acceptance_manual_numbers → навязывает разбор строки. Номер критерия с fail — в подсказке или нет — неоднозначно.
2. Нет долгоживущего критерия подключения класса «пропуск» (AC-12/13 только отказ); поверхность AC-12/13 названа approve_refusal, а fsm зовёт approve_refuses.
3. Нет AC на отказы cmd_manual_check «планка не прочитана», «голова не прочитана», на «Использование:» диспетчера.
4. Раздела «## Зелёный с рождения» в SPEC нет (есть абзац «О красноте до кода»); правленый test_ac2 на базе зелёный при manual=0.

5. Fail-open: ls_tree None → [] и show None — пропуск (fsm_autogate.py:150/161); acceptance_manual_numbers даст ([], None), автогейт же отказывает по has_files (:388).

## Где остановился
- SPEC-AUDIT.md написан: verdict concerns, status ready, guard ок. Временный _auditsim_plugin.py убран task-rm.

## Чего не хватило
- Bash с awk/циклами отклоняется — только простые grep/sed.
