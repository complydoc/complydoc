# complydoc — offline document audit.
# Everything runs through uv; nothing here needs a network at run time.

SHELL := /bin/bash
.DEFAULT_GOAL := help

UV      ?= uv
PYTHON  ?= $(UV) run
SRC     := src/complydoc
TESTS   := src/tests
DOCS    ?= src/tests/fixtures
OUT     ?= reports
SPACY_MODEL := https://github.com/explosion/spacy-models/releases/download/en_core_web_sm-3.8.0/en_core_web_sm-3.8.0-py3-none-any.whl

.PHONY: help
help: ## Show this help
	@grep -hE '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) \
		| awk 'BEGIN{FS=":.*?## "}{printf "  \033[1m%-16s\033[0m %s\n", $$1, $$2}'
	@echo
	@echo "  Variables: DOCS=<path to audit>  OUT=<report dir>  VOLUME=<docs/month>"

# ---------------------------------------------------------------- setup ----

.PHONY: install
install: ## Install the base dependencies
	$(UV) sync

.PHONY: install-dev
install-dev: ## Install base plus the dev group
	$(UV) sync --group dev

.PHONY: install-all
install-all: ## Install everything, including OCR and the local NER model
	$(UV) sync --extra ocr --extra ner --group dev --group spacy-model

.PHONY: tool
tool: ## Install (or update) complydoc on PATH, with OCR and name detection
# `uv tool install` copies the source as it stands, so a global complydoc does
# not follow the repository: re-run this after changing anything. --reinstall
# is needed as well as --force, or uv reuses the wheel it built for this version.
# Rebuilding the environment drops the spaCy model, so it is put back after.
	$(UV) tool install . --force --reinstall --with rapidocr-onnxruntime --with spacy
	$(UV) pip install --python "$$($(UV) tool dir)/complydoc/bin/python" $(SPACY_MODEL)
	@complydoc doctor

# ----------------------------------------------------------------- check ---

.PHONY: docs
docs: ## Serve the documentation site; restart it to pick up edits to docs/
	cd docs-site && npm install && npm run dev

.PHONY: docs-build
docs-build: ## Build the documentation site the way CI does
	cd docs-site && npm ci && npm run build

.PHONY: test
test: ## Run the test suite
	$(PYTHON) pytest

.PHONY: test-pipelines
test-pipelines: ## Run real LangChain and LlamaIndex pipelines under cd.observe
	uv sync --extra ocr --group dev --group integrations --group pipelines
	$(PYTHON) pytest -q src/tests/test_real_pipelines.py src/tests/test_observe.py src/tests/test_observe_libraries.py

.PHONY: browser-check
browser-check: viewer-bundle ## Check the built viewer in a real browser: no page hangs, nothing is covered
	uv sync --group dev --group integrations
	$(PYTHON) python viewer/scripts/browser_check.py

.PHONY: cov
cov: ## Run the tests with a coverage report
	$(PYTHON) pytest --cov=complydoc --cov-report=term-missing

.PHONY: lint
lint: ## Check formatting and lint rules
	$(PYTHON) ruff check $(SRC) $(TESTS) src/scripts
	$(PYTHON) ruff format --check $(SRC) $(TESTS) src/scripts

.PHONY: format
format: ## Apply formatting and autofixable lint rules
	$(PYTHON) ruff check --fix $(SRC) $(TESTS) src/scripts
	$(PYTHON) ruff format $(SRC) $(TESTS) src/scripts

.PHONY: types
types: ## Type check with mypy
	$(PYTHON) mypy $(SRC)

.PHONY: check
check: lint types test ## Everything CI would run

.PHONY: unslop
unslop: ## Flag attribution, sales copy and leftovers in what this branch adds
	$(PYTHON) python src/scripts/unslop.py

# ------------------------------------------------------------------ run ----

.PHONY: audit
audit: ## Audit DOCS (default: the test fixtures) into OUT
	$(PYTHON) complydoc audit $(DOCS) --ocr --out $(OUT) \
		$(if $(VOLUME),--monthly-volume $(VOLUME),)

.PHONY: sensitive
sensitive: ## Run only the sensitive data scan over DOCS
	$(PYTHON) complydoc sensitive $(DOCS) --ocr --out $(OUT)

.PHONY: doctor
doctor: ## Report what is installed and what is missing
	$(PYTHON) complydoc doctor

.PHONY: models
models: ## List the models available to price against
	$(PYTHON) complydoc models

.PHONY: bench-scale
bench-scale: ## Time an audit of N generated documents (default 1000) and print JSON
	@$(PYTHON) python examples/scale-benchmark/run.py --documents $(or $(N),1000) \
		$(if $(JOBS),--jobs $(JOBS),) $(if $(SEED),--seed $(SEED),)

# ---------------------------------------------------------------- assets ---

.PHONY: fixtures
fixtures: ## Rebuild the committed test fixtures
	$(PYTHON) python $(TESTS)/generate_fixtures.py

.PHONY: prices
prices: ## Refresh the vendored model price table from models.dev and litellm
	$(PYTHON) python src/scripts/build_price_table.py
	@echo "Review the diff. A wrong price is corrected in pricing.yaml."

.PHONY: diagrams
diagrams: ## Re-export the README architecture diagrams to SVG
	$(PYTHON) python src/scripts/build_diagram.py

# ----------------------------------------------------------------- misc ----

.PHONY: mcpb
mcpb: ## Pack the Claude Desktop extension into dist/
	$(PYTHON) python src/scripts/pack_mcpb.py dist

.PHONY: viewer-bundle
viewer-bundle: ## Build the React viewer into the package, for `complydoc ui`
	npm --prefix viewer ci
	VITE_SAMPLES=false npm --prefix viewer run build
	rm -rf src/complydoc/viewer/dist
	cp -r viewer/dist src/complydoc/viewer/dist

.PHONY: build
build: viewer-bundle ## Build the wheel and sdist, with the viewer in them
	$(UV) build

.PHONY: sbom
sbom: ## Write a CycloneDX bill of materials for a full install
	$(PYTHON) python src/scripts/build_sbom.py

.PHONY: dist
dist: build sbom ## Build everything a release ships, with checksums
	cd dist && sha256sum * > SHA256SUMS && cat SHA256SUMS

.PHONY: release-check
release-check: ## Confirm the version, the changelog and the tree agree before tagging
	@version=$$($(PYTHON) python -c "import complydoc; print(complydoc.__version__)"); \
	$(PYTHON) python src/scripts/bump_version.py --check || exit 1; \
	grep -q "^## \[$$version\]" CHANGELOG.md \
		|| { echo "CHANGELOG.md has no entry for $$version"; exit 1; }; \
	test -z "$$(git status --porcelain)" || { echo "the working tree is dirty"; exit 1; }; \
	echo "ready to tag: git tag -a v$$version -m 'complydoc v$$version' && git push origin v$$version"

.PHONY: clean
clean: ## Remove caches, build output and generated reports
	rm -rf $(OUT) dist build .pytest_cache .mypy_cache .ruff_cache .coverage htmlcov
	find . -name '__pycache__' -type d -prune -exec rm -rf {} + 2>/dev/null || true

.PHONY: sample
sample: ## Refresh the sample documents the demo audits, from the fixtures
	$(PYTHON) python $(TESTS)/generate_fixtures.py
	cp $(TESTS)/fixtures/acroform.pdf            src/complydoc/sample/supplier-onboarding.pdf
	cp $(TESTS)/fixtures/sensitive_sample.pdf    src/complydoc/sample/employee-record.pdf
	cp $(TESTS)/fixtures/two_column.pdf          src/complydoc/sample/terms-and-conditions.pdf
	cp $(TESTS)/fixtures/merged_header_table.pdf src/complydoc/sample/financial-summary.pdf
	cp $(TESTS)/fixtures/scanned_page.pdf        src/complydoc/sample/invoice-scan.pdf
	cp $(TESTS)/fixtures/sample.docx             src/complydoc/sample/supplier-list.docx
	cp $(TESTS)/fixtures/hidden_instructions.pdf src/complydoc/sample/vendor-assessment.pdf
	cp $(TESTS)/fixtures/supplier_contract_pt.pdf src/complydoc/sample/supplier-contract-pt.pdf
	cp $(TESTS)/fixtures/invoice_de.pdf          src/complydoc/sample/invoice-de.pdf
	cp $(TESTS)/fixtures/injection_fr.pdf        src/complydoc/sample/vendor-assessment-fr.pdf
	@echo "Only documents belong in that folder: anything else is reported as skipped."
