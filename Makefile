PY ?= python3

.PHONY: install test demo validate

install:
	$(PY) -m pip install -e ".[dev]"

test: install
	$(PY) -m pytest

validate: install
	$(PY) -m utility_knowledge_layer validate

demo: install
	$(PY) -m utility_knowledge_layer demo
