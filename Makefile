dev:
	@echo "Run backend:  cd backend && uvicorn app.main:app --reload"
	@echo "Run frontend: cd frontend && npm run dev"

test:
	cd backend && pytest -q

seed:
	python scripts/seed_db.py
