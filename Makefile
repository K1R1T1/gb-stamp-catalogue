.PHONY: pdf test clean
PY ?= python3
# Optional overrides of catalogue.toml, e.g. `make pdf PAPER=letter BORDER=false`
# PAPER: a4 or letter.  BORDER: true (hole-punch binding margin) or false (none).
PAPER ?=
BORDER ?=
export PYTHONPATH := src

pdf:        ## build build/Great Britain Stamp Catalogue.pdf
	$(PY) -m stampcatalogue $(if $(PAPER),--paper $(PAPER)) $(if $(BORDER),$(if $(filter false,$(BORDER)),--no-border,--border))

test:       ## data integrity + smoke build
	$(PY) -m unittest discover -s tests -v

clean:
	rm -rf build
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
