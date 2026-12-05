# Записка spec_auditor (01M937CKM7PQARC36DT4VAC25E)

## Выяснено
- Круг 3 (SPEC sha 18de28de…, редакция 3 после решения гейта 1–7).
- Решения 1–7 перенесены: place_command/place_env (тот же объект — исполнено,
  True/True), AC-8 junk-файлы, Job.cost вычисляемое, AC-3(ж)/AC-5 bound 150,
  AC-7(д)(е), AC-9(е)(ж)(з), AC-11 первое утверждение — наличие функций.
- Опыт: стенд без ini — rootdir = cwd копии, id вида tests/test_fast.py::…;
  с --continue-on-collection-errors test_e1 исполняется (JOB_DONE), без ключа —
  только collect-error (rc 2). AC-9(з) различает.
- Опыт: pytest с холодным PYTHONPYCACHEPREFIX и timeout=3 на зависшем тесте —
  3,6–3,7 с. Повтор шедшего теста в AC-9(в) при PER_TEST=3, PAD=2 — предел 5 с:
  запас ~1,3 с (ветка «при снятии шёл h2»).
- gitcmd.read(repo, *args, timeout=, text=) -> CompletedProcess; Timeout(текст).
- _base_copy: метка владельца в holder, копия holder/base — clean не трогает метку.

## Не сработало
- cd в /tmp запрещён; опыты — python3 -c с tempfile без cd.

- Вердикт круга 3: concerns. К-1: AC-9(в) «итог не зависит» неверно при старте
  pytest > 2 с (повтор 5 с снимается до pytest-timeout). К-2: ориентир 120→180 с
  без ответа. К-3: решение 5 против ТЗ требования 5 (SPEC.md:932-936). К-4: отказ
  до замка при limit=None не проверяется.

## Где остановился
- SPEC-AUDIT.md записан (status ready, verdict concerns), guard — ок.

## Чего не хватило
- Перечня тестов-сканеров исходников orchestrator/ — искал rglob("*.py") в tests/.
