# jobScreener

jobScreener is a project to find the job postings that match a personal profile, for any
job, and to analyze what they ask for.

> **Status:** early development. jobScreener downloads the postings, selects those that match
> a profile, shows statistics on them and writes a report. The changes of each release are in
> [CHANGELOG.md](CHANGELOG.md). The scripts written in 2022 are in the `archive` branch.

The decisions taken so far are in [docs/decisions.md](docs/decisions.md).

## Choose the profile

The same installation can hold more than one profile, for example for more people or for
different jobs. The notebook `notebooks/profile.ipynb` creates them and chooses the active one,
which every other notebook uses and shows at its beginning. Each profile has its own directory:

```text
data/
  active.txt           name of the active profile
  <name>/
    profile.toml       skills, filters and positions to search
    companies.toml     companies to follow, optional
    postings/          downloaded postings
    reports/           brochures
```

The profiles share nothing: two that search the same position download it twice. To delete a
profile, delete its directory.

Git ignores the `data/` directory: everything in it stays on the computer. The next sections
name the files of the active profile without its directory.

## Download the postings

The postings come from two kinds of sources. No registration or key is needed.

- **Search by position.** Write in the profile the positions and the countries: they are
  searched on [EURES](https://eures.europa.eu), the European network of the employment
  services, for any job and without choosing any company. How many postings there are
  depends on the country: Germany and France have many, Italy few and mostly from agencies.
- **Companies to follow.** Optional. Copy `companies.example.toml` to `companies.toml`,
  in the directory of the profile, and write there the companies. They must have a public job
  board on Ashby, Greenhouse, Lever, Oracle Recruiting, Rippling, Teamtailor or Workable.

After the installation described below and the profile, run the notebook
`notebooks/download.ipynb`. It prints how many postings each search and company has and
which downloads failed.

A search reads at most the best 100 results, slowly, not to burden the service. EURES also returns postings that have nothing to
do with the position: those without all its words are left out, and their number is printed.
Its search service is the one used by its site and is not documented, so it could change.

Oracle and Rippling are slower than the others, because they need a request for each posting.
The service of Oracle is the one used by the portals of the companies and is not documented, so
it could change.

The original replies are saved in `postings/<source>/<board>/<date>.json`. The boards
show only the open postings, so the history is made of the files downloaded over time.

## Read the postings

The notebook `notebooks/postings.ipynb` reads the last download of each company and
converts the postings of every source to the same fields. Contract, workplace, country,
salary and the other optional values are filled only when the source declares them.

Only the salary is also read in the text, when the source has no field for it. The rules are
strict and leave out every doubtful amount: the salary must be yearly, follow a word such as
"Salary" or "RAL" and be the only one in the text. It is always shown with the piece of text
where it was read, to check it.

## Select the postings

1. Run the notebook `notebooks/profile.ipynb`, create a profile and write it in the form: the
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
  `[analytics]` in `profile.toml`;
- how many each company and each place has;
- how old they are;
- the yearly salaries, by currency and without conversions;
- which ones were opened and closed between the last two downloads of each company. The
  searches are left out: their best results change every time.

Skills, companies, salaries and ages also have an interactive chart: the postings behind
each bar appear when the mouse is on it.

The statistics describe only the searches and the companies chosen, not the whole job market. The
postings are downloaded only on command: one that opens and closes between two downloads is
never seen.

## Write the report

The notebook `notebooks/report.ipynb` writes a brochure with the best postings,
`reports/<date>.pdf`, in Italian. It has:

- a page for each of the five best postings, with the skills found and the words of the
  posting where they were found, and their whole texts at the end;
- a card for each of the next 24 postings;
- charts of the salaries, the places, the months of publication and the contracts.

The postings without any skill of the profile are only counted, and a posting that a source
repeats with the same text appears once. The months tell when the postings still open were
published: they are not the trend of the market, because the closed ones are missing.

## Write the profile by hand

The form saves the profile in `profile.toml`, which can also be written by hand:
`profile.example.toml` explains its format. The form keeps no comments: before it replaces a
file written by hand, it copies it to `profile.backup.toml`.

## Check the words of the profile

Only the words written in the profile are found: *nurse* does not find *nurses*. After the
first download, open the form again and press **Check my words**. It tells which words are
never found, perhaps for a typing error, and which similar words of the postings would find
others. Choose the ones to add, then save.

The check compares only how the words are written: it does not know synonyms and
translations, and some suggestions have a different meaning.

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

### Desktop app

A desktop app is being written, to use jobScreener without notebooks. For now it asks the
language and the folder of the data, and has six pages:

- the profiles: it creates them, chooses the active one and writes its content, with the check
  of the words, as `notebooks/profile.ipynb` does;
- the companies to follow of the active profile: it writes `companies.toml`, and reads the
  source and the board of a company in the address of its job board;
- the download: it downloads the searches and the companies of the active profile one after the
  other, shows the result of each one and can be stopped between two of them;
- the postings: it shows the best ones for the active profile, as `notebooks/selection.ipynb`
  does, with the skills found and missing, the link, the text and the reasons of the rejections;
- the statistics: it shows those of `notebooks/analytics.ipynb`, with the same charts, from a
  minimum score that can be changed;
- the brochure: it writes the PDF of `notebooks/report.ipynb`, in Italian or in English, as
  `reports/<date>-<language>.pdf`, opens it and saves a copy of it.

The app and the notebooks can use the same folder. After the installation above, start it with:

```powershell
.venv\Scripts\python -m jobscreener.app
```

On Windows its window needs the Microsoft Edge WebView2 Runtime, which is usually already there.
The language and the folder are saved in `%LOCALAPPDATA%\jobScreener\settings.json`: delete this
file to see the first start again.

## Sources of the data

- Postings found by position: EURES, European Labour Authority.
- Names of the zones in `src/jobscreener/zones.csv`: Eurostat, NUTS 2021 and 2024.

## License

jobScreener is released under the [MIT license](LICENSE). The Lato fonts in
`src/jobscreener/fonts/` are released under the
[SIL Open Font License](src/jobscreener/fonts/OFL.txt).
