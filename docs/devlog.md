# Development log

Record **meaningful completed tasks and significant discoveries**, not every edit or conversation.

### 2026-12-13: M0 scaffolding

- **Change:** uv package `tom-catshtm` (import `tom_catshtm`, `uv_build`, src layout), depending on `tomtoolkit>=2.22.1,<4` and `catshtm-py>=0.6.0,<1`. Added Ruff, BasedPyright, pytest-django, minimal test settings with a smoke test, agent docs adapted from the python-uv starter, ADRs 0001–0003, and a CI matrix.
- **Discoveries:** tomtoolkit 2.22.1 has no `target_detail_tabs` and no `tom_common.default_settings`. Both TOM lines resolve with catshtm-py 0.6.0 on Python 3.12 (2.22.1 → Django 4.2.30 and numpy 1.26.4; 3.2.1 → Django 5.2.20 and numpy 2.1.3). The TOM docs pages for harvesters and integration points return 404, so the source code is the reference.
- **Verification:** see the commit for M0. Ruff, BasedPyright and pytest were run on the 3.x lock, and pytest also against TOM 2.22.1.
