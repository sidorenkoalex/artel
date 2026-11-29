# Записка test_author

## Выяснено
- Все три AC — долгоживущие, планки в acceptance_tests/ нет (plank-run честно отвечает «планки нет»):
  - AC-1 (малый) — tests/test_01m8mnqqdcpt4bv0mfk9vfmqym_push_skip_rule.py: случаи `target-human`, без ключа `merge_gate` (указание Оператора п.1), `operator`; сверка с `targets.push_whitelisted`; текст есть среди строковых констант модуля.
  - AC-2, AC-3 (средний) — tests/test_01m8mnqqdcpt4bv0mfk9vfmqym_push_skip_doctor.py: запись github + target-human, клон есть/нет.
- Шпион git — обёртка `doctor.gitcmd.git` (in_repo зовёт модульный `git`), делегирует в настоящий — поэтому в красной фазе видны и `push --dry-run`, и алерт `branch_push_whitelist` (gitcmd._refuse) в `store.open_alerts`. Второй шпион — subprocess.
- Красная фаза: AC-1 — AttributeError; AC-2 «клон есть» — fail + push + алерт; «клона нет» — fail «клона нет»; AC-3 — зелёный с рождения.
- Валидация стабом (константа + функция по push_whitelisted + ветка в project_entry_checks после ROLE_SKIP): 46 passed вместе с tests/test_01m6ezxvfgh5z2876xwmqg35fp_gitlab_doctor_lines.py; стаб откачен `git checkout`.
- preflight: все проверки пройдены.

## Не сработало
- `ls`/`cat` через Bash в этой среде не запускаются — читать через Read, grep/sed работают.

## Где остановился
- Готово. Карту `docs/codebase-map.md` не регенерировал: правка вне tests/ с префиксом откатывается пультом — регенерация за разработчиком.

## Чего не хватило
- —
