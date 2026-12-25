# jobScreener

jobScreener is a project to select job postings that match a personal profile and to
analyze the job market of the companies that are followed.

> **Status:** early development, no release yet. Only the skeleton of the project exists:
> a package without functions, its checks and a notebook that imports it. The scripts
> written in 2022 are in the `archive` branch.

The decisions taken so far are in [docs/decisions.md](docs/decisions.md).

## Development

The project is developed on Windows with Python 3.13. Once for each clone, in PowerShell:

```powershell
py -3.13 -m venv .venv
```

```powershell
.venv\Scripts\python -m pip install -r requirements-dev.txt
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

They install the package, run the tests and fail if a notebook still holds results. The
linter and the format check run only in CI.

Open the notebooks of `notebooks/` with JupyterLab:

```powershell
.venv\Scripts\python -m jupyterlab --ServerApp.terminals_enabled=False
```

The terminals of JupyterLab are disabled because they start a new executable, which is
avoided on the development machine.

## License

jobScreener is released under the [MIT license](LICENSE).
