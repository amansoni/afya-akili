.PHONY: help up down logs seed-cht test-ussd test-privacy sync-dhis2 clean restart

help:
	@echo "AfyaAkili Community Mental Health Platform"
	@echo ""
	@echo "Usage: make [target]"
	@echo ""
	@echo "Targets:"
	@echo "  up              Start all services (docker-compose up -d)"
	@echo "  down            Stop all services (docker-compose down)"
	@echo "  restart         Restart all services"
	@echo "  logs            Follow logs from all services"
	@echo "  logs-ussd       Follow USSD Gateway logs"
	@echo "  logs-bridge     Follow Clinical Bridge logs"
	@echo "  logs-dhis2      Follow DHIS2 Adapter logs"
	@echo "  seed-cht        Initialize CHT with sample contacts and forms"
	@echo "  test-ussd       Run USSD flow pytest suite"
	@echo "  test-privacy    Run privacy filter pytest suite"
	@echo "  sync-dhis2      Trigger manual DHIS2 sync"
	@echo "  clean           Remove volumes and reset database"
	@echo "  status          Show service health status"

up:
	docker-compose up -d
	@echo "AfyaAkili services starting..."
	@sleep 10
	@docker-compose ps

down:
	docker-compose down

restart:
	docker-compose restart

logs:
	docker-compose logs -f

logs-ussd:
	docker-compose logs -f ussd-gateway

logs-bridge:
	docker-compose logs -f clinical-bridge

logs-dhis2:
	docker-compose logs -f dhis2-adapter

status:
	docker-compose ps
	@echo ""
	@echo "Service Health Checks:"
	@curl -s http://localhost:5984/_up && echo "✓ CouchDB healthy" || echo "✗ CouchDB down"
	@curl -s http://localhost:5432 >/dev/null 2>&1 && echo "✓ PostgreSQL healthy" || echo "✗ PostgreSQL down"
	@curl -s http://localhost:6379 >/dev/null 2>&1 && echo "✓ Redis healthy" || echo "✗ Redis down"
	@curl -s http://localhost:5672 >/dev/null 2>&1 && echo "✓ RabbitMQ healthy" || echo "✗ RabbitMQ down"
	@curl -s http://localhost:8080 >/dev/null 2>&1 && echo "✓ Keycloak healthy" || echo "✗ Keycloak down"
	@curl -s http://localhost:8001/health && echo "" || echo "✗ USSD Gateway down"

seed-cht:
	docker-compose exec -T ussd-gateway python -c "from app.seed_data import seed_contacts; seed_contacts()" || \
	docker-compose exec ussd-gateway bash -c "cd /app && python scripts/seed_cht.py"
	@echo "CHT seeding completed"

test-ussd:
	docker-compose exec -T ussd-gateway pytest tests/test_ussd_flow.py -v --tb=short

test-privacy:
	docker-compose exec -T ussd-gateway pytest tests/test_privacy_filter.py -v --tb=short

sync-dhis2:
	docker-compose exec -T dhis2-adapter python -c "from app.etl import trigger_sync; trigger_sync()"
	@echo "DHIS2 sync triggered"

clean:
	docker-compose down -v
	@echo "All volumes removed. Run 'make up' to restart fresh."

.DEFAULT_GOAL := help
