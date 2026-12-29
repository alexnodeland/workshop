# Golf tees: build them with FreeCAD and check them. Run from the repository's root (`make golf`, `make models`) or
# from here. build.py exits non-zero when a check fails; this also reads the report it writes, removed before each
# build, so a build that stops early can't pass on an old report. `make slice` makes the Bambu Studio projects
# (Bambu Studio's command-line slicer). The website's summary of the checks (site/reports.json) is refreshed after
# each build. MARK=<file> builds and slices with that mark, into out/<its id>/.
FREECADCMD ?= /Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd
ROOT := ../..
REPORT = $(if $(MARK),out/$(shell python3 -I -c 'import json, sys; print(json.load(open(sys.argv[1]))["id"])' "$(MARK)")/report.json,out/report.json)

.PHONY: help
help: ## List the targets
	@grep -E '^[a-z0-9-]+:.*##' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  %-11s %s\n", $$1, $$2}'

.PHONY: tees
tees: ## The tees, their head coupons, the case and its coupon, and their checks
	rm -f $(REPORT)
	"$(FREECADCMD)" build.py
	python3 -I -c 'import json, sys; r = json.load(open(sys.argv[1])); bad = [c["check"] for c in r["checks"] if not c["ok"]]; sys.exit("failed: " + "; ".join(bad) if bad else 0)' $(REPORT)
	python3 $(ROOT)/scripts/pin_step.py $(dir $(REPORT))
	python3 $(ROOT)/site/reports.py

.PHONY: slice
slice: ## The plates' Bambu Studio projects, with their times and grams (build first)
	./slice.sh
	PLATE=set ./slice.sh
	PLATE=tees ./slice.sh
	PLATE=case ./slice.sh

.PHONY: models
models: ## Every golf part, with its checks
	$(MAKE) --no-print-directory tees
	@echo "golf: every model built and checked"
