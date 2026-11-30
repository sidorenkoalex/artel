# Записка analyst

## Выяснено
- Шаг 2 (возврат с spec_gate, 11 решений Оператора). Требования 1–8 не тронуты; переписаны AC-1, AC-2, AC-3, AC-5, AC-6; AC-4 без изменений. Новый раздел «Решения Оператора на гейте SPEC» — каким AC держится каждое решение.
- Утверждения решений о коде сверены и верны: cli.py:247–248 (branch_freshness → artifact_ref_sync), :330, :355; store.py:602 is_canary; github_adapter.py:159; artifact_branches.py:116–121, 206–214, 242–246; artifact_branch.py:471–472 ("rejected" → non-fast-forward), 500, 506–509, 587–588; fsm.py:38/42.
- Сигнатура AC-1: `ahead: int | None`; None → предупреждение (закрыто по умолчанию). База — `refs/remotes/origin/<base>`, строка task-branch-sync в all_checks после check_branch_freshness (она делает fetch).
- Budget оставлен 40 (6 AC, 4 зоны, рамка ТЗ $40). guard — ок.

## Не сработало
- (шаг 1) guard отказал за неклассифицированный branch_freshness.py — добавлен в «Не входит».

## Где остановился
- Готово, SPEC status: ready.

## Чего не хватило
- Ничего существенного: решения Оператора несли адреса строк.
