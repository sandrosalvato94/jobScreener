# Decisions

Each decision has a unique, progressive ID. A decision stays valid until a later entry
explicitly replaces it.

## Project

| ID    | Date       | Decision |
|-------|------------|----------|
| D-001 | 2026-12-25 | The project has two purposes: selecting the postings that match a personal profile, and analyzing the job market. |
| D-002 | 2026-12-25 | The project restarts from scratch in the same repository, with a new history: `main` and `develop` start from a new initial commit. |
| D-003 | 2026-12-25 | The files of 2022 are kept in the `archive` branch, in a single commit without the browser driver log, which held personal data. The previous history is no longer in any branch. |
| D-008 | 2026-12-25 | The code is released under the MIT license. |

## Sources

| ID    | Date       | Decision |
|-------|------------|----------|
| D-004 | 2026-12-25 | Postings come only from the public job boards of the companies, on Greenhouse and Lever. The Adzuna API is not used, because it requires a registration. |

As a consequence of D-004, the market analysis describes only the companies that are
followed, not the whole Italian market. The results must say so.

## Notebooks and package

| ID    | Date       | Decision |
|-------|------------|----------|
| D-005 | 2026-12-25 | The results are explored in notebooks. Downloads, calculations and rules stay in the Python package, which the notebooks only call. |
| D-006 | 2026-12-25 | The notebooks are standard Jupyter files (`.ipynb`) in `notebooks/`, opened with JupyterLab. Their results are never versioned: the Git filter of nbstripout removes them at every commit, and `scripts/check.py` fails if a notebook still holds them. |
| D-007 | 2026-12-25 | The Python package is named `jobscreener`. The repository keeps the name `jobScreener`. |

## Open

- Companies to follow.
- Personal profile and selection criteria.
- Metrics of the market analysis.
- Architecture of the package.
- Where the downloaded postings and the results are stored.
