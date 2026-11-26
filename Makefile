.PHONY: film validate keyframes shots narration music assemble smoke clean

PYTHON := .venv/bin/python

# Run the full pipeline end to end
film:
	$(PYTHON) start.py

smoke:
	$(PYTHON) smoke_test.py

validate:
	$(PYTHON) pipeline/validate.py

keyframes:
	$(PYTHON) pipeline/keyframes.py

shots:
	$(PYTHON) pipeline/shots.py

narration:
	$(PYTHON) pipeline/narration.py

music:
	$(PYTHON) pipeline/music.py

assemble:
	$(PYTHON) pipeline/assemble.py

clean:
	rm -rf outputs/keyframes outputs/shots outputs/narration outputs/music
	@echo "Cleaned generated outputs. runs.jsonl preserved."
