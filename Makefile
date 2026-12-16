# Convenience commands for the twelve-tone converter.
# Usage examples:
#   make setup                       # venv + deps + soundfont
#   make convert IN=song.mid         # -> out/song_12tone.{mid,mp3,txt}
#   make convert IN=song.mid ARGS='--strict --row "0 11 7 8 3 1 2 10 6 5 4 9"'
#   make play IN=song.mid            # play the rendered mp3
#   make batch DIR=~/Desktop         # convert every .mid in a folder

PY      := .venv/bin/python
OUT     ?= out
IN      ?= samples/sample.mid
ARGS    ?=
DIR     ?= samples
STEM     = $(basename $(notdir $(IN)))
RESULT   = $(OUT)/$(STEM)_12tone

.DEFAULT_GOAL := help
.PHONY: help setup venv soundfont sample convert midi verify report play play-original batch demo test clean distclean

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*## ' $(MAKEFILE_LIST) | awk 'BEGIN{FS=":.*## "}{printf "  \033[36m%-14s\033[0m %s\n", $$1, $$2}'
	@echo "\n  Variables: IN=<file.mid> OUT=$(OUT) ARGS='<extra flags>' DIR=<folder for batch>"

setup: venv soundfont ## Create venv, install deps, download soundfont

venv: $(PY) ## Create .venv and install requirements
$(PY): requirements.txt
	python3 -m venv .venv
	.venv/bin/pip install -q -r requirements.txt
	@touch $(PY)

soundfont: ## Download the GeneralUser GS soundfont
	@bash scripts/fetch_soundfont.sh

sample: $(PY) ## Generate the 4-part test piece (samples/sample.mid)
	$(PY) scripts/make_sample.py samples/sample.mid

convert: $(PY) ## Convert IN to MIDI + MP3 + report in OUT
	$(PY) twelvetone.py "$(IN)" -o "$(OUT)" $(ARGS)

midi: $(PY) ## Convert IN without rendering an MP3
	$(PY) twelvetone.py "$(IN)" -o "$(OUT)" --no-mp3 $(ARGS)

verify: $(PY) ## Re-check the converted IN against its row
	$(PY) twelvetone.py verify "$(RESULT).mid"

report: ## Print the analysis report for IN
	@cat "$(RESULT).txt"

play: ## Play the converted MP3 for IN
	afplay "$(RESULT).mp3"

play-original: ## Render & play the unconverted IN for comparison
	@mkdir -p "$(OUT)"
	fluidsynth -ni -q -g 0.6 -r 44100 -F "$(OUT)/$(STEM)_original.wav" soundfonts/GeneralUser-GS.sf2 "$(IN)"
	afplay "$(OUT)/$(STEM)_original.wav"

batch: $(PY) ## Convert every .mid/.midi in DIR
	@find "$(DIR)" -maxdepth 1 -type f \( -iname '*.mid' -o -iname '*.midi' \) ! -name '*_12tone.mid' -print0 | \
		while IFS= read -r -d '' f; do echo "== $$f"; $(PY) twelvetone.py "$$f" -o "$(OUT)" $(ARGS) || echo "   (failed: $$f)"; done

demo: sample ## Generate the sample, convert it, and play it
	$(MAKE) convert IN=samples/sample.mid
	$(MAKE) play IN=samples/sample.mid

test: $(PY) ## Run the test suite
	$(PY) -m pytest -q tests

clean: ## Remove generated outputs and caches
	rm -rf "$(OUT)" .pytest_cache
	find . -name __pycache__ -type d -prune -exec rm -rf {} +

distclean: clean ## Also remove the venv and soundfont
	rm -rf .venv soundfonts/GeneralUser-GS.sf2
