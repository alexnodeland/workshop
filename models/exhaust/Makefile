# Exhaust parts: build them with FreeCAD and check them. Run from the repository's root (`make exhaust`, `make
# models`) or from here. build.py exits non-zero when a check fails; this also reads the report it writes, removed
# before each build, so a build that stops early can't pass on an old report. After a build, the website's summary
# of the checks (site/reports.json) is refreshed. `make slice` makes the Bambu Studio projects (Bambu Studio's
# command-line slicer).
FREECADCMD ?= /Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd
ROOT := ../..

.PHONY: help
help: ## List the targets
	@grep -E '^[a-z0-9-]+:.*##' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  %-11s %s\n", $$1, $$2}'

.PHONY: vent
vent: ## The window vent and its cuff coupon, and their checks
	rm -f out/report.json
	"$(FREECADCMD)" build.py
	python3 -I -c 'import json, sys; r = json.load(open("out/report.json")); bad = [c["check"] for c in r["checks"] if not c["ok"]]; sys.exit("failed: " + "; ".join(bad) if bad else 0)'
	python3 $(ROOT)/scripts/pin_step.py out
	python3 $(ROOT)/site/reports.py

.PHONY: slice
slice: ## The vent's and the coupon's Bambu Studio projects, with their times and grams (build them first)
	./slice.sh
	PART=coupon-cuff ./slice.sh
	PART=coupon-floors ./slice.sh

.PHONY: models
models: ## Every exhaust part, with its checks
	$(MAKE) --no-print-directory vent
	@echo "exhaust: every model built and checked"
