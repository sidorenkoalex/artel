---
operator: Alexander Sidorenko
model: unknown
artel_sha: fa9b94efc32facc6d960771c3fe7e57ad8d0954d
---

# RETRO: 01M8RG08BTRYRW0J2W2DA0FWV0 — Признак «GitHub не нашёл коммит» — по коду HTTP 422, а не по подстроке

Итог: done, sha 37fb6913e3370aae21ea16713b771d3fe5212660
Адрес артефактов: refs/artifacts/01M8RG08BTRYRW0J2W2DA0FWV0
Суть: Признак «GitHub не нашёл коммит» — по коду HTTP 422, а не по подстроке — `orchestrator/ci.py:876` — `_commit_not_found_in_origin(why)` возвращает `"422" in why`: любая подстрока «422» в сыром тексте отказа `gh` читается как ответ HTTP 422 («голова ветки не в origin»). 01.12.2026 CI main на 86a1d95d покраснел на `tests/test_01m574a6yqhapass9716z11g4q_actions_verdict.py::ArtelUnchangedTest::test_ac10_…` (подслучай `отказ='403 rate limit'`): текст отказа 403 лимита запросов несёт случайный идентификатор пользователя (`randrange(10**5, 10**7)`, строки 303-305 теста), и когда в нём встречается «422», `verifying_status` классифицирует лимит как «голова ветки не в origin».

Стоимость итого: $9.32
  analyst: $2.80, токенов 2677084 (input=60, output=16235, cache_write=248521, cache_read=2412268), провайдер claude, модель claude-opus-5-5
  spec_auditor: $3.67, токенов 3673329 (input=78, output=37289, cache_write=281653, cache_read=3354309), провайдер claude, модель claude-opus-5-5
  test_author: $1.47, токенов 1658794 (input=42, output=21374, cache_write=91215, cache_read=1546163), провайдер claude, модель claude-opus-5-5
  developer: $0.99, токенов 1091268 (input=24, output=5976, cache_write=83414, cache_read=1001854), провайдер claude, модель claude-opus-5-5
  reviewer: $0.40, токенов 189976 (input=8, output=3367, cache_write=37773, cache_read=148828), провайдер claude, модель claude-opus-5-5

Ревью: 0 итераций; приёмка: 0 отказ(ов)

Эскалации: нет

Приёмочные тесты: 2 тест(ов), 0 manual, 0 skip
