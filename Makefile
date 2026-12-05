
setup:
	pyenv install 3.13
	pyenv local 3.13
	poetry install

format:
	poetry run ruff format .

lint:
	# --fix automatically fixes lint violations (like unused imports)
	# --unsafe-fixes allows ruff to fix things that might change code behavior
	poetry run ruff check . --fix

# template_rendering.py is the one place that renders templates: nearly all of it is tested
test:
	cd tests && poetry run pytest --cov=openhasp_config_manager.processing.template_rendering --cov-branch --cov-report=term-missing --cov-fail-under=90

# the tests of the haad integration (tests/haad) need haad and Python 3.14: they run in haad's environment
test-haad:
	PYTHONPATH=../haad uv run --project ../haad pytest tests/haad --cov=openhasp_config_manager/haad --cov-branch --cov-report=term-missing --cov-fail-under=90

docker-latest:
	docker build . --file Dockerfile --tag ghcr.io/markusressel/openhasp-config-manager:latest

# the AUR packages (see RELEASING.md): build them from HEAD into a temporary directory, the missing dependencies
# installed with pacman (it asks); check that the packages from PyPI are those of poetry.lock; publish them for a
# release tag, e.g. `make aur-publish VERSION=0.11.0` (asks before it pushes)
aur-build:
	packaging/aur/build-local.sh "" --syncdeps

aur-check-pins:
	python3 packaging/aur/check-pins.py

aur-publish:
	packaging/aur/publish.sh $(VERSION)

install-release:
	rm -rf /tmp/venv-install
	git clone https://github.com/markusressel/venv-install /tmp/venv-install
	cd /tmp/venv-install && ./install.sh
	venv-install 'openhasp-config-manager[gui]' openhasp-config-manager
	openhasp-config-manager -h

uninstall-release:
	venv-uninstall openhasp-config-manager openhasp-config-manager

