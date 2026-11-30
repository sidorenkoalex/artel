---
operator: Alexander Sidorenko
model: unknown
artel_sha: d630269a3ca5597d19c30c7f672721dad44bdf6d
---

# RETRO: 01M8NGBKW0G9AA0M4N04AFBFRK — Два нестабильных теста: постоянный вариант параметризации и префикс id после заведения родителя

Итог: done, sha 25f393cb592338402364f96caecec2dafc512d8d
Адрес артефактов: refs/artifacts/01M8NGBKW0G9AA0M4N04AFBFRK
Суть: Два нестабильных теста: постоянный вариант параметризации и префикс id после заведения родителя — 30.11 main дважды покраснел от нестабильных тестов, а не от слитого кода: на 6f344d10 (CI 46315059637) и на 4a90f245 (CI 46323088427); пока main красный, гейт мержа и `pin-update` отказывают (`docs/backlog.md:46`, `:446`). 1. `tests/test_acceptance_pycache_guards.py:185` параметризует `test_damaged_failure_mark_is_removed_and_build_runs` вариантом `str(int(time.time()) + 10 ** 8)`: значение — и идентификатор варианта — вычисляется из часов в момент сбора, рабочие процессы xdist собирают разные перечни («Different tests were collected between gw3 and gw1»).

Стоимость итого: $10.09
  analyst: $1.98, токенов 1682802 (input=36, output=14862, cache_write=173424, cache_read=1494480), провайдер claude, модель claude-opus-5-5
  spec_auditor: $3.96, токенов 6402821 (input=112, output=43949, cache_write=232484, cache_read=6126276), провайдер claude, модель claude-opus-5-5
  test_author: $2.83, токенов 4200795 (input=74, output=48569, cache_write=131802, cache_read=4020350), провайдер claude, модель claude-opus-5-5
  developer: $0.93, токенов 842729 (input=18, output=5165, cache_write=84712, cache_read=752834), провайдер claude, модель claude-opus-5-5
  reviewer: $0.38, токенов 177692 (input=8, output=3494, cache_write=35161, cache_read=139029), провайдер claude, модель claude-opus-5-5

Ревью: 0 итераций; приёмка: 0 отказ(ов)

Эскалации: нет

Приёмочные тесты: 7 тест(ов), 0 manual, 0 skip
