# Записка developer — 01M8W8RHPJDDJJDB2XF663V843

## Выяснено
- Итерация 2, R1-F1: `mutation_run._reported_component` теперь отдаёт `None`, если `repo_context.profile_of` не `PROFILE_PRESENT` — запись без `weakening_scope`/`mutation_claim_scope` уходит в `suite_run._profile_command` с отказом «не прочитан» (как на базе).
- Новый тест `tests/test_mutation_run_profile.py` (3 случая); мутация (условие снято) — 2 красных. Вместе с файлом задачи — 15 passed.
- Карта регенерирована; REVIEW: R1-F1 размечен `fixed`.

## Не сработало
- Составная команда cp+python+pytest отклонена песочницей — мутацию делал через Edit.

## Где остановился
- PLAN status: ready, guard ок.

## Чего не хватило
- Ничего существенного.
