## Выяснено
Проверены все 9 частей пакета и обе фазы review-checklist. HEAD b30acd8c157665a23e0e393e1540f8f6e95b0825, база 890d1cae087a2910ffb4c17349dd2c9a23915ad8; show подтвердил review. REVIEW.md iteration: 1, status: escalate; guard прошёл.
R1-F1 major: workspace.py:564 разрешает относительный backlink от cwd вместо admin. Настоящий стенд: own → git worktree repair --relative-paths → registered=True, точный корень/ветка, но untrusted/False → repair --no-relative-paths → own. Чтения сохранили все байты. Код не правился.
Планка 3 passed; FSM и прежний approve 57 passed/2 subtests; OnTaskBranchTest 7 passed/33 subtests; адаптации прямых модулей и соседи freshness 9 passed. Всего завершённых адресных тестов 73, подтестов 35. 14/14 сумм совпали с ANSWER-5, лок 1787cd00d135974428594896d1fc493a6263a240. Смысл адаптаций и границы потребителей сверены. Каталога выкладки планки после plank-run нет.
## Не сработало
gh api repos/sidorenkoalex/artel/actions/jobs/156064836944: rc=4, нет gh-авторизации. AC-18 не доказан; зелёный статус из пакета не заменяет публикацию applied/checkout/PLAN.
Первый запуск всего test_workspace.py ушёл в фоновую сессию; его результат не использован. Затем выполнен завершённый адресный OnTaskBranchTest. Предварительный опыт восстановления с --absolute-paths дал rc=129; повтор с правильным --no-relative-paths полностью завершился rc=0, все временные области очищены TemporaryDirectory.
## Где остановился
REVIEW передаёт Оператору блокер CI и major R1-F1. Вариант сначала вернуть код на исправление, затем сверить CI нового SHA рекомендован в разделе эскалации. Код, тесты, PLAN и чужие записки не менялись, коммитов нет.
## Чего не хватило
В пакете нет фактического checkout/публикации applied задания CI с актуальным PLAN. Для AC-18 нужна передача этого версионированного свидетельства через ANSWER; данные текущего комплекта и суммы перечислены в REVIEW.
