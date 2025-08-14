# Makefile for GenOutfit Project

# Define variables
APP_NAME = genoutfit_api
COMPOSE_PROJECT_NAME = genoutfit
DOCKER_PATH = docker
DOCKER_COMPOSE = docker/docker-compose-server.yml
DOCKER_COMPOSE_DEV = docker/genoutfit-api/docker-compose-dev.yml
DOCKERFILE=genoutfit_api/target/Dockerfile
DOCKER_CONTEXT=genoutfit_api
COMPOSE_FILE=$(DOCKER_PATH)/$(DOCKER_CONTEXT)/docker-compose-dev.yml
IMAGE_NAME_API=genoutfit-api


.PHONY: $(help)
help: ## Show this help.
	@awk 'BEGIN {FS = ":.*?## "} /^[a-zA-Z_-]+:.*?## / {sub("\\\\n",sprintf("\n%22c"," "), $$2);printf "\033[36m%-20s\033[0m %s\n", $$1, $$2}' $(MAKEFILE_LIST)



# Install tools
.PHONY: install-miniconda
install-miniconda: ## Install Miniconda for the project
	@echo "Installing miniconda..."
	@wget https://repo.anaconda.com/miniconda/Miniconda3-latest-Linux-x86_64.sh
	@chmod +x Miniconda3-latest-Linux-x86_64.sh
	@echo "Installing Miniconda... Please follow the prompts."
	@echo "Press Enter to continue then enter 'yes' to agree to the license."
	@echo "You can choose the default installation path or specify a custom one."
	@echo "Please entery yes to run the conda init."
	bash Miniconda3-latest-Linux-x86_64.sh
	rm -f Miniconda3-latest-Linux-x86_64.sh
	source ~/.bashrc


# Development actions
.PHONY: dev-init
dev-init: ## Initializing the environment to run applications for development with docker containers
	@echo "Initializing the development environment..."
	@chmod +x scripts/*.sh
	@./scripts/dev-init.sh
	@echo "Development environment initialization process initiated by Makefile."
	@echo "Preparing the folders for this project..."
	@mkdir -p uploads/outfits
	@chmod 777 uploads
	@chmod 777 uploads/outfits
	@mkdir -p logs
	@chmod 777 logs
	@mkdir -p mongodb_data
	@chmod 777 mongodb_data
	@mkdir -p elasticsearch_data
	@chmod 777 elasticsearch_data


.PHONY: run-api
run-api: ## Run the FastAPI application locally for development
	@echo "make sure that you have activated the ./.venv virtual environmnent"
	@echo "if yue are not in the ./.venv virtual environmnent, pleasae run 'conda activate ./.venv' first."
	@uvicorn run:app --reload --app-dir genoutfit_api --host localhost --port 8080 --workers 1 --log-level info



.PHONY: dev-up
dev-up: ## Start all services for development using Docker Compose
	cd $(DOCKER_PATH)/genoutfit-api && docker compose -p $(COMPOSE_PROJECT_NAME) -f docker-compose-dev.yml up -d
	cd $(DOCKER_PATH)/genoutfit-api && docker compose -p $(COMPOSE_PROJECT_NAME) -f docker-compose-dev.yml logs -f --tail=500

.PHONY: dev-restart
dev-restart: ## Restart the dev containers and show the latest 500 logs
	cd $(DOCKER_PATH)/genoutfit-api && docker compose -p stock -f docker-compose-dev.yml restart
	cd $(DOCKER_PATH)/genoutfit-api && docker compose -p stock -f docker-compose-dev.yml logs -f --tail=500

.PHONY: dev-stop
dev-stop: ## Stop the developing docker containers
	cd $(DOCKER_PATH)/genoutfit-api && docker compose -p $(COMPOSE_PROJECT_NAME) -f docker-compose-dev.yml stop

.PHONY: dev-down
dev-down: ## Stop and remove the developing containers and related resources
	cd $(DOCKER_PATH)/genoutfit-api && docker compose -p $(COMPOSE_PROJECT_NAME) -f docker-compose-dev.yml down -v --remove-orphans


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


.PHONY: elasticsearch-up
elasticsearch-up: ## Start the mongodb docker container
	cd $(DOCKER_PATH)/elasticsearch && docker compose -p $(COMPOSE_PROJECT_NAME) -f docker-compose-dev.yml up -d
	cd $(DOCKER_PATH)/elasticsearch && docker compose -p $(COMPOSE_PROJECT_NAME) -f docker-compose-dev.yml logs -f --tail=500	

.PHONY: mongodb-restart
elasticsearch-restart: ## Restart the mongodb docker container and show the latest 500 logs
	cd $(DOCKER_PATH)/elasticsearch && docker compose -p $(COMPOSE_PROJECT_NAME) -f docker-compose-dev.yml restart
	cd $(DOCKER_PATH)/elasticsearch && docker compose -p $(COMPOSE_PROJECT_NAME) -f docker-compose-dev.yml logs -f --tail=500

.PHONY: mongodb-stop
elasticsearch-stop: ## Stop the mongodb docker container
	cd $(DOCKER_PATH)/elasticsearch && docker compose -p $(COMPOSE_PROJECT_NAME) -f docker-compose-dev.yml stop

.PHONY: mongodb-down
elasticsearch-down: ## Stop and remove the mongodb docker container and related resources
	cd $(DOCKER_PATH)/elasticsearch && docker compose -p $(COMPOSE_PROJECT_NAME) -f docker-compose-dev.yml down -v --remove-orphans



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

# Docker image managementation for deploymennt
.PHONY: build-api
build-api: ## Build the stock-api docker image
	@echo "Building the stock-api docker image..."
	@echo "Make sure that you have activated the ./.venv virtual environmnent"
	@echo "if you are not in the ./.venv virtual environmnent, please activate ./.venv first."
	@echo "Building the stock-api docker image with the Dockerfile at $(DOCKERFILE)"
	@echo "Building the stock-api docker image with the context at $(DOCKER_CONTEXT)"
	@echo "Building the stock-api docker image with the image name $(IMAGE_NAME_API)"
	docker build -t $(IMAGE_NAME_API) -f $(DOCKERFILE) $(DOCKER_CONTEXT)

.PHONY: remove-images
remove-images: ## Remove the stock-api docker image
	docker rmi $(IMAGE_NAME_API) || true

#Deployment actions
DEPLOY_PATH = deployment

.PHONY: build-deployment
build-deployment: ## Prepare all files for deploying SIT server
#mkdir -p $(DEPLOY_PATH)/$(DOCKER_PATH)
	cp Makefile-server $(DEPLOY_PATH)/Makefile
	cp .env_dev $(DEPLOY_PATH)/$(DOCKER_PATH)/.env
	cp $(DOCKER_PATH)/docker-compose-server.yml $(DEPLOY_PATH)/$(DOCKER_PATH)/
	docker save -o $(DEPLOY_PATH)/$(IMAGE_NAME_API).tar $(IMAGE_NAME_API)
	@echo "deployment files are at $(DEPLOY_PATH)"

# deploy files to Server
UAT_SERVER = 192.168.3.104
UAT_ACCOUNT = allen
UAT_PATH = /home/allen/genoutfit

.PHONY: deploy-server
deploy-server: ## Copy all files to server for deployment
	@echo "Deploying to UAT server..."
	rsync -avz $(DEPLOY_PATH)/ $(UAT_ACCOUNT)@$(UAT_SERVER):$(UAT_PATH)/

.PHONY: debug
debug: ## debug
#	python -m pytest -s genoutfit_api/tests/app/test_clothe_image.py::test_parse_single_image
#	python -m pytest -s genoutfit_api/tests/app/test_clothe_image.py::test_upload_clothe_image_success
#	python -m pytest -s genoutfit_api/tests/app/test_clothe_image.py
#	python -m pytest -s -k analyze_user_request genoutfit_api/tests/app/test_recommendation.py
#	python -m pytest -s -k get_weather_forecast genoutfit_api/tests/utilities/test_weather_forecast.py
#	python -m pytest -s -k get_daily_lucky_color genoutfit_api/tests/app/test_recommendation.py
#	python -m pytest -s genoutfit_api/tests/app/test_recommendation.py::test_get_daily_lucky_color
	python -m pytest -s genoutfit_api/tests/utilities/test_try_on.py::TestVirtualTryOn::test_execute_integration