# jobScreener

jobScreener is a project to select job postings that match a personal profile and to
analyze the job market of the companies that are followed.

> **Status:** early development, no release yet. jobScreener downloads the postings,
> selects those that match a profile and shows statistics on them. The scripts written in
> 2022 are in the `archive` branch.

The decisions taken so far are in [docs/decisions.md](docs/decisions.md).

## Download the postings

The postings come from the public job boards that companies have on Ashby, Greenhouse,
Lever, Rippling, Teamtailor and Workable. No registration or key is needed. After the
installation described below:

1. Copy `companies.example.toml` to `data/companies.toml` and write there the companies to
   follow. The example explains the fields.
2. Run the notebook `notebooks/download.ipynb`. It prints how many postings each company
   has and which downloads failed.

Rippling is slower than the others, because it needs a request for each posting.

The original replies are saved in `data/postings/<source>/<board>/<date>.json`. The boards
show only the open postings, so the history is made of the files downloaded over time.

Git ignores the `data/` directory: the companies, the postings and the profile stay on the
computer.

## Read the postings

The notebook `notebooks/postings.ipynb` reads the last download of each company and
converts the postings of every source to the same fields. Contract, workplace, country,
salary and the other optional values are filled only when the source declares them.

Only the salary is also read in the text, when the source has no field for it. The rules are
strict and leave out every doubtful amount: the salary must be yearly, follow a word such as
"Salary" or "RAL" and be the only one in the text. It is always shown with the piece of text
where it was read, to check it.

## Select the postings

1. Run the notebook `notebooks/profile.ipynb` and write your profile in its form: the
   skills, each one with its importance and the words to look for, and the filters. It can be
   for any job. Run it again to change the profile.
2. Run the notebook `notebooks/selection.ipynb`. It shows the best postings, with the skills
   found and missing, and how many postings each filter rejected.

The score, from 0 to 100, is the part of the total weight of the skills found in the title
and in the text. Only the words written in the profile are found: synonyms and translations
must be listed. A posting that does not declare a value used by a filter is kept, and the
value is shown as not declared.

## Analyze the relevant postings

The notebook `notebooks/analytics.ipynb` shows statistics on the postings accepted by the
filters of the profile, from a minimum score that can be changed at its beginning:

- how many ask for each skill of the profile, and for the other words listed under
  `[analytics]` in `data/profile.toml`;
- how many each company and each place has;
- how old they are;
- the yearly salaries, by currency and without conversions;
- which ones were opened and closed between the last two downloads of each company.

Skills, companies, salaries and ages also have an interactive chart: the postings behind
each bar appear when the mouse is on it.

The statistics describe only the companies that are followed, not the whole job market. The
postings are downloaded only on command: one that opens and closes between two downloads is
never seen.

## Write the profile by hand

The form saves the profile in `data/profile.toml`, which can also be written by hand:
`profile.example.toml` explains its format. The form keeps no comments: before it replaces a
file written by hand, it copies it to `data/profile.backup.toml`.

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
