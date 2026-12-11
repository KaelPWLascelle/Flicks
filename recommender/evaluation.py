"""Offline evaluation of recommenders on MovieLens, by leave-one-out (NFR-03).

    python -m recommender.evaluation [--data FOLDER]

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
- Users with an even ID are for development (tuning a model); results are reported on odd IDs.
"""

import argparse
import math
import random
from collections import Counter, defaultdict
from collections.abc import Callable
from pathlib import Path
from typing import NamedTuple

from recommender import movielens
from recommender.movielens import Rating

LIKE = 4.0
MIN_LIKES = 5
TOP = 10
SAMPLED = 100
SEED = 4907

# A recommender takes one user's ratings ({movie: stars}) and returns {movie: score}, higher
# meaning more recommended. Films it leaves out score 0.
Scorer = Callable[[dict[int, float]], dict[int, float]]


class Case(NamedTuple):
    user: int
    hidden: int  # the liked film the recommender has to find
    profile: dict[int, float]  # the user's other ratings, which the recommender sees
    rated: frozenset[int]  # every film the user rated, the hidden one included


def split(ratings: list[Rating], seed: int = SEED):
    """Return (development cases, test cases, training ratings without any hidden rating)."""
    by_user = defaultdict(list)
    for rating in ratings:
        by_user[rating.user].append(rating)

    development, test, hidden = [], [], set()
    for user, rows in sorted(by_user.items()):
        likes = sorted(r.movie for r in rows if r.stars >= LIKE)
        if len(likes) < MIN_LIKES:
            continue
        film = random.Random(f"{seed}:{user}").choice(likes)
        profile = {r.movie: r.stars for r in rows if r.movie != film}
        case = Case(user, film, profile, frozenset(r.movie for r in rows))
        (development if user % 2 == 0 else test).append(case)
        hidden.add((user, film))

    training = [r for r in ratings if (r.user, r.movie) not in hidden]
    return development, test, training


def hit_and_ndcg(scores: dict[int, float], film: int, others: list[int]) -> tuple[float, float]:
    """Hit@10 and NDCG@10 of `film` against `others`, averaged over every way to break ties.

    Without this, films with equal scores (common: most films have no likes) would be ordered by
    whatever order the list happens to be in, which would bias the result.
    """
    target = scores.get(film, 0.0)
    better = sum(scores.get(m, 0.0) > target for m in others)
    tied = sum(scores.get(m, 0.0) == target for m in others)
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


def evaluate(cases: list[Case], scorer: Scorer, movies: list[int], seed: int = SEED) -> dict:
    full, sampled = [], []
    for case in cases:
        scores = scorer(case.profile)
        unrated = [m for m in movies if m not in case.rated]
        full.append(hit_and_ndcg(scores, case.hidden, unrated))
        negatives = random.Random(f"{seed}:{case.user}:sample").sample(unrated, SAMPLED)
        sampled.append(hit_and_ndcg(scores, case.hidden, negatives))

    n = len(cases)
    hit_rate = sum(hit for hit, _ in full) / n
    return {
        "users": n,
        "hit_rate": hit_rate,
        "hit_rate_95": interval95(hit_rate, n),
        "ndcg": sum(ndcg for _, ndcg in full) / n,
        "sampled_hit_rate": sum(hit for hit, _ in sampled) / n,
    }


def no_preference(profile: dict[int, float]) -> dict[int, float]:
    """Scores nothing, so every film ties: the expected result of a random order."""
    return {}


def popularity(training: list[Rating]) -> Scorer:
    """Recommends the films the most users liked, the same for everyone."""
    likes = Counter(r.movie for r in training if r.stars >= LIKE)
    return lambda profile: likes


def main():
    parser = argparse.ArgumentParser(description="Evaluate recommenders on MovieLens.")
    parser.add_argument("--data", type=Path, help="folder with ratings.csv and movies.csv")
    folder = parser.parse_args().data or movielens.download()

    ratings = movielens.load_ratings(folder)
    movies = sorted(movielens.load_movie_ids(folder))
    _, test, training = split(ratings)
    models = {"random": no_preference, "popularity": popularity(training)}

    print(f"Test users: {len(test)}. Films: {len(movies)}.\n")
    print(f"{'Model':<12} {'Hit rate@10 (95% interval)':<28} {'NDCG@10':<9} Sampled hit rate@10")
    for name, scorer in models.items():
        result = evaluate(test, scorer, movies)
        low, high = result["hit_rate_95"]
        print(
            f"{name:<12} {result['hit_rate']:.3f} ({low:.3f} to {high:.3f}){'':<6} "
            f"{result['ndcg']:<9.3f} {result['sampled_hit_rate']:.3f}"
        )


if __name__ == "__main__":
    main()
