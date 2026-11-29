# ADR-0009: Маршрут review → verifying → acceptance

Статус: заменён ADR-0015 в части порядка состояний (п.1); п.2 и
«Последствия» о `reject` из `verifying` действуют. Дата: 31.08.2026.
Решение Оператора.

Пометка 29.11.2026 — встречные связи с позднейшими решениями (текст
решения не менялся):
- К «Последствиям» («`verifying` при красном CI задачу сам не
  возвращает: только ручной `reject`»): позднейшие решения добавили два
  выхода из `verifying` назад в `in_dev`. Первый — команда Оператора
  `verify-fail` (ADR-0029, п.10, 26.10.2026). Второй — автоматический
  возврат гейтом по исходам при находке «сломан правкой» у компонента с
  `full_suite: ci` или `both` (ADR-0026, п.6, и ADR-0029, п.9;
  `orchestrator/advance_gates/outcome_integrity.py`, `verifying_gate`).
  При красном CI возврат по-прежнему только ручной.

## Контекст
T079 (B1b) вводит состояние `verifying` — ожидание CI между review
и acceptance (ADR-0003 §10, docs/design.md «запланированные
расширения маршрута»; решение Оператора по QUESTIONS T079, вопрос 2,
вариант B). Требование 4 SPEC T079 и локед-тест
`test_ac4_review_to_verifying.py` осознанно убирают прямой переход
«review → acceptance за один advance» — даже при уже-зелёном CI
остановка в `verifying` обязательна, иначе возвращается
«протаскивание» проверки внутрь одного шага.

Три теста неослабляемого `tests/test_invariants.py` кодируют старый
маршрут (один `advance` из review при approved-вердикте →
`acceptance`):
- `FreshVerdictGuardsAcceptanceTest.test_every_return_to_dev_requires_a_new_verdict`
- `FreshVerdictGuardsAcceptanceTest.test_escalation_and_return_do_not_make_the_verdict_fresh`
- `CountersNeverResetTest.test_no_transition_of_the_full_cycle_resets_a_counter`

Оба утверждения одновременно истинными быть не могут ни при какой
реализации. Разработчик T079 корректно эскалировал, файл не тронул
(ADR-0002), подготовил минимальный патч.

## Решение
1. Маршрут FSM: `review -(advance, свежий approved)-> verifying
   -(advance, CI ветки зелёный)-> acceptance`. Прямой переход
   review → acceptance упразднён.

   Пересмотрено ADR-0015, п.1 (06.09.2026): порядок состояний —
   `in_dev → verifying → review → acceptance → merge_gate`;
   `verifying` стоит перед ревью, из `verifying` зелёный CI ведёт в
   `review`, в `acceptance` ведёт одобренное ревью (второй инвариант
   36 `docs/invariants.md`; `orchestrator/fsm_advance.py`). Инвариант
   13 («review → acceptance невозможен без свежего вердикта») снова
   верен буквально.
2. Охраняемая семантика инвариантов НЕ ослабляется: свежий вердикт
   ревью по-прежнему обязателен для достижения приёмки (инвариант 13),
   счётчики не сбрасываются ни на одном переходе. Меняется только
   число шагов маршрута.
3. Тесты обновляются двумя операторскими коммитами В MAIN (не в
   ветку: залоченный приёмочный тест AC-14 задачи T079 верно
   запрещает ветке трогать no_paths — правка Оператора едет в обход
   ветки). Сначала — маршрутно-агностичная форма («после `advance`
   из review: если state == verifying — ещё один `advance`; затем
   assert acceptance», плюс пятая точка — verdict 4 в
   CountersNeverResetTest), зелёная и со старым FSM (до мержа T079),
   и с новым; строгость маршрута на этом интервале кодирует
   локед-тест AC-4 задачи. После мержа T079 — ужесточение до
   безусловного `assertEqual(state, "verifying")`: покрытие растёт,
   тесты кодируют и обязательность промежуточной остановки.

   Исполнено; после ADR-0015 тесты перестроены под новый порядок
   (`tests/test_invariants.py::FreshVerdictGuardsAcceptanceTest`
   ожидает `verifying`, затем `review`).

## Последствия
- `verifying` при красном CI задачу сам не возвращает: только ручной
  `reject` (симметрия с инвариантом 19; QUESTIONS T079 вопрос 2,
  вариант B); исчерпание потолка ожидания — эскалация.
- Автогейт acceptance (ADR-0007) не затронут: он срабатывает на
  переходе в acceptance, который теперь наступает из verifying.

Пересмотрено ADR-0015, п.1 (06.09.2026): переход в acceptance
наступает из `review`; автогейт срабатывает на нём
(`orchestrator/fsm_advance.py`, `_review_approved`). Возврат из
`verifying` только ручным `reject` действует без изменений
(`orchestrator/fsm.py`, `_cmd_reject`).
