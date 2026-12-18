# Артель

Мультиагентная система доведения запроса Оператора до смердженного MR.
Конвейер ролей-агентов, управляемый детерминированным конечным
автоматом; роли общаются материальными артефактами в git, автономия
дозируется политикой гейтов.

Документы: [design.md](docs/design.md) — исторический проект с пометками
о внедрении (роли, скилы, runtime, политика гейтов);
[roadmap.md](docs/roadmap.md) — действующий план, фазы,
задачи, экономика; [docs/adr/](docs/adr/) — решения (ADR-0003 —
целевые проекты, ADR-0004 — пульт и ассистент);
[docs/triggers.md](docs/triggers.md) — триггеры отложенных
механизмов; [docs/deferred/](docs/deferred/) — отложенное;
[docs/operator-gates.md](docs/operator-gates.md) — протокол ручных
гейтов Оператора; [docs/operator-session.md](docs/operator-session.md)
— контракт ассистентской сессии при Операторе;
[docs/retention.md](docs/retention.md) — что хранится вечно и что
чистит `prune`; [docs/retro/](docs/retro/) — дайджесты закрытых задач;
[docs/research/](docs/research/) — исследования (готовность к внешнему
проекту, 04.09).

## Где мы: артель ведёт себя как внешний целевой проект (A7)

Фаза 0 и Фаза A закрыты (13 и далее задач полного цикла «запрос →
смерженный MR» на самом пульте, критерий выхода — roadmap §2). Задача
A7 (сентябрь 2026) перевела пульт на единый контур целевого проекта для
любого target, включая саму артель: пульт исполняется из главной
копии с **пином** запущенной версии (`pin-update`, ADR-0013).
Действующая область проекта по [ADR-0021](docs/adr/0021-project-area-and-immutable-pult.md):

- `.artel/projects/<проект>/repo/` — клон проекта, включая `artel`;
- `.artel/projects/<проект>/worktrees/<id>/` — рабочая копия кода
  в отдельной ветке задачи `task/<id>-<slug>`;
- `.artel/projects/<проект>/tasks/<id>/` — временная выкладка документов;
- `refs/artifacts/<id>` в репозитории проекта — сохраняемая история
  документов от создания до закрытия и после него. Пути внутри ссылки —
  `tasks/<id>/<файл>`. Это отдельная от кода история, не каталог в main.

Прежние `artifact/<id>`, снимки закрытия и `.artel/worktrees/<id>` —
исторический формат. [Как прочитать активную и закрытую задачу](docs/multi-operator.md#чтение-документов-без-сети)
объясняет выбор проекта, проверку версии и ограничения обычного клона.
Текущая очередь — [стабилизация Артели в roadmap](docs/roadmap.md#стабилизация-артели--решение-оператора-13122026-вариант-с).

Действуют пять агентских ролей: `analyst` (SPEC из свободного ТЗ),
`spec_auditor` (независимый SPEC-AUDIT до гейта SPEC), `test_author`
(приёмочные тесты до кода, планка залочена фиксацией), `developer`,
`reviewer`. Пульт (`orchestrator`) — детерминированный `system`;
`verifier` — неисполняемая заготовка (`executor: none`), а проверки
после кода выполняются по verify-профилю проекта. Состав — [roles.yaml](roles.yaml).
Гейты spec_gate и merge_gate — ручные (`approve`/`reject`
по sha); acceptance умеет автопроход по политике gates.yaml (ADR-0007,
ADR-0010), manual/skip-критерии возвращают приём человеку. Один токен
на все роли (слоты в roles.yaml раздельные; разделение PAT — по
триггеру №3 из docs/triggers.md).

## Структура

```
orchestrator/  модульный пакет FSM-оркестратора + artel.py (CLI)
tests/         инварианты и юнит-тесты оркестратора
templates/     шаблоны документов ролей и Оператора (назначения ниже)
skills/        скилы ролей (процедурные знания, подключаются к промптам)
tasks/         в main только .gitkeep; документы — в refs/artifacts/<id> проекта
docs/          design, roadmap, invariants, adr/, audits/, deferred/, triggers,
               operator-gates, operator-session, retention, reference/, research/, retro/
scripts/       guard.py — валидатор структуры артефактов; codebase_map.py — карта кода
sandbox/       Dockerfile песочницы агента (в строй — задача B3)
gates.yaml     политика гейтов (ADR-0007): acceptance умеет auto, читает orchestrator/gates.py
roles.yaml     карта исполнителей и слоты токенов
targets.yaml   целевые проекты: forge, база, токен, no_paths, гейт мержа
.artel/        локальная БД, логи, области проектов, слой ролей, ТЗ Оператора (tz/)
```

Хранение `tasks/<id>/` в main — исторический формат. После уборки этапа 4
[ADR-0021](docs/adr/0021-project-area-and-immutable-pult.md) документов задач
там нет; действующие адреса ссылки и дисковой выкладки приведены выше.

Назначения [шаблонов](templates/): SPEC и QUESTIONS (батч вопросов) —
`analyst`, SPEC-AUDIT — `spec_auditor`, PLAN — `developer`, REVIEW —
`reviewer`. ANSWER и SPEC-GATE-DECISION — документы Оператора.
TEST_REPORT — резерв `verifier`, не обязательный результат действующего
конвейера и не отчёт `test_author`.

## Быстрый старт

```bash
python3 orchestrator/artel.py init                 # БД, слой ролей, посев
python3 orchestrator/artel.py target-init artel    # каталог проекта в .artel/
python3 orchestrator/artel.py new "Название" --tz tz.md   # ТЗ Оператора → analyst пишет SPEC
python3 orchestrator/artel.py auto <id>            # цикл до ближайшего гейта (фоном)
python3 orchestrator/artel.py approve <id> <sha>   # гейт: SPEC / приёмка / merge — по sha
python3 orchestrator/artel.py answer <id> ANSWER.md   # ответ на эскалацию
python3 orchestrator/artel.py status               # доска задач
python3 orchestrator/artel.py doctor [--fix]       # диагностика; --fix — уборка по явной команде
python3 orchestrator/artel.py pin-update <sha>     # продвинуть пин запущенной версии
```

Остальные команды (`pause [--now]`, `resume`, `release`, `budget`,
`amend-tests`, `kill`, `log`, `canary`, `prune`) — в справке
`artel.py` без аргументов. Команды пульта запускаются только из
главной копии (не из worktree); циклы `run`/`auto` — фоновым процессом.

Гейты verifying и merge требуют зелёного CI ветки: GitHub Actions
запускает джобы только в пределах бесплатной квоты минут и лимита
расходов аккаунта (Settings → Billing & plans); при нулевом лимите
после исчерпания квоты джобы падают без единого шага, и мержи встают.

## Инварианты (не нарушаются ни в одной фазе)

1. Всё детерминированное — код и пайплайны, не LLM. Оркестратор не думает.
2. Каждая передача между ролями — файл в `tasks/<id>/`, не контекст чата.
3. У каждого цикла — числовой лимит; после лимита — Оператор, не ретрай.
4. Молчание ≠ согласие: ручной гейт не «автопроходит» по таймауту.
5. Потолок задачи = её денежный бюджет; журнал шагов пишется всегда.

Полный реестр с кодирующими тестами — `docs/invariants.md`
(ослабление — только Оператор через ADR, см. ADR-0002).

## Статус

Исторический срез на 04.09.2026: после A7 и волны регрессий нового
контура — 114 задач done. Это не текущий счётчик; действующее состояние
и план — [roadmap](docs/roadmap.md).
