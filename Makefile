.PHONY: download seeds dbt export test api dashboard all

download:
	PYTHONPATH=src python3 -m petrotrace.pipeline --download

seeds:
	PYTHONPATH=src python3 -m petrotrace.pipeline

dbt:
	dbt build --profiles-dir . --project-dir .

export:
	PYTHONPATH=src python3 -m petrotrace.export

test:
	PYTHONPATH=src:. python3 -m pytest -q

api:
	uvicorn api.main:app --host 127.0.0.1 --port 8000

dashboard:
	python3 -m http.server 8080 --directory dashboard

all: download seeds dbt export test
