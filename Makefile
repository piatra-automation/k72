.PHONY: install regen regen-cache clean clean-cache help

help:
	@echo "Available targets:"
	@echo "  install      - Install dependencies via Poetry"
	@echo "  regen        - Pull Google Sheets data and regenerate HTML site"
	@echo "  regen-cache  - Regenerate HTML site using cached data (faster)"
	@echo "  clean        - Remove generated files"
	@echo "  clean-cache  - Remove cached Google Sheets data"
	@echo "  help         - Show this help message"

install:
	poetry install

regen:
	@echo "Regenerating site from Google Sheets..."
	poetry run python generate.py

regen-cache:
	@echo "Regenerating site from cache..."
	poetry run python generate.py --cache

clean:
	rm -rf docs/*.html
	rm -rf __pycache__
	find . -type d -name "*.egg-info" -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete

clean-cache:
	@echo "Removing cache..."
	rm -rf cache/
