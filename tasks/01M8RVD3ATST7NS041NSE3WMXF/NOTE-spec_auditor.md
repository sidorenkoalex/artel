# Записка spec_auditor — 01M8RVD3ATST7NS041NSE3WMXF (визит 4, spec_sha 3fd61a98)

## Выяснено
- Адреса SPEC в amend.py (1027-1037, 1118-1121, 1440, 1450-1458, 1519-1524, 1598-1602), artel.py (228, 586-608, 2864-2865), guard.py:5136-5156, module_code.py:119/124/132-178 верны.
- Подмена `orchestrator.advance_gates.acceptance.blob_bytes` работает: acceptance.py зовёт её по имени модуля (глобал, :110, :137), module_code — `acceptance.blob_bytes`; amend.py blob_bytes напрямую не зовёт. `scripts.guard` импортируется везде как `from scripts import guard` — подмена `scripts.guard.normalize_ast_dump` видна изнутри.
- ЛОЖНО: `.github/workflows/ci.yml:274-302` — задание `python-min` на 3.11 (stack_ci.py --min → 3.11), гоняет только tests/test_invariants.py. Задание на 3.13 — `python`, ci.yml:207-273 (stack_ci.py → 3.13). Утверждение из решения гейта №3.2 и SPEC AC-4.
- Опыт 3.13.12: `return` → `Return()`, `x = None` → `Constant(value=None)` — одно имя поля `value`, разное обращение. Образец AC-4 не обязан нести ни то, ни другое → regex-нормализация `, \w+=None` проходит AC-4.

## Где остановился
SPEC-AUDIT.md: verdict concerns, отклонения Б-1 (ci.yml адрес), В-1 (образец AC-4 без None-полей).
