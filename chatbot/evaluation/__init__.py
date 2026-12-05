"""Offline evaluation suites (retrieval, text-to-SQL, query understanding).

These are command-line tools, not part of the runtime application. They are
kept outside ``src/`` but remain importable because ``chatbot/`` itself is on
``sys.path`` (see ``pyproject.toml`` ``tool.pytest.ini_options.pythonpath``).
"""
