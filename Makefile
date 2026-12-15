.PHONY: install test data local render deploy verify clean

install:
	python -m pip install -e ".[dev]"

test:
	python -m pytest -q

data:
	python -m cleanroom_lab.generate_data --out data

local: data
	python -m cleanroom_lab.local_cleanroom --data data --out outputs

render:
	python -m cleanroom_lab.deploy render --out build/sql

deploy:
	python -m cleanroom_lab.deploy all

verify:
	python -m cleanroom_lab.deploy verify

clean:
	rm -rf build .pytest_cache
