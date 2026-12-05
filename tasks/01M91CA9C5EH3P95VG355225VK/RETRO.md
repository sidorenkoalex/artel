---
operator: Alexander Sidorenko
model: unknown
artel_sha: 9393387a6f9ae4d30245ae42171e9b8775b3af7e
---

# RETRO: 01M91CA9C5EH3P95VG355225VK — предел сценариев в тестах задачи: функции правил — признак сценария, раздел SPEC, счёт и находки (ТА1а)

Итог: done, sha 2b00f102a5d551434e15cd09fb44d7a79f41a3c5
Адрес артефактов: refs/artifacts/01M91CA9C5EH3P95VG355225VK
Суть: предел сценариев в тестах задачи: функции правил — признак сценария, раздел SPEC, счёт и находки (ТА1а) — Поправка 02.12.2026 к ADR-0033 (пункты А2 и А4, `docs/adr/0033-test-suite-rules.md`): долгоживущих сценариев — не больше двух на задачу; SPEC называет их критериями `AC-<n>` со связкой, которую держит каждый; большее число и большее число вариантов `parametrize` — только строкой SPEC с обоснованием до гейта SPEC.

Стоимость итого: $27.27
  analyst: $7.70, токенов 6156401 (input=110, output=72722, cache_write=645162, cache_read=5438407), провайдер claude, модель claude-opus-5-5
  spec_auditor: $12.79, токенов 16823757 (input=246, output=134940, cache_write=866150, cache_read=15822421), провайдер claude, модель claude-opus-5-5
  test_author: $2.69, токенов 2906154 (input=52, output=56220, cache_write=127650, cache_read=2722232), провайдер claude, модель claude-opus-5-5
  developer: $2.81, токенов 3370257 (input=42, output=39446, cache_write=174050, cache_read=3156719), провайдер claude, модель claude-opus-5-5
  reviewer: $1.27, токенов 1016119 (input=20, output=15869, cache_write=96834, cache_read=903396), провайдер claude, модель claude-opus-5-5

Ревью: 0 итераций; приёмка: 0 отказ(ов)

Эскалации: нет

Приёмочные тесты: 2 тест(ов), 0 manual, 0 skip
