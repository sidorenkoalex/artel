# Записка test_author

## Выяснено
- Все AC — долгоживущие файлы (SPEC: «Тесты — в новых долгоживущих файлах»); планка acceptance_tests/ пуста, plank-run отвечает «планки нет» — ожидаемо. preflight: все проверки «пройдена».
- tests/test_01m8pzxp66p23h805j15461kda_backlog_link_rules.py — AC-1, AC-2 (small, чистые функции notes.*).
- tests/test_01m8pzxp66p23h805j15461kda_new_backlog_argv.py — AC-3 (small: artel.main + patch catalog.cmd_new, config.ROOT=tmp_path).
- tests/test_01m8pzxp66p23h805j15461kda_backlog_link_flow.py — AC-4..AC-9 (medium: real_git + clone_artel_from_origin + толкатель; настоящие cmd_new/cmd_kill/cmd_note).
- Формат удержанной записи: поля kind/key/text как у прежней set-state; имена полей «ожидаемое начало» и «id задачи» SPEC не задаёт — тесты ищут их среди значений записи.
- Валидировано временным стабом (artel/notes/catalog/cleanup): все 99 тестов зелёные; стаб откатан git checkout. Красная фаза: 96 failed / 3 passed (2 argv-метода и plain set-state держат прежнее поведение — отмечено в маркерах).
- Стаб поймал 3 дефекта тестов: хвост «, ждёт» не «целое слово» по SPEC; вставка строки в origin била по разделителю копилки; сдвиг ссылки документов требует store.record_fixation до update-ref (после new фиксации нет).
- Пометки escalate в долгоживущем файле переход читает (fsm._tests_writing_ac_state → extra_markers).

## Не сработало
- cat/ls/xargs/$() в Bash отклоняются — только Read/grep.

## Где остановился
- Сдано. Эскалация AC-6/AC-7/AC-9 (done-часть): узел закрытия done — закрытая cleanup._commit_closing (guard запрещает закрытые имена в tests/), публичный approve на merge_gate сам двигает origin/main. Вопрос с вариантами — в комментариях в начале flow-файла. Части kill/new покрыты тестами.

## Чего не хватило
- Публичного входа в узел закрытия done без мержа; SPEC называет узел, но не его публичную поверхность.
