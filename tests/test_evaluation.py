"""Tests for the offline evaluation harness, on small made-up ratings (no download)."""

import math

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
from recommender.movielens import Rating


def ratings_for(user, likes, others=()):
    return [Rating(user, m, 5.0) for m in likes] + [Rating(user, m, 2.0) for m in others]


def test_split_hides_one_liked_film_per_user_and_keeps_it_out_of_training():
    ratings = ratings_for(1, range(1, 7), others=[50]) + ratings_for(2, range(10, 16))
    development, test, training = split(ratings)

    cases = development + test
    assert len(cases) == 2
    for case in cases:
        assert case.hidden not in case.profile
        assert case.hidden in case.rated
        assert (case.user, case.hidden) not in {(r.user, r.movie) for r in training}
    assert len(training) == len(ratings) - 2


def test_split_skips_users_with_too_few_likes():
    ratings = ratings_for(1, range(MIN_LIKES - 1))
    development, test, _ = split(ratings)
    assert development == test == []


def test_split_is_the_same_every_run_and_divides_users_by_id():
    ratings = ratings_for(1, range(1, 7)) + ratings_for(2, range(10, 16))
    assert split(ratings) == split(ratings)
    development, test, _ = split(ratings)
    assert [c.user for c in development] == [2]
    assert [c.user for c in test] == [1]


def test_a_film_ranked_first_scores_one():
    assert hit_and_ndcg({7: 1.0}, 7, [1, 2, 3]) == (1.0, 1.0)


def test_a_film_ranked_below_the_top_ten_scores_zero():
    scores = {m: 1.0 for m in range(20)}
    assert hit_and_ndcg(scores, 99, list(range(20))) == (0.0, 0.0)


def test_ndcg_falls_with_the_place():
    scores = {1: 3.0, 2: 2.0, 7: 1.0}  # film 7 is third
    hit, ndcg = hit_and_ndcg(scores, 7, [1, 2, 3])
    assert hit == 1.0
    assert ndcg == pytest.approx(1 / math.log2(4))


def test_ties_are_averaged_over_every_order():
    # Film 7 ties with 19 others: 20 equally likely places, 10 of them in the top 10.
    hit, _ = hit_and_ndcg({}, 7, list(range(19)))
    assert hit == pytest.approx(10 / 20)


def test_interval_stays_between_zero_and_one():
    low, high = interval95(0.0, 300)
    assert low == pytest.approx(0.0) and 0 < high < 0.02
    low, high = interval95(0.5, 300)
    assert low < 0.5 < high


def test_a_recommender_that_always_finds_the_film_scores_one():
    case = Case(user=1, hidden=7, profile={1: 5.0}, rated=frozenset({1, 7}))
    result = evaluate([case], lambda profile: {7: 1.0}, movies=list(range(200)))
    assert result["hit_rate"] == result["ndcg"] == result["sampled_hit_rate"] == 1.0


def test_no_preference_gives_the_expected_random_result():
    case = Case(user=1, hidden=7, profile={1: 5.0}, rated=frozenset({1, 7}))
    result = evaluate([case], no_preference, movies=list(range(200)))
    assert result["sampled_hit_rate"] == pytest.approx(10 / 101)


def test_popularity_counts_only_likes():
    training = [Rating(1, 10, 5.0), Rating(2, 10, 4.0), Rating(3, 20, 2.0)]
    scores = popularity(training)({})
    assert scores[10] == 2
    assert scores[20] == 0


def test_download_refuses_a_file_that_does_not_match_the_checksum(tmp_path, monkeypatch):
    class FakeResponse:
        content = b"not the real archive"

        def raise_for_status(self):
            pass

    monkeypatch.setattr(movielens.requests, "get", lambda url, timeout: FakeResponse())
    with pytest.raises(ValueError, match="checksum"):
        movielens.download(tmp_path)
