# jobScreener

jobScreener is a project to select job postings that match a personal profile and to
analyze the job market of the companies that are followed.

> **Status:** early development, no release yet. jobScreener downloads the postings and
> converts them to a common form, but does not select or analyze them yet. The scripts
> written in 2022 are in the `archive` branch.

The decisions taken so far are in [docs/decisions.md](docs/decisions.md).

## Download the postings

The postings come from the public job boards that companies have on Greenhouse and Lever.
No registration or key is needed. After the installation described below:

1. Copy `companies.example.toml` to `data/companies.toml` and write there the companies to
   follow. The example explains the fields.
2. Run the notebook `notebooks/download.ipynb`. It prints how many postings each company
   has and which downloads failed.

The original replies are saved in `data/postings/<source>/<board>/<date>.json`. The boards
show only the open postings, so the history is made of the files downloaded over time.

Git ignores the `data/` directory: the companies and the postings stay on the computer.

## Read the postings

The notebook `notebooks/postings.ipynb` reads the last download of each company and
converts the postings of every source to the same fields. Contract, workplace, country,
salary and the other optional values are filled only when the source declares them: nothing
is deduced from the text. The notebook shows how many postings have each value.

## Development

The project is developed on Windows with Python 3.13. Once for each clone, in PowerShell:

```powershell
py -3.13 -m venv .venv
```

```powershell
.venv\Scripts\python -m pip install -r requirements-dev.txt
```

```powershell
.venv\Scripts\python -m pip install .
```

```powershell
.venv\Scripts\python -m nbstripout --install
```

The last command enables the Git filter that removes the results from the notebooks at
every commit: they can hold postings and personal data, which must not reach the
repository. The filter uses the Python of `.venv`, so Git refuses to add a notebook when
the environment is missing.

Run the checks before every merge into `develop`:

```powershell
.venv\Scripts\python scripts\check.py
```

They reinstall the package, run the tests and fail if a notebook still holds results. The
linter and the format check run only in CI.

Open the notebooks of `notebooks/` with JupyterLab:

```powershell
.venv\Scripts\python -m jupyterlab --ServerApp.terminals_enabled=False
```

The terminals of JupyterLab are disabled because they start a new executable, which is
avoided on the development machine.

## License

jobScreener is released under the [MIT license](LICENSE).
