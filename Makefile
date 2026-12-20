.PHONY: pdf test clean
PY ?= python3
export PYTHONPATH := src

pdf:        ## build build/Great Britain Stamp Catalogue.pdf
	$(PY) -m stampcatalogue

test:       ## data integrity + smoke build
	$(PY) -m unittest discover -s tests -v

clean:
	rm -rf build
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
