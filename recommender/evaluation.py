"""Offline evaluation of recommenders on MovieLens, by leave-one-out (NFR-03).

    python -m recommender.evaluation [--dataset small|32m] [--users N] [--development]

- Users who liked at least MIN_LIKES films (LIKE stars or more) are evaluated. For each, one liked
  film is hidden, picked at random with a fixed seed. The recommender scores films from the user's
  other ratings, and we measure where the hidden film lands.
- Full catalogue: the hidden film is ranked among every film the user has not rated. This is the
  strict measure, and the one to quote.
- Sampled (as NFR-03 is worded): it is ranked among 100 random films the user has not rated. Common
  in papers but optimistic (Krichene and Rendle, KDD 2020).
- Hit rate@10 is the share of users whose hidden film makes the top 10. NDCG@10 also rewards a
  higher place: 1/log2(place + 1) inside the top 10, 0 below it.
- No leakage: models are built from the ratings minus every hidden one.
- Users with an even ID are for development (tuning a model; --development reports on them).
  Results are reported on odd IDs, which no setting was chosen on.
- On MovieLens 32M, a fixed random sample of users from each half is evaluated (2,000 by
  default, enough for a hit rate within about ±0.015). Every user is evaluated on the small
  dataset, which has fewer than the sample.
"""

import argparse
import math
import random
from collections.abc import Callable
from typing import NamedTuple

import numpy as np

from recommender import collaborative, movielens
from recommender.movielens import Ratings

LIKE = 4.0
MIN_LIKES = 5
TOP = 10
SAMPLED = 100
SEED = 4907

# A recommender takes one user's ratings ({movie: stars}) and returns one score per film in the
# catalogue (the sorted array of movie IDs), higher meaning more recommended. Returning an array
# lets the harness rank 87,585 films with a few array comparisons instead of a Python loop.
Scorer = Callable[[dict[int, float]], np.ndarray]


class Case(NamedTuple):
    user: int
    hidden: int  # the liked film the recommender has to find
    profile: dict[int, float]  # the user's other ratings, which the recommender sees
    rated: frozenset[int]  # every film the user rated, the hidden one included


def split(ratings: Ratings, users_per_half: int | None = None, seed: int = SEED):
    """Return (development cases, test cases, training ratings without any hidden rating).

    users_per_half: evaluate a random sample of this many users from each half (None: all).
    """
    if np.any(ratings.users[1:] < ratings.users[:-1]):
        raise ValueError("Ratings must be sorted by user.")

    likes_per_user = np.bincount(ratings.users[ratings.stars >= LIKE])
    eligible = np.flatnonzero(likes_per_user >= MIN_LIKES)
    halves = [eligible[eligible % 2 == 0], eligible[eligible % 2 == 1]]
    if users_per_half is not None:
        rng = np.random.default_rng(seed)
        halves = [
            np.sort(rng.choice(half, min(users_per_half, len(half)), replace=False))
            for half in halves
        ]

    keep = np.ones(len(ratings.users), dtype=bool)  # False for each hidden rating
    development, test = [], []
    for half, cases in zip(halves, (development, test)):
        for user in half.tolist():
            # The bounds must have the array's own type: with plain Python ints, NumPy converts
            # the whole 32M-entry array on every call (about 7 ms instead of 1 microsecond).
            bounds = np.array([user, user + 1], dtype=ratings.users.dtype)
            first, end = np.searchsorted(ratings.users, bounds)
            movies = ratings.movies[first:end].tolist()
            stars = ratings.stars[first:end].tolist()
            likes = sorted(m for m, s in zip(movies, stars) if s >= LIKE)
            film = random.Random(f"{seed}:{user}").choice(likes)
            profile = {m: s for m, s in zip(movies, stars) if m != film}
            cases.append(Case(user, film, profile, frozenset(movies)))
            keep[first + movies.index(film)] = False

    training = Ratings(ratings.users[keep], ratings.movies[keep], ratings.stars[keep])
    return development, test, training


def hit_and_ndcg(scores: np.ndarray, film: int, others: np.ndarray) -> tuple[float, float]:
    """Hit@10 and NDCG@10 of `film` against `others` (positions in `scores`), averaged over
    every way to break ties.

    Without this, films with equal scores (common: most films have no likes) would be ordered by
    whatever order the list happens to be in, which would bias the result.
    """
    target = scores[film]
    better = int(np.count_nonzero(scores[others] > target))
    tied = int(np.count_nonzero(scores[others] == target))
    # The film is equally likely to land at any place from better + 1 to better + tied + 1.
    places_in_top = range(better + 1, min(better + tied + 1, TOP) + 1)
    hit = len(places_in_top) / (tied + 1)
    ndcg = sum(1 / math.log2(place + 1) for place in places_in_top) / (tied + 1)
    return hit, ndcg


def interval95(rate: float, n: int) -> tuple[float, float]:
    """Wilson 95% interval for a proportion. Unlike rate ± 1.96·SE, it stays inside [0, 1]."""
    z = 1.96
    centre = (rate + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(rate * (1 - rate) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return centre - half, centre + half


def evaluate(cases: list[Case], scorer: Scorer, movies: np.ndarray, seed: int = SEED) -> dict:
    """Score `cases` with `scorer` over `movies`, the sorted array of every film's ID."""
    full, sampled = [], []
    for case in cases:
        scores = scorer(case.profile)
        unrated = np.ones(len(movies), dtype=bool)
        unrated[np.searchsorted(movies, sorted(case.rated))] = False
        others = np.flatnonzero(unrated)  # positions of the films the user has not rated
        film = int(np.searchsorted(movies, case.hidden))
        full.append(hit_and_ndcg(scores, film, others))
        picks = random.Random(f"{seed}:{case.user}:sample").sample(range(len(others)), SAMPLED)
        sampled.append(hit_and_ndcg(scores, film, others[picks]))

    n = len(cases)
    hit_rate = sum(hit for hit, _ in full) / n
    return {
        "users": n,
        "hit_rate": hit_rate,
        "hit_rate_95": interval95(hit_rate, n),
        "ndcg": sum(ndcg for _, ndcg in full) / n,
        "sampled_hit_rate": sum(hit for hit, _ in sampled) / n,
    }


def no_preference(movies: np.ndarray) -> Scorer:
    """Scores every film 0, so every film ties: the expected result of a random order."""
    zeros = np.zeros(len(movies))
    return lambda profile: zeros


def popularity(training: Ratings, movies: np.ndarray) -> Scorer:
    """Recommends the films the most users liked, the same for everyone."""
    liked = training.movies[training.stars >= LIKE]
    likes = np.bincount(liked, minlength=movies[-1] + 1)[movies].astype(float)
    return lambda profile: likes


def main():
    parser = argparse.ArgumentParser(description="Evaluate recommenders on MovieLens.")
    parser.add_argument("--dataset", choices=movielens.DATASETS, default="small")
    parser.add_argument(
        "--users", type=int, default=2000, help="users to sample per half (default: %(default)s)"
    )
    parser.add_argument(
        "--development", action="store_true", help="report on development users, for tuning"
    )
    args = parser.parse_args()
    dataset = movielens.DATASETS[args.dataset]

    ratings = movielens.load_ratings(dataset)
    movies = np.array(sorted(movielens.load_movie_ids(dataset)))
    development, test, training = split(ratings, users_per_half=args.users)
    cases, kind = (development, "Development") if args.development else (test, "Test")
    del ratings  # free the full copy; the training copy is all the models need
    neighbours = collaborative.build_neighbours(training, movies)
    models = {
        "random": no_preference(movies),
        "popularity": popularity(training, movies),
        "collaborative": collaborative.collaborative(neighbours, movies),
    }

    print(f"{kind} users: {len(cases)}. Films: {len(movies)}.\n")
    print(f"{'Model':<14} {'Hit rate@10 (95% interval)':<28} {'NDCG@10':<9} Sampled hit rate@10")
    for name, scorer in models.items():
        result = evaluate(cases, scorer, movies)
        low, high = result["hit_rate_95"]
        print(
            f"{name:<14} {result['hit_rate']:.3f} ({low:.3f} to {high:.3f}){'':<6} "
            f"{result['ndcg']:<9.3f} {result['sampled_hit_rate']:.3f}"
        )


if __name__ == "__main__":
    main()
