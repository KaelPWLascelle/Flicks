"""The MovieLens "latest-small" dataset: 100,836 ratings of 9,742 films by 610 users.

Used to evaluate recommenders offline. MovieLens is for non-commercial research, must be cited,
and may not be redistributed, so it is downloaded rather than committed:

F. M. Harper and J. A. Konstan, "The MovieLens Datasets: History and Context,"
ACM Transactions on Interactive Intelligent Systems, vol. 5, no. 4, 2015.
https://doi.org/10.1145/2827872
"""

import csv
import hashlib
import io
import zipfile
from pathlib import Path
from typing import NamedTuple

import requests

URL = "https://files.grouplens.org/datasets/movielens/ml-latest-small.zip"
# GroupLens' published checksum. The archive has not changed since 2019, so a different
# checksum means a different (or corrupted) dataset and every result would change with it.
MD5 = "31a303aabbc519bd33d025e44d6c2570"
DATA_FOLDER = Path(__file__).resolve().parent.parent / "data"


class Rating(NamedTuple):
    user: int
    movie: int
    stars: float  # 0.5 to 5 in half stars, the same scale as Flicks


def download(folder: Path = DATA_FOLDER) -> Path:
    """Download and unpack the dataset into folder/ml-latest-small, unless it is already there."""
    target = folder / "ml-latest-small"
    if (target / "ratings.csv").exists():
        return target

    print(f"Downloading MovieLens (about 1 MB) from {URL}")
    response = requests.get(URL, timeout=60)
    response.raise_for_status()
    if hashlib.md5(response.content).hexdigest() != MD5:
        raise ValueError("The MovieLens download does not match its published checksum.")

    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        archive.extractall(folder)
    return target


def load_ratings(folder: Path) -> list[Rating]:
    with open(folder / "ratings.csv", newline="", encoding="utf-8") as file:
        return [
            Rating(int(row["userId"]), int(row["movieId"]), float(row["rating"]))
            for row in csv.DictReader(file)
        ]


def load_movie_ids(folder: Path) -> list[int]:
    with open(folder / "movies.csv", newline="", encoding="utf-8") as file:
        return [int(row["movieId"]) for row in csv.DictReader(file)]
