# Записка analyst — 01M70S13QH8BAE8JET84DPZA7B

## Выяснено
- Четвёртый круг (третий возврат гейта SPEC, решения 1–2). Main теперь `25f393cb`; строки acceptance.py сдвинуты на +6 от `4a90f245` (`_compose_prepare` :1821, `_inside_tree` :1690, копия :1847). В SPEC прежние номера оставлены, сдвиг записан в «Материалах».
- Решение 1 (совпадение с HEAD) — новое требование 10 в конце (нумерация 1–9 не съехала); случаи в AC-2 (шаблон), AC-4 (уборка после отказа по env_file), AC-6 (compose_file), AC-8 (env_file).
- Решение 2 (realpath) — в требованиях 1, 2 (doctor: дерево — клон `repo_context.clone_path`), 9; сигнатура AC-1 получила `tree`: `compose_protection_refusal(project, tree, compose_file, template_rel, protected)`; симлинк-случаи в AC-1, AC-2, AC-6.
- Опыт git: `--literal-pathspecs diff --quiet HEAD --` → 0 чисто/неотслеживаемый/нет файла, 1 правка/индекс/chmod; вне репо 1 (не 128), но ls-files раньше отвечает 128.
- Тесты песочниц пишут шаблон/compose_file только в установке до коммита — не ломаются.

## Не сработало
- Перенаправление в /tmp и `$var` в Bash отклоняются; `git show main:… | grep` работает.

## Где остановился
- SPEC.md обновлён, 10 AC, 10 требований, budget 45, guard — ок. Шаг завершён.

## Чего не хватило
- Текста прежнего решения №1.6 (дерево для doctor) — взял клон из `compose_record_checks`.
