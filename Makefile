.PHONY: install api dashboard test docker-up docker-down
install:
	pip install -r requirements.txt
api:
	uvicorn app.main:app --reload
dashboard:
	streamlit run app/dashboard.py
test:
	pytest -q
docker-up:
	docker compose up --build
docker-down:
	docker compose down
