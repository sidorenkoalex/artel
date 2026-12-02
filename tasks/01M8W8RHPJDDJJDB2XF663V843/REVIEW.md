---
task: 01M8W8RHPJDDJJDB2XF663V843
type: review
author_role: reviewer
status: changes_requested
iteration: 1
schema_version: 5
---

# REVIEW: команда mutation-run работает у записи проекта с одним компонентом и отчётом

## Фаза A — план
Таблица покрытия полна (требования 1–4 → шаги 1–2), шаги размера MR,
подход (решение по полям компонента в модуле команды, `suite_run` не
трогается) соответствует SPEC и требованию 4. «Влияние на систему»
совпадает с diff: изменён только `orchestrator/mutation_run.py` (+ карта).
Риск «второй вызов `targets.target`» в PLAN описан неточно: ошибка чтения
записи действительно уходит в `_profile_command`, но случай «запись годна,
а профиль `profile_of` не прочитан» план не рассмотрел — он и дал дефект
R1-F1.

## Соответствие SPEC

| Требование | Вердикт | Комментарий |
|---|---|---|
| 1 | OK | Запись вида записи пульта (с/без `runner: pult-pytest`, `select: []`, `report_args: []`) — отказа нет, `run_command` → `["python3","-m","pytest"]`; `_mutate` берёт команду из `run_command`, `extra` не тронут. |
| 2 | реализовано не так | Отказ по раннеру `pytest-own` теряется, когда `profile_of` отдаёт «не прочитан» при годной записи (R1-F1). Остальные случаи (мульти, отчёт, не pytest, непустые поля компонента) — OK. |
| 3 | OK | `profile_refusal`, `run_command` публичны; `_profile_refusal` — синоним; `_command` удалён, ссылок на него в `orchestrator/` и `tests/` нет (grep). |
| 4 | OK | Правка только в `mutation_run.py`; `suite_run` не меняется. |

## Замечания

- major — orchestrator/mutation_run.py:410-422 (`profile_refusal`) — проверка
  раннера выполняется только при `answer.outcome == PROFILE_PRESENT`, а новая
  ветка `_reported_component` срабатывает и тогда, когда `profile_of` отдал
  «не прочитан». Запись проходит `targets.target`, но `profile_of` считает
  профиль непрочитанным, если у компонента нет `weakening_scope`/
  `mutation_claim_scope` (обязательные `PROFILE_FIELDS`, `repo_context.py:184-189`).
  Воспроизведено (скрипт в «Проверено исполнением»): единственный компонент
  `command: [python3, -m, pytest]`, `report: junit-xml`, `long_lived_dir/_name`,
  `full_suite: ci`, `ci_job`, `failure_errors`, **`runner: pytest-own`**, без
  `weakening_scope` — `targets.target` ok, `profile_of` → «не прочитан»,
  `profile_refusal` → `''` (на базе — отказ «профиль … не прочитан» из
  `_profile_command`). Последствия: (1) требование 2 нарушено — раннер
  `pytest-own` гонится раннером пульта; (2) у любой такой записи (и без
  `runner`) команда проходит отказ и падает уже в фоне:
  `project_profile.full_suite_limit(target)` в `_mutate` (mutation_run.py:606)
  бросает `TargetsError` «нет подполя 'weakening_scope'» — вместо явного
  отказа до запуска пользователь получает упавший фоновый прогон.
  Предложение: в ветке записи-компонента сначала требовать
  `answer.outcome == PROFILE_PRESENT` (иначе — вернуть отказ «не прочитан»,
  например из `suite_run._profile_command`, как раньше), либо проверять
  `runner` по `fields` компонента; добавить тест в `tests/` (не в залоченный
  файл задачи) на запись «`runner: pytest-own` + нет `weakening_scope`» →
  отказ и на запись «нет `weakening_scope`» без runner → непустой отказ.

## Реестр замечаний

| id | статус | файл/строка | суть | последствие | решение |
|---|---|---|---|---|---|
| R1-F1 | fixed | orchestrator/mutation_run.py:410-422 | Ветка записи-компонента не учитывает исход `profile_of` «не прочитан»: проверка раннера пропущена, отказ «не прочитан» потерян | `runner: pytest-own` без `weakening_scope` проходит команду (нарушение требования 2); фоновый прогон падает `TargetsError` в `full_suite_limit` вместо явного отказа | Ветку компонента пускать только при `PROFILE_PRESENT` (иначе прежний отказ) или проверять `runner` по полям компонента; тест в `tests/` на оба случая. Разработчик (итерация 2): `_reported_component` отдаёт `None`, если `profile_of` не `PROFILE_PRESENT` — запись уходит в `_profile_command` с прежним отказом «не прочитан» (и в `profile_refusal`, и в `run_command`); тест `tests/test_mutation_run_profile.py` — без `weakening_scope` (с `runner: pytest-own` и без) → отказ «не прочитан», с прочитанным профилем и `pytest-own` → «не поддержан»; на мутации (условие снято) 2 случая красные |

## Вердикт
changes_requested — закрыть R1-F1.

## Проверено исполнением
- `python3 -m pytest tests/test_01m8w8rhpjddjjdb2xf663v843_mutation_run.py -p no:cacheprovider -q` — 12 passed за 4.4 с.
- `artel.py plank-run 01M8W8RHPJDDJJDB2XF663V843` — «планки нет: в источнике нет файлов test_*.py»: все критерии задачи — в долгоживущем файле `tests/`, прогнан выше.
- `python3 -m pytest tests/test_01m5npkpwfewtymbywvr797am6_mutation_run.py -q` — в среде роли висит до таймаута (первые 4 — F по таймауту), как и записано в PLAN «Предложения системе»; CI коммита 17fa9289 зелёный (16 проверок) — опираюсь на него.
- Сценарий R1-F1: `python3 -` со временным `targets.yaml` (подмена `config.TARGETS`), компонент с `runner: pytest-own`, без `weakening_scope`/`mutation_claim_scope`: `targets.target` → ok; `profile_of` → «не прочитан»; `profile_refusal` → `''`; `project_profile.full_suite_limit` → `TargetsError … нет подполя 'weakening_scope'`. Та же запись с `weakening_scope`/`mutation_claim_scope` → отказ «профиль проекта не поддержан командой mutation-run» (корректно). Без `runner` и без `weakening_scope` — тоже `''`, а `_profile_command` отдаёт «не прочитан».
- `python3 scripts/codebase_map.py` + `git diff -- docs/codebase-map.md` — расхождение только в `built_at_sha`, карта свежа (изменение откатано `git checkout`).
- grep `_command`/`_profile_refusal` по `orchestrator/`, `tests/` — удалённое `_command` нигде не используется и не патчится.

## Предложения системе
- `tests/test_01m5npkpwfewtymbywvr797am6_mutation_run.py` висит в среде роли и у разработчика, и у ревьювера — тесты модуля, который правит задача, роль локально проверить не может (класс «окружение роли ≠ окружение CI»); стоит пометить зависимость от среды или чинить обёртку git роли.
- Сторож «полный прогон запрещён» сработал на `pytest <один файл> -x --timeout 120` — ложный отказ на одиночном файле с ключами; стоит сверить разбор аргументов сторожа.
