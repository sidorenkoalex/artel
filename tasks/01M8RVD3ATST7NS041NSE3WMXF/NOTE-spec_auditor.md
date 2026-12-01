# Записка spec_auditor — 01M8RVD3ATST7NS041NSE3WMXF (визит 6, spec_sha 2e82bdb9)

## Выяснено
- HEAD рабочего каталога прежний (ddc5fdbec), дерево чистое; реализации ещё нет (`normalize_ast_dump`, `accept_module_code` не найдены).
- Диф SPEC против визита 5 (blob 415e2037, `git cat-file -p`): изменён только абзац AC-4 (SPEC.md:398-409) и «Материалы» (:546-549) по решению гейта №5.1. Б-1 визита 5 закрыт.
- Опыт 3.13.12: образец (класс с декоратором, pytestmark=[], `x = None`, голый return) — `Return()` и `Constant(value=None)` и в форме по умолчанию, и с `show_empty=True`; форма списков до 3.13 несёт и `List(elts=[], ...)`, `arguments(posonlyargs=[], ...)`.

## Где остановился
SPEC-AUDIT.md: verdict pass, status ready.

## Чего не хватило
Интерпретаторов 3.11/3.12 для прямого опыта (вывод по исходнику ast.dump и show_empty=True).
