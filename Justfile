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

# build the documentation site into site/ like CI: a broken link or anchor fails (see zensical.toml)
docs:
    uvx zensical build --clean --strict
    python3 scripts/check-terms.py site

# preview the documentation site with live reload
docs-serve port="8001":
    uvx zensical serve --dev-addr localhost:{{port}}

# build the Docker image
docker-latest:
    docker build . --file Dockerfile --tag ghcr.io/markusressel/openhasp-config-manager:latest

# build the AUR packages (see RELEASING.md) from HEAD into a temporary directory; pacman installs the missing
# dependencies (it asks)
aur-build:
    packaging/aur/build-local.sh "" --syncdeps

# check that the packages the AUR packages take from PyPI are those of uv.lock
aur-check-pins:
    python3 packaging/aur/check-pins.py

# publish the AUR packages of a release tag, e.g. `just aur-publish 0.11.0` (asks before it pushes)
aur-publish VERSION:
    releasekit aur publish {{VERSION}}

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
