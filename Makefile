# Makefile for GenOutfit Project

# Define variables
APP_NAME = genoutfit_api
COMPOSE_PROJECT_NAME = genoutfit
DOCKER_PATH = docker
DOCKER_COMPOSE = docker/docker-compose-server.yml
DOCKER_COMPOSE_DEV = docker/genoutfit-api/docker-compose-dev.yml


.PHONY: $(help)
help: ## Show this help.
	@awk 'BEGIN {FS = ":.*?## "} /^[a-zA-Z_-]+:.*?## / {sub("\\\\n",sprintf("\n%22c"," "), $$2);printf "\033[36m%-20s\033[0m %s\n", $$1, $$2}' $(MAKEFILE_LIST)



# Install tools
.PHONY: install-miniconda
install-miniconda: ## Install Miniconda for the project
	@echo "Installing miniconda..."
	@wget https://repo.anaconda.com/miniconda/Miniconda3-latest-Linux-x86_64.sh
	@chmod +x Miniconda3-latest-Linux-x86_64.sh
	@echo "Installing Miniconda... Please follow the prompts.""
	@echo "Press Enter to continue then enter 'yes' to agree to the license."
	@echo "You can choose the default installation path or specify a custom one."
	@echo "Please entery yes to run the conda init."
	@bash Miniconda3-latest-Linux-x86_64.sh
	@rm -f Miniconda3-latest-Linux-x86_64.sh
	@source ~/.bashrc


# Development actions
.PHONY: dev-init
dev-init: ## Initializing the environment to run applications for development with docker containers
	@echo "Initializing the development environment..."
	@chmod +x ./scripts/*.sh
	@./scripts/dev-init.sh
	@echo "Development environment initialization process initiated by Makefile."


.PHONY: run-api
run-api: ## Start up the Stock REST API service by python code directly without docker cantainer
	@echo "make sure that you have activated the ./.venv virtual environmnent"
	@echo "if yue are not in the ./.venv virtual environmnent, pleasae run 'conda activate ./.venv' first."
	@uvicorn genoutfit_api.run:app --reload

.PHONY: dev-up
dev-up: ## Start the developing containers for try the application or verifying the docker container
	cd $(DOCKER_PATH)/genoutfit && docker compose -p $(COMPOSE_PROJECT_NAME) -f docker-compose-dev.yml up -d
	cd $(DOCKER_PATH)/genoutfit && docker compose -p $(COMPOSE_PROJECT_NAME) -f docker-compose-dev.yml logs -f --tail=500

# Restarting all docker containers for developing docker conatainers
.PHONY: dev-restart
dev-restart: ## Restart the dev containers and show the latest 500 logs
	cd $(DOCKER_PATH)/genoutfit && docker compose -p stock -f docker-compose-dev.yml restart
	cd $(DOCKER_PATH)/genoutfit && docker compose -p stock -f docker-compose-dev.yml logs -f --tail=500

.PHONY: dev-stop
dev-stop: ## Stop the developing docker containers
	cd $(DOCKER_PATH)/genoutfit && docker compose -p $(COMPOSE_PROJECT_NAME) -f docker-compose-dev.yml stop

.PHONY: dev-down
dev-down: ## Stop and remove the developing containers and related resources
	cd $(DOCKER_PATH)/genoutfit && docker compose -p $(COMPOSE_PROJECT_NAME) -f docker-compose-dev.yml down -v --remove-orphans


.PHONY: nginx-up
nginx-up: ## Start the nginx docker container
	cd $(DOCKER_PATH)/nginx && docker compose -p $(COMPOSE_PROJECT_NAME) -f docker-compose-dev.yml up -d
	cd $(DOCKER_PATH)/nginx && docker compose -p $(COMPOSE_PROJECT_NAME) -f docker-compose-dev.yml logs -f --tail=500

.PHONY: nginx-restart
nginx-restart: ## Restart the nginx docker container and show the latest 500 logs
	cd $(DOCKER_PATH)/nginx && docker compose -p $(COMPOSE_PROJECT_NAME) -f docker-compose-dev.yml restart
	cd $(DOCKER_PATH)/nginx && docker compose -p $(COMPOSE_PROJECT_NAME) -f docker-compose-dev.yml logs -f --tail=500

.PHONY: nginx-stop
nginx-stop: ## Stop the nginx docker container
	cd $(DOCKER_PATH)/nginx && docker compose -p $(COMPOSE_PROJECT_NAME) -f docker-compose-dev.yml stop	

.PHONY: nginx-down
nginx-down: ## Stop and remove the nginx docker container and related resources
	cd $(DOCKER_PATH)/nginx && docker compose -p $(COMPOSE_PROJECT_NAME) -f docker-compose-dev.yml down -v --remove-orphans

.PHONY: mongodb-up
mongodb-up: ## Start the mongodb docker container
	cd $(DOCKER_PATH)/mongodb && docker compose -p $(COMPOSE_PROJECT_NAME) -f docker-compose-dev.yml up -d
	cd $(DOCKER_PATH)/mongodb && docker compose -p $(COMPOSE_PROJECT_NAME) -f docker-compose-dev.yml logs -f --tail=500	

.PHONY: mongodb-restart
mongodb-restart: ## Restart the mongodb docker container and show the latest 500 logs
	cd $(DOCKER_PATH)/mongodb && docker compose -p $(COMPOSE_PROJECT_NAME) -f docker-compose-dev.yml restart
	cd $(DOCKER_PATH)/mongodb && docker compose -p $(COMPOSE_PROJECT_NAME) -f docker-compose-dev.yml logs -f --tail=500

.PHONY: mongodb-stop
mongodb-stop: ## Stop the mongodb docker container
	cd $(DOCKER_PATH)/mongodb && docker compose -p $(COMPOSE_PROJECT_NAME) -f docker-compose-dev.yml stop

.PHONY: mongodb-down
mongodb-down: ## Stop and remove the mongodb docker container and related resources
	cd $(DOCKER_PATH)/mongodb && docker compose -p $(COMPOSE_PROJECT_NAME) -f docker-compose-dev.yml down -v --remove-orphans

.PHONY: init-test
init-test: ## initial the test environment
	python -m pip install --upgrade plotly async_timeout pytest_asyncio pytest

.PHONY: unit-test-all
unit-test-all: ## Run all unit tests in the genoutfit_api directory
	@echo "Running all unit tests in genoutfit_api..."
	python -m pytest -v genoutfit_api/tests

.PHONY: test
test: ## run the test cases in the docker container
	@echo "Running tests in the Docker container..."
	docker-compose -f $(DOCKER_COMPOSE_DEV) run --rm $(APP_NAME) pytest


