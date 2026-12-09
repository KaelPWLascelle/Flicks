# Baselines: random and popularity

Two recommenders every model has to beat, measured with `recommender/evaluation.py`
(leave-one-out: one film each test user rated 4 stars or more is hidden; see the module's docstring).

- **random**: no preference; every film ties.
- **popularity**: the films the most users rated 4 stars or more, the same list for everyone.

```sh
python -m recommender.evaluation                  # MovieLens latest-small
python -m recommender.evaluation --dataset 32m    # MovieLens 32M
```

## Results (test users, odd IDs)

| Dataset | Test users | Films | Model | Hit rate@10 (95% interval) | NDCG@10 | Sampled hit rate@10 |
|---|---:|---:|---|---|---:|---:|
| latest-small | 302 | 9,742 | random | 0.001 (0.000 to 0.015) | 0.000 | 0.099 |
| | | | popularity | 0.136 (0.102 to 0.179) | 0.078 | 0.794 |
| 32M | 2,000 | 87,585 | random | 0.000 (0.000 to 0.002) | 0.000 | 0.099 |
| | | | popularity | 0.131 (0.116 to 0.146) | 0.075 | 0.984 |

Run on December 9, 2026.

## What it shows

- Random lands where it should: 10 of 101 films make the top 10 in the sampled test (0.099).
- Popularity alone passes NFR-03 as worded (70% sampled hit rate) on both datasets. The sampled
  test is too easy to tell models apart, so we quote the full-catalogue hit rate and NDCG.
- On 32M, popularity's sampled score is near 1: among 87,585 films, 100 random ones are almost
  all obscure, so almost anything popular wins.
