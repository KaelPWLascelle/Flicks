# Flicks

A video player with a local, private movie recommendation system. SYSC 4907 capstone, Carleton
University, supervised by Dr. Changcheng Huang.

## Layout

| Folder | What it holds |
|---|---|
| `database/` | The SQLite schema (`flicks.sql`) and the database controller (TMDB lookups, users, ratings, Letterboxd import) |
| `recommender/` | Recommendation models and their offline evaluation on MovieLens |
| `docs/results/` | Short write-ups of evaluation results, with the commands that reproduce them |
| `web/` | The React and TypeScript front end |
| `tests/` | Backend tests (pytest) |

## Backend

Needs Python 3.12 or newer.

```sh
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
pytest
```

The database controller needs a TMDB API key in `.env` (`TMDB_API_KEY=...`); see
`set_api_key` in `database/db_controller.py`. The tests do not need one.

### Evaluating recommenders

```sh
python -m recommender.evaluation
```

The first run downloads MovieLens latest-small (about 1 MB) into `data/`, which git ignores.
`--dataset 32m` uses MovieLens 32M instead (239 MB download; the first run then reads it
into a cache, which takes a few minutes, and later runs take seconds).
MovieLens may not be redistributed. It must be cited in any report that uses it:
F. M. Harper and J. A. Konstan, "The MovieLens Datasets: History and Context," ACM TiiS 5(4), 2015.

## Front end

```sh
cd web
npm install
npm run dev
```

## Working on the repo

- `main` is the shared branch. Work on your own branch and open a pull request into `main`.
- CI runs the backend tests on Linux, Windows and macOS, and lints and builds the front end.
  Merge only when it passes.
