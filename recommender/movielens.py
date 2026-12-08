"""MovieLens rating datasets from GroupLens, used to evaluate recommenders offline.

- small ("latest-small"): 100,836 ratings of 9,742 films by 610 users, up to 2018. 1 MB.
- 32m: 32,000,204 ratings of 87,585 films by 200,948 users, up to October 2023. 239 MB.

MovieLens is for non-commercial research, must be cited, and may not be redistributed, so it is
downloaded rather than committed:

F. M. Harper and J. A. Konstan, "The MovieLens Datasets: History and Context,"
ACM Transactions on Interactive Intelligent Systems, vol. 5, no. 4, 2015.
https://doi.org/10.1145/2827872
"""

import csv
import hashlib
import io
import zipfile
from array import array
from contextlib import contextmanager
from pathlib import Path
from typing import NamedTuple

import numpy as np
import requests

DATA_FOLDER = Path(__file__).resolve().parent.parent / "data"


class Dataset(NamedTuple):
    name: str  # the archive's name, and the folder inside it
    md5: str  # GroupLens' published checksum; a different one means different results


DATASETS = {
    "small": Dataset("ml-latest-small", "31a303aabbc519bd33d025e44d6c2570"),
    "32m": Dataset("ml-32m", "d472be332d4daa821edc399621853b57"),
}


class Ratings(NamedTuple):
    """One entry per rating, sorted by user. NumPy arrays: 32M ratings take about 400 MB."""

    users: np.ndarray  # int32
    movies: np.ndarray  # int32
    stars: np.ndarray  # float32, 0.5 to 5 in half stars, the same scale as Flicks


def download(dataset: Dataset, folder: Path = DATA_FOLDER) -> Path:
    """Download the dataset's archive into `folder`, unless it is already there."""
    archive = folder / f"{dataset.name}.zip"
    if archive.exists():
        return archive

    url = f"https://files.grouplens.org/datasets/movielens/{dataset.name}.zip"
    print(f"Downloading {url}")
    folder.mkdir(parents=True, exist_ok=True)
    partial = archive.with_suffix(".part")
    checksum = hashlib.md5()
    # Streamed to disk in pieces, so a large archive never has to fit in memory.
    with requests.get(url, stream=True, timeout=60) as response, open(partial, "wb") as file:
        response.raise_for_status()
        for piece in response.iter_content(chunk_size=1 << 20):
            checksum.update(piece)
            file.write(piece)

    if checksum.hexdigest() != dataset.md5:
        partial.unlink()
        raise ValueError(f"The {dataset.name} download does not match its published checksum.")
    partial.rename(archive)
    return archive


def load_ratings(dataset: Dataset, folder: Path = DATA_FOLDER) -> Ratings:
    """Read the ratings from the archive once, then from a cache of NumPy arrays (seconds)."""
    cache = folder / f"{dataset.name}-ratings.npz"
    if not cache.exists():
        users, movies, stars = array("i"), array("i"), array("f")
        with _open_csv(dataset, folder, "ratings.csv") as rows:
            for user, movie, rating, _timestamp in rows:
                users.append(int(user))
                movies.append(int(movie))
                stars.append(float(rating))
        # Written under another name first, so an interrupted run never leaves a broken cache.
        partial = cache.with_suffix(".part.npz")
        np.savez(partial, users=users, movies=movies, stars=stars)
        partial.rename(cache)

    with np.load(cache) as data:
        return Ratings(data["users"], data["movies"], data["stars"])


def load_movie_ids(dataset: Dataset, folder: Path = DATA_FOLDER) -> list[int]:
    with _open_csv(dataset, folder, "movies.csv") as rows:
        return [int(row[0]) for row in rows]


@contextmanager
def _open_csv(dataset: Dataset, folder: Path, filename: str):
    """Rows of one CSV file, read straight from the archive without unzipping; header skipped."""
    with zipfile.ZipFile(download(dataset, folder)) as archive:
        with archive.open(f"{dataset.name}/{filename}") as file:
            rows = csv.reader(io.TextIOWrapper(file, encoding="utf-8", newline=""))
            next(rows)
            yield rows
