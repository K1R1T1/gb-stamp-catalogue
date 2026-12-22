.PHONY: pdf pptx clean
PY ?= python3
# Optional overrides of catalogue.toml, e.g. `make pdf PAPER=letter BORDER=false`
# PAPER: a4, letter or sleeve.  BORDER: true (hole-punch binding margin) or false (none).
PAPER ?=
BORDER ?=
export PYTHONPATH := src

OPTS = $(if $(PAPER),--paper $(PAPER)) $(if $(BORDER),$(if $(filter false,$(BORDER)),--no-border,--border))

pdf:        ## build build/Great Britain Stamp Catalogue.pdf
	$(PY) -m stampcatalogue $(OPTS)

pptx:       ## build build/Great Britain Stamp Catalogue.pptx (editable PowerPoint slides)
	$(PY) -m stampcatalogue --pptx $(OPTS)

clean:
	rm -rf build
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
