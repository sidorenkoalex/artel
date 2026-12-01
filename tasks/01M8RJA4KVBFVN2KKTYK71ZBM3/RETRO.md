---
operator: Alexander Sidorenko
model: unknown
artel_sha: fa9b94efc32facc6d960771c3fe7e57ad8d0954d
---

# RETRO: 01M8RJA4KVBFVN2KKTYK71ZBM3 — снятие постоянных тестов о тестах; проверка формы и сетевых адресов на гейте мержа

Итог: done, sha 6e22255be6b5db4e19375a15fe860685688b8c4d
Адрес артефактов: refs/artifacts/01M8RJA4KVBFVN2KKTYK71ZBM3
Суть: снятие постоянных тестов о тестах; проверка формы и сетевых адресов на гейте мержа — Решение Оператора 30.11.2026 (ADR-0033 п.13): постоянных тестов о тестах нет, форму добавленных и изменённых функций `tests/` проверяет пульт.

Стоимость итого: $27.29
  analyst: $4.98, токенов 4612534 (input=88, output=44105, cache_write=408343, cache_read=4159998), провайдер claude, модель claude-opus-5-5
  spec_auditor: $11.00, токенов 19416973 (input=282, output=119136, cache_write=610004, cache_read=18687551), провайдер claude, модель claude-opus-5-5
  test_author: $6.06, токенов 11200181 (input=184, output=82619, cache_write=280295, cache_read=10837083), провайдер claude, модель claude-opus-5-5
  developer: $4.20, токенов 10430305 (input=126, output=30226, cache_write=194409, cache_read=10205544), провайдер claude, модель claude-opus-5-5
  reviewer: $1.05, токенов 1067047 (input=24, output=9240, cache_write=83487, cache_read=974296), провайдер claude, модель claude-opus-5-5

Ревью: 0 итераций; приёмка: 0 отказ(ов)

Эскалации: 1 (последняя): test_author: критерий неисполним тестом — AC-1: SPEC треб. 9 (долгоживущий файл на закрытой _test_form_diff_gate) против запрета закрытых имён guard long_lived_sign_hits: принять обращение getattr по имени-строке (А, дефолт), перенести в разовую планку (Б) или открыть имя правкой SPEC (В)?; AC-2: тот же вопрос, что AC-1 (закрытая _test_form_diff_gate в долгоживущем файле); AC-3: тот же вопрос, что AC-1 (закрытая _test_form_diff_gate в долгоживущем файле); AC-4: тот же вопрос, что AC-1 (закрытая _test_form_diff_gate в долгоживущем файле); AC-5: тот же вопрос, что AC-1 (закрытая _test_form_diff_gate в долгоживущем файле); AC-8: тот же вопрос, что AC-1, плюс вызов закрытого _cmd_approve_merge_gate с t={"branch": …} и подмена закрытых шагов тела гейта до новой проверки и _ensure_branch_head_published

Приёмочные тесты: 7 тест(ов), 0 manual, 0 skip

Приложения Оператора применены: skills/coding-standards.md
