#!/usr/bin/env bash
set -e
python scripts/seed_db.py
cd backend && pytest tests/e2e -q
