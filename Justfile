default:
    @just --list

# install the project with the GUI and the dev tools into .venv (uv installs the Python of .python-version, with Tk)
setup:
    uv sync --extra gui

# format the code
format:
    uv run ruff format .

# check style and fix what can be fixed (CI runs `ruff check .`)
lint:
    uv run ruff check . --fix

# run the tests: template_rendering.py is the one place that renders templates, nearly all of it is tested
test *ARGS:
    cd tests && uv run pytest --cov=openhasp_config_manager.processing.template_rendering --cov-branch --cov-report=term-missing --cov-fail-under=90 {{ARGS}}

# the tests of the haad integration (tests/haad) need haad and Python 3.14: they run in haad's environment
test-haad:
    PYTHONPATH=../haad uv run --project ../haad pytest tests/haad --cov=openhasp_config_manager/haad --cov-branch --cov-report=term-missing --cov-fail-under=90

# build the Docker image
docker-latest:
    docker build . --file Dockerfile --tag ghcr.io/markusressel/openhasp-config-manager:latest

# install the released version from PyPI with venv-install
install-release:
    rm -rf /tmp/venv-install
    git clone https://github.com/markusressel/venv-install /tmp/venv-install
    cd /tmp/venv-install && ./install.sh
    venv-install 'openhasp-config-manager[gui]' openhasp-config-manager
    openhasp-config-manager -h

# remove the installed release
uninstall-release:
    venv-uninstall openhasp-config-manager openhasp-config-manager
