# Repository Usage Guide

This guide provides step-by-step instructions for maintaining, running, and operating the automated CI/CD repacking pipeline for Arch Linux compositors.

## 1. Architecture and Current Pipeline Scope

The repository coordinates declarative compositor definitions, Python CLI utilities, and GitHub Actions workflows running inside an `archlinux:latest` container environment.

### Core Modules and Directories

* **Compositor Source Definitions (`sources/<compositor>/`):** Per-compositor folders containing `metadata.json` and optional `assets/` and `config/` subdirectories.
* **Repack CLI (`packers/repack.py` & `packers/core/repacker.py`):** Resolves dependencies, extracts and transforms upstream packages, generates package metadata (`.PKGINFO`, `.MTREE`), and invokes `makepkg` for single compositors or bulk runs (`--all`).
* **Release CLI (`packers/release.py` & `packers/core/release.py`):** Inspects cached/manifest versions, checks whether a release already exists on GitHub (`check`), generates SHA-256 checksums, and creates or replaces GitHub releases (`publish`) using `gh`.
* **Notification CLI (`packers/notify.py` & `packers/core/notifier.py`):** Formats status summaries and sends HTML messages to Telegram via `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_MAPS`.
* **GitHub Actions Workflows (`.github/workflows/`):** Executes build, release, and notification steps inside `archlinux:latest` containers.

### Build Support and Revert Status

* **Active Scope:** Repacking targets official repository packages (`upstream_package`) with metadata-driven transformations (`binary_renames`, `service_renames`, `asset_mappings`, and `config_mappings`).
* **Removed via `git revert`:** AUR package support and custom `datum/PKGBUILD` entry points were removed during a `git revert` and are no longer part of the active pipeline.

## 2. Directory Layout and Metadata Schema

### Compositor Directory Layout

```text
sources/
└── <compositor>/
    ├── metadata.json
    ├── assets/          # Optional custom files placed via asset_mappings
    └── config/          # Optional config files placed via config_mappings
```

### `metadata.json` Fields

Each compositor directory must define `metadata.json` with its upstream package and transformation rules:

* `upstream_package`: Name of the target package in the official Arch Linux repositories.
* `custom_package_name` (optional): Custom name for the repacked output package.
* `binary_renames`: Rules for renaming installed executable binaries.
* `service_renames`: Rules for renaming systemd or user service units.
* `asset_mappings`: Rules mapping files from `sources/<compositor>/assets/` to destination paths.
* `config_mappings`: Rules mapping files from `sources/<compositor>/config/` to destination paths.

## 3. Environment Setup and Secrets

### System Dependencies (`archlinux:latest`)

Install the required Arch Linux build, archive, Python, and GitHub CLI packages:

```bash
pacman -Syu --noconfirm
pacman -S --noconfirm --needed \
  base-devel \
  git \
  python \
  libarchive \
  zstd \
  github-cli
```

> **Note:** `makepkg` does not allow running as `root` by default. When running `makepkg` directly in a container where `root` is the default user, use a non-root build user configured with passwordless `sudo`.

### Environment Variables and Secrets

Only `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_MAPS` are used for Telegram notifications:

| Variable | Description | Required By |
| :--- | :--- | :--- |
| `PYTHONPATH` | Set to the repository root so `python -m packers.*` imports modules cleanly. | All `packers.*` CLIs |
| `GH_TOKEN` | GitHub token with `contents: write` permission for release operations. | `packers.release` |
| `GITHUB_REPOSITORY` | Repository slug in `owner/repo` format (automatically provided in GitHub Actions). | `packers.notify` |
| `GITHUB_RUN_ID` | Workflow run ID (automatically provided in GitHub Actions). | `packers.notify` |
| `TELEGRAM_BOT_TOKEN` | Telegram Bot API token used to deliver notifications. | `packers.notify` |
| `TELEGRAM_CHAT_MAPS` | JSON array of Telegram chat IDs, e.g. `["-1001234567890"]`. | `packers.notify` |
| `NODE_NO_WARNINGS` | Optional (`"1"`) to hide non-fatal Node.js deprecation warnings (such as `DEP0040`) in CI logs. | GitHub Actions runners |

## 4. Step-by-Step Workflow

### Step 1: Configure Compositor Sources

1. Create `sources/<compositor>/metadata.json` specifying `upstream_package` and any required `binary_renames`, `service_renames`, `asset_mappings`, or `config_mappings`.
2. Place custom files under `sources/<compositor>/assets/` and/or `sources/<compositor>/config/` so they match your mapping definitions.

### Step 2: Run the Repack CLI

Export `PYTHONPATH` and mark the workspace as a safe Git directory:

```bash
export PYTHONPATH="$(pwd)"
git config --global --add safe.directory "$(pwd)"
```

* Repack a single compositor:

  ```bash
  python -m packers.repack <compositor>
  ```

* Force rebuild a single compositor:

  ```bash
  python -m packers.repack <compositor> --force
  ```

* Repack all compositors found under `sources/`:

  ```bash
  python -m packers.repack --all
  ```

* Force rebuild all compositors:

  ```bash
  python -m packers.repack --all --force
  ```

### Step 3: Check and Publish GitHub Releases

Release tags follow the format `<compositor>/<full_version>`.

1. Check release status for a compositor:

   ```bash
   python -m packers.release check --compositor <compositor>
   ```

   Use `--force` to treat an already-released version as not skipped (`skip=false`):

   ```bash
   python -m packers.release check --compositor <compositor> --force
   ```

   Outputs (`full_version`, `tag_name`, and `skip`) are written to `$GITHUB_OUTPUT` when set, or printed as JSON locally.

2. Publish a release from `build-manifest.json`:

   ```bash
   python -m packers.release publish --compositor <compositor>
   ```

   If the release tag already exists and `--force` is not passed, publishing is skipped without error. To delete and recreate an existing release and tag with updated artifacts and checksums, pass `--force`:

   ```bash
   python -m packers.release publish --compositor <compositor> --force
   ```

### Step 4: Send Telegram Notifications

Run `packers.notify` with `--compositor` and `--status` (`success`, `skipped`, or `failure`):

```bash
python -m packers.notify --compositor <compositor> --status success
```

* Include notifications when a build is skipped by passing `--notify-on-skip`:

  ```bash
  python -m packers.notify --compositor <compositor> --status skipped --notify-on-skip
  ```

* When `GITHUB_REPOSITORY` and `GITHUB_RUN_ID` are set, the output includes the release tag URL (for `success`) or workflow run URL. If `TELEGRAM_BOT_TOKEN` or `TELEGRAM_CHAT_MAPS` is empty, the summary is still logged without failing the step.

### Step 5: Trigger GitHub Actions Workflows

1. Push workflow YAML files (such as `.github/workflows/builder.yml`) to the repository's **default branch** so `workflow_dispatch` and `workflow_call` triggers are registered properly.
2. Ensure proper indentation under `steps:` and set `permissions: contents: write` on jobs that publish GitHub releases.
3. From the **Actions** tab, run the workflow:
   * Provide a `compositor` name to build a single package, or leave `compositor` blank to run `--all` across `sources/`.
   * Set `force` to `true` or `false` as needed.

## 5. Troubleshooting

* **`Workflow dispatch failed: Workflow could not be run. Please try again.`:** Check YAML indentation (especially under `steps:`), verify the workflow file exists on the default branch, and ensure other `.yml` files in `.github/workflows/` do not have syntax errors.
* **`a release with the same tag name already exists`:** Run `publish` with `--force` to replace the existing release and tag, or omit `--force` if skipping existing releases is expected.
* **`TypeError: format_build_notification() got an unexpected keyword argument ...`:** Ensure `format_build_notification()` in `packers/core/notifier.py` accepts `repo_slug` and `run_id` as passed by `packers/notify.py`.
* **`[DEP0040] DeprecationWarning: The punycode module is deprecated`:** Treat as a non-fatal warning unless a separate error follows below it in the log, or set `NODE_NO_WARNINGS=1` to suppress it.