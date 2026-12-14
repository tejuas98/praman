.PHONY: install demo test bench check clean

install:
	python3 -m pip install -e .

demo:
	PYTHONPATH=src python3 -m praman.cli demo

test:
	PYTHONPATH=src python3 -m unittest discover -s tests -v

bench:
	python3 benchmark/run_benchmark.py

check: test bench

clean:
	rm -rf receipts build dist .pytest_cache
	find . -name '__pycache__' -type d -prune -exec rm -rf {} +
	find . -name '*.pyc' -delete
