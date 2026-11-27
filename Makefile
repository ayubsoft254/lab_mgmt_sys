# ==============================================================================
# Lab Management System - deployment helpers
#
# Usage on the server:   make deploy      (pull + backup + restart + static + checks)
#                        make help        (list all commands)
#
# Code is bind-mounted into the containers (./:/app), so a normal update only
# needs a pull + restart. Rebuild images only when requirements.txt or the
# Dockerfile change:     make rebuild
# ==============================================================================

COMPOSE   ?= docker compose
BRANCH    ?= main
WEB       ?= web
WEB_CTR   ?= lab_mgmt_web
SITE_URL  ?= https://ictlabs.ttu.ac.ke
LOCAL_URL ?= http://127.0.0.1:7557
BACKUPS   ?= backups
APP_SERVICES = web celery_worker celery_beat

.DEFAULT_GOAL := help
.PHONY: help deploy pull backup restart wait migrate static check-static check-dns \
        rebuild build-hostnet up down ps logs logs-celery shell dbshell createsuperuser

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[32m%-16s\033[0m %s\n", $$1, $$2}'

# ------------------------------------------------------------------------------
# Everyday update
# ------------------------------------------------------------------------------

deploy: pull backup restart wait static check-static ## Full update: pull, back up DB, restart, sync static, verify
	@echo ""
	@echo "Deploy finished: $$(git log -1 --format='%h %s')"

pull: ## Fast-forward the code to origin/$(BRANCH)
	git fetch origin $(BRANCH)
	git pull --ff-only origin $(BRANCH)

backup: ## Dump the PostgreSQL database to ./backups (gzipped)
	@mkdir -p $(BACKUPS)
	@file=$(BACKUPS)/db_$$(date +%Y%m%d_%H%M%S).sql.gz; \
	$(COMPOSE) exec -T db sh -c 'pg_dump -U "$$POSTGRES_USER" "$$POSTGRES_DB"' | gzip > $$file && \
	echo "Database backed up to $$file"

restart: ## Apply docker-compose.yml/.env changes and restart the app (runs migrate + collectstatic)
	@# "up -d" recreates containers whose config/env changed; "restart" reloads code in the rest.
	$(COMPOSE) up -d --no-build $(APP_SERVICES)
	$(COMPOSE) restart $(APP_SERVICES)

wait: ## Wait until the web app answers (up to ~2 minutes)
	@printf "Waiting for the web app"; \
	for i in $$(seq 1 60); do \
		code=$$(curl -s -o /dev/null -w '%{http_code}' $(LOCAL_URL)/ || true); \
		case "$$code" in 2*|3*) echo " - up (HTTP $$code)"; exit 0;; esac; \
		printf "."; sleep 2; \
	done; \
	echo ""; echo "Web app did not come up. Recent logs:"; $(COMPOSE) logs --tail=50 $(WEB); exit 1

migrate: ## Apply database migrations
	$(COMPOSE) exec -T $(WEB) python manage.py migrate --noinput

static: ## Collect static files and copy them to ./staticfiles, which nginx serves
	$(COMPOSE) exec -T $(WEB) python manage.py collectstatic --noinput
	@# Inside the container /app/staticfiles is a named volume, not the host
	@# folder nginx reads from, so copy the collected files out to the host.
	@# The copy runs as root in a throwaway container (same image, same volumes
	@# as the web container) so root-owned files in ./staticfiles don't block it.
	@mkdir -p staticfiles
	docker run --rm --volumes-from $(WEB_CTR) -v "$(CURDIR)/staticfiles:/host_static" \
		$$(docker inspect -f '{{.Config.Image}}' $(WEB_CTR)) \
		sh -c 'cp -a /app/staticfiles/. /host_static/ && chmod -R a+rX /host_static'
	@echo "Static files synced to ./staticfiles"

# ------------------------------------------------------------------------------
# Checks
# ------------------------------------------------------------------------------

check-static: ## Confirm the new CSS/JS are served by nginx
	@for f in css/booking_forms.css js/booking_forms.js css/auth_forms.css; do \
		code=$$(curl -s -o /dev/null -w '%{http_code}' $(SITE_URL)/static/$$f || true); \
		if [ "$$code" = "200" ]; then echo "  OK   /static/$$f"; \
		else echo "  FAIL /static/$$f (HTTP $$code)"; fail=1; fi; \
	done; [ -z "$$fail" ]

check-dns: ## Check the containers can resolve hosts (needed for SMTP email)
	@$(COMPOSE) exec -T $(WEB) python -c "import socket; [print('  OK  ', h, socket.gethostbyname(h)) for h in ('smtp.gmail.com', 'deb.debian.org')]" \
		|| (echo "  FAIL: containers cannot resolve DNS - emails will not send. Fix DNS in /etc/docker/daemon.json."; exit 1)

# ------------------------------------------------------------------------------
# Images (only when requirements.txt / Dockerfile change)
# ------------------------------------------------------------------------------

rebuild: ## Rebuild images and recreate containers
	$(COMPOSE) build
	$(COMPOSE) up -d
	@$(MAKE) --no-print-directory wait static

build-hostnet: ## Rebuild using the host network (workaround when the build can't resolve DNS)
	docker build --network=host -t lab_mgmt_sys-web .
	docker tag lab_mgmt_sys-web lab_mgmt_sys-celery_worker
	docker tag lab_mgmt_sys-web lab_mgmt_sys-celery_beat
	$(COMPOSE) up -d
	@$(MAKE) --no-print-directory wait static

# ------------------------------------------------------------------------------
# Operations
# ------------------------------------------------------------------------------

up: ## Start all services
	$(COMPOSE) up -d

down: ## Stop all services
	$(COMPOSE) down

ps: ## Show container status
	$(COMPOSE) ps

logs: ## Follow web logs
	$(COMPOSE) logs -f --tail=100 $(WEB)

logs-celery: ## Follow celery worker + beat logs
	$(COMPOSE) logs -f --tail=100 celery_worker celery_beat

shell: ## Django shell
	$(COMPOSE) exec $(WEB) python manage.py shell

dbshell: ## PostgreSQL shell
	$(COMPOSE) exec db sh -c 'psql -U "$$POSTGRES_USER" "$$POSTGRES_DB"'

createsuperuser: ## Create a Django superuser
	$(COMPOSE) exec $(WEB) python manage.py createsuperuser
