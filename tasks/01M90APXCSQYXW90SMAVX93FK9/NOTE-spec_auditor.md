# Записка spec_auditor (SPEC sha 20fa17f3, круг 3)

## Выяснено
- Решения гейта №2 (1–4) внесены полностью: шпион `store.db` в AC-5, входы «CLAUDE.md\x»/«templates\PLAN.md» в AC-1, общий стенд разовых AC (real_git + clone_artel_from_origin), 7(а) через `--show-toplevel` и сценарий подкаталога в AC-17.
- Опытом: `_doc_commit_path_refusal("CLAUDE.md\\x")` — отказ, `is_protected_path` — True: вход ловит снятие запрета `\`.
- Опыт с эталоном и мутантами `limit_change_refusal`: на всех входах AC-3/AC-4 проходят оба мутанта — (а) маскирует любую не-bool константу (строки: `ARTEL_ROLE_ENV`, `MAIN_BRANCH`, `CANARY_SKIP_FULL_SUITE_ENV` в config.py — их смена ослабляет защиты); (б) маскирует Assign на любой глубине (`ast.walk`). Это отклонения 1–2.
- Строка вывода треб. 12 (SPEC.md:157) ни одним AC не проверяется — малое отклонение 3.

## Не сработало
- grep с обратными кавычками в шаблоне и git в каталоге документов требуют подтверждения; sha SPEC считал через hashlib.

## Где остановился
SPEC-AUDIT.md сдан: status ready, verdict concerns, 3 отклонения; guard — ок.

## Чего не хватило
—
