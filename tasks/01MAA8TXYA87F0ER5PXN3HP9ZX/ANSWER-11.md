---
task: 01MAA8TXYA87F0ER5PXN3HP9ZX
type: answer
author_role: operator
status: ready
schema_version: 2
---

# ANSWER-11: ответ Оператора

## Ответы

Вариант А. Причина AC-17 воспроизведена независимо и устранена на временном стенде. В проекте LockTest нет CLAUDE.md в коммите main. orchestrator/brief.py:505–520 читает его через gitcmd.show. Файл только на диске недостаточен. До вычисления built_at_sha в начале role_environment внутри изолированного временного репозитория LockTest, только там, выполнить подготовку

~~~python
assert case.git("branch", "--show-current").strip() == config.MAIN_BRANCH
text = "# Конвенции\n"
(case.root / "CLAUDE.md").write_text(text, encoding="utf-8")
case.git("add", "--", "CLAUDE.md")
case.git("commit", "-qm", "конвенции стенда", "--", "CLAUDE.md")
assert case.git("show", config.MAIN_BRANCH + ":CLAUDE.md") == text
~~~

Не менять CLAUDE.md проекта. Сохранить подготовку карты с актуальной головой. При несовпадении calls печатать захваченный output в сообщении assertion. Снять только закрытый этим решением маркер AC-17. Артефакты шага и матрица сохранения

- Точный неизменённый тест на временной модели нового решения draft/ready и настоящих прежних гейтах дал без подготовки calls=['test_author'] и отказ брифа. С подготовкой 1 passed за 3,65 с. Последовательность draft при 0, ready при 0.125, ровно один PR и один лок до вызова дублёра разработчика. Подготовка подтверждает достижимость, в сдаваемых проверках обязательно оставить настоящую evaluate, исходную полную сдачу, настоящий auto и runner, наблюдателей и контроль числа вызовов. Не ослаблять лимиты, эскалации и утверждения. Не фиксировать временную модель нового механизма.
- Прежние условия ANSWER-6–10 сохраняются. Завершить остаток AC-9/13, sources/adaptations, проверки AC-14, исполнения команд и прежних ограничений, полноты и целостности источников. Приоритет фактической готовности, не формальному прохождению preflight. Не оставлять незавершённые проверки с заявлением готовности. При наличии нескольких препятствий в одном ответе перечислить все с проверенными фактами.
- Выписка Пульта после остановки на AC-17. Документы и fixed_sha 6806ba1b2ffffc93c7fe39ee7622a4a887723d51, код 3431c293344e3b9951a3539541598506096102de, база 61107b3e6ceb3229a5c8dcb53cd3efa0bdf497bf. В БД escalated из tests_writing, tests_locked_sha = NULL, нет лока, перечней закреплённых файлов и функций, принятого кода вне функций и суммы его базы. Ни один тест этого черновика пока не закреплён. Проверки базы остаются защищёнными. Сохранить все прежние свойства черновика. Сверить применимость при изменениях согласно ANSWER-10. SHA-256 черновика до ответа

e04b9d158dfb19aad3473e1a44612cb89ea5e58c80107643de51cef03223d7ba tests/test_test_submission.py
bd5acaaf8574ba4cc0e47ac5a80edbce1171883c22011c8dee60235ce02a47cb acceptance_tests/_document_probe.py
3f01ae881d798a6e8e4b2773e1cb8b3c6c64ec8abdc5190cb26a927efb074049 acceptance_tests/_submission_commands.py
4a5146fb704f94910a92d39c9d6cfbc836a24be5887a722905942cc9d3764db8 acceptance_tests/_submission_samples.py
aa9de36066a518cf62225ecc748a023f1f0a370a58821fdb84bd6f8081d1ad9c acceptance_tests/markers.py
dcecaf8222579c52eb80802b975a16a203eaa486d5151866c9fed56bac3916ea acceptance_tests/test_submission_atomicity.py
53ed2ab26b5d8b4db160b7526baa9e53c69be088fa4d27658dfc1f830f88925d acceptance_tests/test_submission_commands.py
e9ac84f37b74fcc70bf78e1006898f9e1dfad4a0776ca79d01b76e82c2bd9623 acceptance_tests/test_submission_documents.py
