# Записка spec_auditor — 01M8RVD3ATST7NS041NSE3WMXF (визит 5, spec_sha 415e2037)

## Выяснено
- HEAD рабочего каталога прежний (ddc5fdbec); адреса amend.py/artel.py/guard.py/module_code.py визита 4 в силе.
- Б-1 визита 4 закрыт: ci.yml:207 `python` (stack_ci.py → 3.13, полный tests/), :274 `python-min` (--min → 3.11, только test_invariants.py).
- ЛОЖНО (SPEC.md:399-401, решение гейта №4.2): «3.11/3.12 печатают `Return(value=None)`». Пропуск поля `value is None and getattr(cls, name, ...) is None` в ast.dump — с 3.9 (bpo-36287), не зависит от show_empty; опыт 3.13.12: `ast.dump(..., show_empty=True)` (форма списков как до 3.13) даёт `Return()`. Разница форм — только пустые списки и `type_params=[]`. Мой В-1 визита 4 нёс ту же ошибку.
- 3.11/3.12 на машине не запускаются (нет интерпретаторов, /usr/bin/python3 требует подтверждения).

## Где остановился
SPEC-AUDIT.md: verdict concerns, отклонение Б-1 (ложная форма Return в 3.11/3.12).

## Чего не хватило
Интерпретаторов 3.11/3.12 для прямого опыта над формой ast.dump.
