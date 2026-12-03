# Записка analyst

## Выяснено
- Возврат с гейта SPEC: решения 1–6 (decision-CR2-spec-gate-1). Адреса сверены: tests/test_review_package.py:1212–1218 (комментарий), :1288–1289 (второй rev-parse ref); tests/sandbox.py:1326 SpyRun; artifact_branch.py:293 read-tree, :306–315 --cacheinfo/--force-remove.
- Мандат на обе функции уже в ANSWER-1.md.
- Решение 2 противоречит «Зелёному с рождения»: утверждение `docs_batch.file_dir_conflicts` внутри AC-6 падает на базе (модуля нет), а тесты критерия из перечня обязаны пройти на базе (advance_gates/tests_writing.py:1334–1339). Это вопрос, не правка — QUESTIONS.md, SPEC.md не тронут.

## Где остановился
- QUESTIONS.md (один вопрос, дефолт A — перенести утверждение в AC-9). После ответа: переписать SPEC по решениям 1–6 (зоны + tests/test_review_package.py, раздел «Матрица неослабления» из ANSWER-1, треб. 5 — только вариант А + запасной путь при сбое ls-tree, AC-2 +«нет read-tree, один ls-tree», AC-6 случаи 4–6, AC-7 +ls-tree 128 и адрес :1326, треб. 2/AC-8 — форма missing), удалить QUESTIONS.md.

## Чего не хватило
- Ничего.
