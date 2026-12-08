PYTHON ?= python3

.PHONY: help start stop restart status refresh serve guide check clean

help:
	@echo "OpenCode Model Dashboard"
	@echo ""
	@echo "  make start     Start the dashboard in the background"
	@echo "  make stop      Stop it"
	@echo "  make restart   Restart it"
	@echo "  make status    Show PID and /health JSON"
	@echo "  make refresh   Rebuild dashboard.html once (no server)"
	@echo "  make guide     Regenerate the PDF guide (needs Chrome/Chromium/Edge)"
	@echo "  make serve     Run the server in the foreground"
	@echo "  make check     Byte-compile Python and run repo sanity checks"
	@echo "  make clean     Remove Python bytecode caches"
	@echo ""
	@echo "Windows: use serve.bat / refresh.bat / guide.bat or 'py run.py <action>'."

start:
	$(PYTHON) run.py start

stop:
	$(PYTHON) run.py stop

restart:
	$(PYTHON) run.py restart

status:
	$(PYTHON) run.py status

refresh:
	$(PYTHON) run.py refresh

guide:
	$(PYTHON) make_pdf.py

serve:
	$(PYTHON) run.py serve

check:
	$(PYTHON) -m py_compile build.py serve.py run.py make_pdf.py
	$(PYTHON) scripts/check.py

clean:
	$(PYTHON) -c "import shutil, pathlib; [shutil.rmtree(p, ignore_errors=True) for p in pathlib.Path('.').rglob('__pycache__')]"
