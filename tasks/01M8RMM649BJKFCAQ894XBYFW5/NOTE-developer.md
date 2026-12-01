# Записка developer

## Выяснено
- Реализация завершена ранее (183634f15, e944343b8): acceptance.long_lived_targets/long_lived_texts/_function_span/_node_criterion_file, CriterionFile.problem; pull.py и fsm_autogate._plank_sources на новых функциях; plank_run._long_lived_arg(arg, t, task_id, target); guard.module_test_files, guard.indented_ac_marker_hits.
- ANSWER-1: Оператор поправил сцену AC-2 (amend-tests, e62a4f4fa, `two_owner_base_scene`). После этого все три долгоживущих файла задачи — 29 passed (последовательно, ~2 мин).
- Ветка не отстаёт от main (HEAD..main пусто) — подтяжка не понадобилась.
- Карта перегенерирована: в ней появилась `two_owner_base_scene` из правки Оператора.
- Начала текстов «перечень долгоживущих файлов не прочитан…» / «долгоживущий файл планки не прочитан…» держит models._PULT_BLAME_STARTS — сохранены.

## Не сработало
- pytest -n 4 в шаге: воркеры падают «node down» — гонять последовательно.
- В Bash-команде `$?` отклоняется («simple_expansion») — используй `&& echo OK`.

## Где остановился
- PLAN.md: status ready, раздел «Эскалация» заменён на «Закрытая эскалация (ANSWER-1)», guard ок.

## Чего не хватило
- Знания, что гейт Т6а-1 уже в main и ломает сцену AC-2 (нашёл только прогоном) — в прошлом шаге.
