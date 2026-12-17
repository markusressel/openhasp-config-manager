# Development

These pages are for working on openhasp-config-manager itself: the design documents of its larger parts, with what was
decided, why, and what was left for later. They were written while the code was built and name its modules and
classes. [AGENTS.md](https://github.com/markusressel/openhasp-config-manager/blob/main/AGENTS.md) in the repository
has the rules for the code, the commands for tests and linters, and the contracts of the parts of the GUI.

| Page | What it is about |
|---|---|
| [Parts and the include directive](include-directive.md) | `!include`, computed variables and the short object references `this` and `bY`. |
| [The config model API](config-model-api.md) | `openhasp_config_manager.model`: the config directory as an API for code-defined pages. |
| [Tabs and shared drafts](tabs-and-shared-drafts.md) | The tabs of the preview, and one draft of the files for all plates. |
| [The move to Qt Quick](qt-quick-migration.md) | The plan and the log of the move of the GUI from Qt Widgets to Qt Quick. |
| [Qt Quick, phase 1b](qt-quick-phase-1b.md) | The window shell and the owners of shared state in the Qt Quick GUI. |

To set up a development environment, see [From source](../getting-started/install.md#from-source).

## The documentation

This site is built with [Zensical](https://zensical.org) from `docs/` and `zensical.toml`:

- `just docs` builds it into `site/` like CI does, with `--strict`: a broken link or anchor fails the build.
- `just docs-serve` previews it on <http://localhost:8001> and reloads on changes.

Its colors come from the GUI: `docs/stylesheets/extra.css` says which token of the GUI each one is.
