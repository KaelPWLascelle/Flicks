"""Tests for item-to-item collaborative filtering, on small made-up ratings."""

import numpy as np
import pytest

from recommender.collaborative import build_neighbours, collaborative
from recommender.movielens import Ratings

MOVIES = np.array([1, 2, 3, 4])


def as_ratings(rows):
    users, movies, stars = zip(*sorted(rows))
    return Ratings(
        np.array(users, np.int32), np.array(movies, np.int32), np.array(stars, np.float32)
    )


# Four users love films 1 and 2 and dislike film 3. Film 4 is rated by one of them only.
RATINGS = as_ratings(
    [(user, 1, 5.0) for user in range(1, 5)]
    + [(user, 2, 5.0) for user in range(1, 5)]
    + [(user, 3, 1.0) for user in range(1, 5)]
    + [(1, 4, 4.0)]
)


def similarity(neighbours, a, b):
    return neighbours[np.searchsorted(MOVIES, a), np.searchsorted(MOVIES, b)]


def test_films_rated_alike_are_neighbours_and_films_rated_oppositely_are_not():
    neighbours = build_neighbours(RATINGS, MOVIES)
    assert similarity(neighbours, 1, 2) > 0
    assert similarity(neighbours, 1, 3) == 0


def test_few_shared_raters_weaken_a_similarity():
    # Films 1 and 2 have identical ratings (cosine 1) from 4 shared raters: 1 × 4 / (4 + shrink).
    neighbours = build_neighbours(RATINGS, MOVIES, shrink=10)
    assert similarity(neighbours, 1, 2) == pytest.approx(4 / 14)
    assert build_neighbours(RATINGS, MOVIES, shrink=0)[0, 1] == pytest.approx(1)


def test_a_film_is_not_its_own_neighbour_and_keeps_at_most_k():
    neighbours = build_neighbours(RATINGS, MOVIES, k=1)
    assert np.all(neighbours.diagonal() == 0)
    assert max(np.diff(neighbours.indptr)) <= 1


def test_rating_a_film_well_raises_its_neighbours_and_rating_it_badly_lowers_them():
    score = collaborative(build_neighbours(RATINGS, MOVIES), MOVIES)
    film_2 = np.searchsorted(MOVIES, 2)
    assert score({1: 5.0})[film_2] > 0
    assert score({1: 1.0})[film_2] < 0
    assert score({1: 3.0})[film_2] == 0  # the midpoint says nothing either way


def test_films_no_rated_film_points_to_score_zero():
    score = collaborative(build_neighbours(RATINGS, MOVIES), MOVIES)
    assert score({1: 5.0})[np.searchsorted(MOVIES, 3)] == 0
