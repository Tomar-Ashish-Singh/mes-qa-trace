.PHONY: test demo train benchmark api docker lint
test:
	python3 -m unittest discover -s tests -v
demo:
	python3 src/mes_qa_trace.py run
train:
	python3 ml/train.py --device auto --n 6000 --out models
benchmark:
	python3 benchmarks/run_benchmark.py
api:
	python3 api/server.py
docker:
	docker compose up --build
lint:
	python3 -m py_compile src/mes_qa_trace.py ml/dataset.py ml/model.py ml/train.py api/server.py benchmarks/run_benchmark.py
