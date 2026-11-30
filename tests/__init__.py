import os

try:
    from .direct_git import prefer_direct_git
except ModuleNotFoundError as exc:
    # Зеркала пакета tests в тестах пульта собирают только __init__.py и
    # sandbox.py — без этого модуля вставки нет, прочие отказы — наружу.
    if exc.name != "tests.direct_git":
        raise
    DIRECT_GIT_DIR = None
else:
    DIRECT_GIT_DIR = prefer_direct_git(os.environ)

# Секреты запуска не доходят до тестов и их дочерних процессов (SPEC
# 01M8MQWSR7VTXQMD7MDRAWWPQ4, требования 4-6): очистка самого os.environ,
# один раз при импорте пакета — до первого теста и до рабочих процессов
# xdist; переменную, выставленную позже самим тестом, она не трогает.
from orchestrator import stack as _stack  # noqa: E402

_stack.drop_secret_env(os.environ)
