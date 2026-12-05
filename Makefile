PY ?= python3
export PYTHONPATH := src
.PHONY: run test bench docker
run: test            ## one command: tests + pricing demo + benchmark (~1 min)
	$(PY) -m bondengine.cli all -n 5000
test:
	$(PY) -m unittest discover -s tests
bench:
	$(PY) -m bondengine.cli bench -n 50000
docker:
	docker build -t yubi-bond . && docker run --rm yubi-bond
