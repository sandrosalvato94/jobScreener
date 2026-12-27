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
| D-016 | 2026-12-26 | The sources are Ashby, Greenhouse, Lever, Rippling, Teamtailor and Workable. Replaces D-004 for the list of the sources: they are still only public job boards of the companies. |
| D-017 | 2026-12-26 | Indeed, LinkedIn and Glassdoor are not read, because the terms that could be checked forbid automated access. Their postings are not imported by hand either. |
| D-027 | 2026-12-26 | Postings are also searched by position on EURES, the European network of the employment services, for any job and without choosing companies. Completes D-016. Its service is not documented: the requests are few, slow and only on command, and EURES is named as the source. |
| D-028 | 2026-12-26 | Of a search, the postings without all the words of the position are left out, because EURES returns many that have nothing to do with it. Their number is shown. |
| D-030 | 2026-12-26 | Oracle Recruiting is a source too, for the portals of the companies that use it. Completes D-016. Its service is not documented and needs a request for each posting: as for Rippling (D-018), the file is a list with the original replies. |

As a consequence of D-016, D-027 and D-030, the analysis describes only the companies and the
searches that are chosen, not the whole job market. The results must say so.

## Notebooks and package

| ID    | Date       | Decision |
|-------|------------|----------|
| D-005 | 2026-12-25 | The results are explored in notebooks. Downloads, calculations and rules stay in the Python package, which the notebooks only call. |
| D-006 | 2026-12-25 | The notebooks are standard Jupyter files (`.ipynb`) in `notebooks/`, opened with JupyterLab. Their results are never versioned: the Git filter of nbstripout removes them at every commit, and `scripts/check.py` fails if a notebook still holds them. |
| D-007 | 2026-12-25 | The Python package is named `jobscreener`. The repository keeps the name `jobScreener`. |

## Data

| ID    | Date       | Decision |
|-------|------------|----------|
| D-009 | 2026-12-25 | The original JSON replies of the sources are kept in `data/`, which Git ignores, with one file for each company and day. There is no database for now: it can be built later from the original files. |
| D-010 | 2026-12-26 | The requests use the `requests` library, the first dependency of the package. |
| D-011 | 2026-12-26 | The companies to follow are in `data/companies.toml`, which is not versioned because the repository is public. `companies.example.toml` documents the format. |
| D-018 | 2026-12-26 | Rippling needs a request for each posting: its file is a list with the original replies of the postings of a board. Completes D-009. |
| D-019 | 2026-12-26 | The postings are downloaded only on command, never on a schedule. |
| D-012 | 2026-12-26 | Every posting is converted to one model with the fields common to the sources and some optional ones. An optional value is filled only when the source declares it, and is never deduced from the text. |
| D-022 | 2026-12-26 | The yearly salary is read also in the text, when the source has no field for it. The rules are strict: in doubt nothing is recorded. The piece of text is kept and shown. Replaces D-012 for the salary only. |
| D-035 | 2026-12-26 | The same installation can hold more than one profile. Each one has its own directory `data/<name>/`, with `profile.toml`, `companies.toml`, `postings/` and `reports/`. The profiles share nothing: sharing the postings was compared and left out, so two equal searches are downloaded twice. Replaces the paths of D-009, D-011 and D-015. |
| D-036 | 2026-12-26 | One profile is active, chosen once in `notebooks/profile.ipynb` and written in `data/active.txt`. The other notebooks use it and show its name. A variable in each notebook was left out, because the names of the profiles could reach the public repository. Profiles are deleted only by hand, with their directory. |

## Selection

| ID    | Date       | Decision |
|-------|------------|----------|
| D-013 | 2026-12-26 | The postings are compared with the profile by rules and weights, on the computer. No language model and no external service is used. |
| D-014 | 2026-12-26 | The score, from 0 to 100, is the part of the total weight of the skills found. Each skill counts once. Values that the source does not declare never reject a posting: they are shown as not declared. |
| D-015 | 2026-12-26 | The profile is in `data/profile.toml`, which is not versioned. `profile.example.toml` documents the format. |
| D-025 | 2026-12-26 | The project is for anyone and for any job, not for one person or one analysis: code, notebooks and examples hold nothing that depends on a profile. |
| D-026 | 2026-12-26 | The profile is written in a form, in a notebook, made with `ipywidgets`, the third dependency of the package. The TOML file stays the saved format and can still be written by hand. |
| D-029 | 2026-12-26 | The form checks the words on the downloaded postings, also on those left out by a search: it tells the words never found and suggests the similar ones that would find others. It compares only how they are written, on the computer. Nothing is added without a choice of the user. |

## Analytics

| ID    | Date       | Decision |
|-------|------------|----------|
| D-020 | 2026-12-26 | The statistics are computed by the package, and the notebook only shows them. They cover the postings accepted by the filters, from a minimum score that can be changed. |
| D-021 | 2026-12-26 | They are: skills of the profile, other words chosen by the user, companies, places, age, and postings opened and closed between two downloads. Salary, contract and workplace are left out, because few sources declare them. |
| D-023 | 2026-12-26 | The statistics include the yearly salaries, by currency and without conversions. Replaces D-021 for the salary only. |
| D-024 | 2026-12-26 | The charts are interactive and use Plotly, the second dependency of the package. They cover skills, companies, salaries and ages. Places stay in a table, because they overlap: Munich is also in Germany. The button of Plotly that uploads a chart to its cloud is disabled. |

## Report

| ID    | Date       | Decision |
|-------|------------|----------|
| D-031 | 2026-12-26 | The report is a PDF made with ReportLab, the fourth dependency of the package. LaTeX was compared on the same report and left out, because everyone would have to install it. |
| D-032 | 2026-12-26 | The report is a landscape brochure in Italian, to be pleasant to look at: full colors, large numbers, charts and little text. The five best postings have a page and their whole text at the end, the others a card. The postings with a score of zero are only counted. |
| D-033 | 2026-12-26 | In the report, the postings with the same title, company, places and text appear once. The other statistics do not change. |
| D-034 | 2026-12-26 | The report uses the Lato fonts, under the SIL Open Font License, which are part of the package: they have the letters of every country of EURES and the result is the same on every computer. |

## Desktop app

| ID    | Date       | Decision |
|-------|------------|----------|
| D-037 | 2026-12-26 | A desktop app, mainly for Windows, makes the project usable without code and notebooks. Its interface is made with NiceGUI, the fifth dependency of the package, in its own window. PySide6, Flask, Streamlit, Tauri and Electron were compared and left out. |
| D-038 | 2026-12-26 | The app reaches the users as an installer, `setup.exe`, for a single user and without administrator rights. The executable is made only after every function of the app. |
| D-039 | 2026-12-26 | The first version of the app has every function of the notebooks, and also manages the companies to follow. |
| D-040 | 2026-12-26 | The user chooses the folder of the data at the first start. Inside it the structure is the one of D-035. The app remembers the folder and the language in `%LOCALAPPDATA%\jobScreener\settings.json`. A folder that is not there any more is asked again, never created empty in its place. |
| D-041 | 2026-12-26 | The app is in Italian and in English, chosen by the user. The report follows this choice too: replaces D-032 for its language, once the app writes it. The texts of the postings are not translated. |
| D-042 | 2026-12-26 | The notebooks are removed when the app covers all their functions, and work until then. The removal will replace D-006 and D-026, and D-005 and D-036 for the notebooks. |
| D-043 | 2026-12-26 | The app is in the same package, in `src/jobscreener/app/`. It uses the other modules, which never import it: a test checks it. Downloads, calculations and rules stay outside the app. |
| D-044 | 2026-12-26 | The other modules keep describing the problems in English. A problem that the app shows also has a key and its values: the app translates it with them, and shows it in English when it has no key. The problems of a profile, of its name and of a profile with nothing to look for have one. |
| D-045 | 2026-12-26 | The app asks before leaving a profile with changes not saved yet, for another page or another profile. It does not ask when the window is closed. |
| D-046 | 2026-12-26 | The app writes the companies to follow in `companies.toml`, which can still be written by hand: a file with comments is copied first, as the profile is. Without companies there is no file. The problems of the companies have a key too (D-044), and the app asks before leaving their changes (D-045). |
| D-047 | 2026-12-26 | A company can be added from the address of its job board: the source and the board are read in it, on the computer and without any request. An address that is not recognized adds nothing. The app does not check on the network that the board exists: the download tells it. |
| D-048 | 2026-12-26 | The app downloads the searches and the companies one at a time, to show each result as soon as it is there and to stop between two of them. A download that is stopped keeps the files already saved. The page cannot be left during a download. D-019 does not change: the app downloads only on command. |
| D-049 | 2026-12-26 | The reasons of a failed download that a user can act on have a key (D-044): no reply, board not found, service not found and HTTP status. The others are shown in English. |
| D-050 | 2026-12-26 | The app shows the postings accepted by the filters from the best, twenty at a time, with a minimum score and a search in the title, the company and the places. These two change only what is shown, never the profile or the score. The reasons of the rejections have a key (D-044). |
| D-051 | 2026-12-26 | The address of a posting comes from the downloaded files: the app makes a link only of a web address, and opens it outside its window. |
| D-052 | 2026-12-26 | The app keeps in memory the postings of the last profile read, compared with it, until its profile, its companies or one of its downloads changes: reading thousands of postings takes many seconds. Nothing is saved on the disk. To compare a posting with many words, a word whose letters are not in it is left out before its pattern is tried: the result does not change. |
| D-053 | 2026-12-26 | The charts take their texts from a function, which gives them in English unless the app gives its own: the notebooks do not change. The app shows the statistics of D-021 and D-023 with the charts of D-024, and says that they describe only the searches and the companies chosen. The postings opened and closed are compared only on command, because the comparison reads two downloads of every company. |
| D-054 | 2026-12-27 | The report is written in Italian or in English: its texts are in a file of the package, with both languages. Italian stays the language of `write_report()` when none is given, so the notebook does not change. The names of the countries and the texts of the postings are not translated. Puts D-041 into practice for the report. |
| D-055 | 2026-12-27 | The app writes the brochure of the last download as `reports/<date>-<language>.pdf`, in the language chosen for it, which at first is the one of the app. The notebook keeps writing `reports/<date>.pdf`. The app opens a brochure with the program that the system uses for PDF files, and saves a copy where the user chooses. |

## Installer

| ID    | Date       | Decision |
|-------|------------|----------|
| D-056 | 2026-12-27 | The folder of the app for Windows is made with PyInstaller, through the command of NiceGUI. Nuitka and a plain copy of Python were compared and left out. A program with a window has no console: the executable writes what it prints in `%LOCALAPPDATA%\jobScreener\app.log`. |
| D-057 | 2026-12-27 | The installer of D-038 is made with Inno Setup, in Italian and in English. It installs in the folder of the programs of the user, `%LOCALAPPDATA%\Programs\jobScreener`. Removing the app leaves the data and the settings where they are. NSIS and WiX were compared and left out. |
| D-058 | 2026-12-27 | The installer is built only on command, by its own workflow of GitHub Actions on Windows, and stays among the files of that run. It is not published with a release for now: it is not signed, and must first be tried on a computer. The workflow also checks the executable, before and after it is installed. |
| D-059 | 2026-12-27 | To make the installer work, its files are committed, merged into `develop` and pushed without asking each time, and each attempt is reported: a build runs only on code that is on GitHub. This holds only for this work and for the workflow of the installer, the files of `packaging/`, `scripts/build_app.py` and `requirements-installer.txt`. |

## Deferred

- Comparison of the postings month after month, with a chart of the trend and an automatic
  monthly download on GitHub. It needs a decision that replaces D-019, and a private place
  for the profile and the postings, because the repository is public.

## Open

- Companies to follow.
- Architecture of the package.
- Where the results are stored.
- Minimum score of the analytics, chosen on a single profile.
