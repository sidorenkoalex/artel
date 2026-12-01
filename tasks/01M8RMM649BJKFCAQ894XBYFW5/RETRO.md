---
operator: Alexander Sidorenko
model: unknown
artel_sha: fa9b94efc32facc6d960771c3fe7e57ad8d0954d
---

# RETRO: 01M8RMM649BJKFCAQ894XBYFW5 — прогоны и проверка критериев по перечню функций задачи

Итог: done, sha 083bdcfe2322355e283ad226c53ed5336bd7bd39
Адрес артефактов: refs/artifacts/01M8RMM649BJKFCAQ894XBYFW5
Суть: прогоны и проверка критериев по перечню функций задачи — ADR-0033 п.7 разрешает новому долгоживущему тесту задачи быть функцией в файле тестов модуля (`tests/test_<модуль>.py`), п.9 — принадлежность теста задаче определяется перечнем функций задачи (задача Т5, 01M8Q3Y2VWRMR3QRSP3RKVEBE4: `acceptance.long_lived_functions_manifest`, `guard.long_lived_function_digests`).

Стоимость итого: $35.11
  analyst: $6.20, токенов 6555389 (input=126, output=50395, cache_write=498196, cache_read=6006672), провайдер claude, модель claude-opus-5-5
  spec_auditor: $12.97, токенов 22194395 (input=322, output=125883, cache_write=774064, cache_read=21294126), провайдер claude, модель claude-opus-5-5
  test_author: $6.05, токенов 13101700 (input=140, output=71085, cache_write=259050, cache_read=12771425), провайдер claude, модель claude-opus-5-5
  developer: $2.49, токенов 24670926 (input=286, output=15505, cache_write=655976, cache_read=23999159), провайдер claude, модель claude-opus-5-5
  reviewer: $0.88, токенов 661572 (input=16, output=8125, cache_write=75561, cache_read=577870), провайдер claude, модель claude-opus-5-5

Ревью: 0 итераций; приёмка: 0 отказ(ов)

Эскалации: 1 (последняя): эскалация от разработчика: **Код причины:** залоченный тест расходится с гейтом, влитым в main после…

Приёмочные тесты: 0 тест(ов), 0 manual, 0 skip
