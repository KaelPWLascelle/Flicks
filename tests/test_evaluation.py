"""Tests for MovieLens loading and the evaluation harness, on small made-up data (no download)."""

import math
import zipfile

import numpy as np
import pytest

from recommender import movielens
from recommender.evaluation import (
    MIN_LIKES,
    Case,
    evaluate,
    hit_and_ndcg,
    interval95,
    no_preference,
    popularity,
    split,
)
from recommender.movielens import Dataset, Ratings


def ratings_for(user, likes, others=()):
    """(user, movie, stars) rows: 5 stars for each liked film, 2 stars for the others."""
    return [(user, m, 5.0) for m in likes] + [(user, m, 2.0) for m in others]


def as_ratings(rows):
    users, movies, stars = zip(*sorted(rows))
    return Ratings(
        np.array(users, np.int32), np.array(movies, np.int32), np.array(stars, np.float32)
    )


def pairs(ratings):
    return set(zip(ratings.users.tolist(), ratings.movies.tolist()))


def test_split_hides_one_liked_film_per_user_and_keeps_it_out_of_training():
    ratings = as_ratings(ratings_for(1, range(1, 7), others=[50]) + ratings_for(2, range(10, 16)))
    development, test, training = split(ratings)

    cases = development + test
    assert len(cases) == 2
    for case in cases:
        assert case.hidden not in case.profile
        assert case.hidden in case.rated
        assert (case.user, case.hidden) not in pairs(training)
    assert len(training.users) == len(ratings.users) - 2


def test_split_skips_users_with_too_few_likes():
    development, test, _ = split(as_ratings(ratings_for(1, range(MIN_LIKES - 1))))
    assert development == test == []


def test_split_is_the_same_every_run_and_divides_users_by_id():
    ratings = as_ratings(ratings_for(1, range(1, 7)) + ratings_for(2, range(10, 16)))
    first, second = split(ratings), split(ratings)
    assert first[:2] == second[:2]
    development, test, _ = first
    assert [c.user for c in development] == [2]
    assert [c.user for c in test] == [1]


def test_split_samples_users_and_hides_ratings_only_for_them():
    rows = [row for user in range(1, 41) for row in ratings_for(user, range(1, 7))]
    ratings = as_ratings(rows)
    development, test, training = split(ratings, users_per_half=5)

    assert len(development) == len(test) == 5
    assert len(training.users) == len(ratings.users) - 10


def test_split_refuses_ratings_not_sorted_by_user():
    users, movies, stars = as_ratings(ratings_for(1, range(1, 7)) + ratings_for(2, range(1, 7)))
    with pytest.raises(ValueError, match="sorted"):
        split(Ratings(users[::-1].copy(), movies, stars))


def test_a_film_ranked_first_scores_one():
    scores = np.array([0.0, 0.0, 0.0, 1.0])
    assert hit_and_ndcg(scores, 3, np.array([0, 1, 2])) == (1.0, 1.0)


def test_a_film_ranked_below_the_top_ten_scores_zero():
    scores = np.array([1.0] * 20 + [0.0])  # film 20 is last of 21
    assert hit_and_ndcg(scores, 20, np.arange(20)) == (0.0, 0.0)


def test_ndcg_falls_with_the_place():
    scores = np.array([3.0, 2.0, 0.0, 1.0])  # film 3 is third
    hit, ndcg = hit_and_ndcg(scores, 3, np.array([0, 1, 2]))
    assert hit == 1.0
    assert ndcg == pytest.approx(1 / math.log2(4))


def test_ties_are_averaged_over_every_order():
    # Film 19 ties with 19 others: 20 equally likely places, 10 of them in the top 10.
    hit, _ = hit_and_ndcg(np.zeros(20), 19, np.arange(19))
    assert hit == pytest.approx(10 / 20)


def test_interval_stays_between_zero_and_one():
    low, high = interval95(0.0, 300)
    assert low == pytest.approx(0.0) and 0 < high < 0.02
    low, high = interval95(0.5, 300)
    assert low < 0.5 < high


MOVIES = np.arange(100, 300)  # a made-up catalogue of 200 film IDs
CASE = Case(user=1, hidden=107, profile={101: 5.0}, rated=frozenset({101, 107}))


def test_a_recommender_that_always_finds_the_film_scores_one():
    def finds_it(profile):
        scores = np.zeros(len(MOVIES))
        scores[107 - 100] = 1.0
        return scores

    result = evaluate([CASE], finds_it, MOVIES)
    assert result["hit_rate"] == result["ndcg"] == result["sampled_hit_rate"] == 1.0


def test_no_preference_gives_the_expected_random_result():
    result = evaluate([CASE], no_preference(MOVIES), MOVIES)
    assert result["hit_rate"] == pytest.approx(10 / 199)  # 198 unrated films and the hidden one
    assert result["sampled_hit_rate"] == pytest.approx(10 / 101)


def test_popularity_counts_only_likes():
    training = as_ratings([(1, 10, 5.0), (2, 10, 4.0), (3, 20, 2.0)])
    movies = np.array([10, 20, 30])
    assert popularity(training, movies)({}).tolist() == [2, 0, 0]


DATASET = Dataset("ml-test", md5="unused: the archive is already in place")


def write_archive(folder):
    with zipfile.ZipFile(folder / "ml-test.zip", "w") as archive:
        archive.writestr("ml-test/ratings.csv", "userId,movieId,rating,timestamp\n1,10,4.5,0\n2,20,3.0,0\n")
        archive.writestr("ml-test/movies.csv", "movieId,title,genres\n10,A,Drama\n20,B,Comedy\n")


def test_ratings_are_read_from_the_archive_then_from_the_cache(tmp_path):
    write_archive(tmp_path)
    first = movielens.load_ratings(DATASET, tmp_path)
    (tmp_path / "ml-test.zip").unlink()  # the second load must not need the archive
    second = movielens.load_ratings(DATASET, tmp_path)

    for ratings in (first, second):
        assert ratings.users.tolist() == [1, 2]
        assert ratings.movies.tolist() == [10, 20]
        assert ratings.stars.tolist() == [4.5, 3.0]


def test_movie_ids_are_read_from_the_archive(tmp_path):
    write_archive(tmp_path)
    assert movielens.load_movie_ids(DATASET, tmp_path) == [10, 20]


def test_download_refuses_a_file_that_does_not_match_the_checksum(tmp_path, monkeypatch):
    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            pass

        def raise_for_status(self):
            pass

        def iter_content(self, chunk_size):
            yield b"not the real archive"

    monkeypatch.setattr(movielens.requests, "get", lambda url, stream, timeout: FakeResponse())
    with pytest.raises(ValueError, match="checksum"):
        movielens.download(movielens.DATASETS["small"], tmp_path)
    assert list(tmp_path.iterdir()) == []  # nothing half-downloaded is left behind
