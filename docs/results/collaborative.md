# Collaborative filtering

Item-to-item collaborative filtering (`recommender/collaborative.py`): films the same MovieLens
users rate alike are neighbours, and each film the user rated passes its rating to its
neighbours.

```sh
python -m recommender.evaluation                  # MovieLens latest-small
python -m recommender.evaluation --dataset 32m    # MovieLens 32M
```

## Results (test users, odd IDs)

| Dataset | Model | Hit rate@10 (95% interval) | NDCG@10 | Sampled hit rate@10 |
|---|---|---|---:|---:|
| latest-small (302 users, 9,742 films) | popularity | 0.136 (0.102 to 0.179) | 0.078 | 0.794 |
| | **collaborative** | **0.185 (0.146 to 0.233)** | **0.108** | 0.711 |
| 32M (2,000 users, 87,585 films) | popularity | 0.131 (0.116 to 0.146) | 0.075 | 0.984 |
| | **collaborative** | **0.199 (0.182 to 0.217)** | **0.119** | 0.813 |

Run on December 9, 2026. Random scores about 0 (see [baselines.md](baselines.md)).

- **On 32M, collaborative filtering beats popularity clearly**: 0.199 against 0.131, with 95%
  intervals that do not overlap. On latest-small it is ahead too, but the intervals overlap.
- Its sampled hit rate is lower than popularity's. The sampled test rewards any popular film
  (see [baselines.md](baselines.md)), so the full-catalogue figures are the ones to compare.
- It only scores films that one of the user's rated films has as a neighbour; every other film
  scores 0. Combining it with the content model and popularity is
  the next step.
- Coverage: 96% of 32M's films (99.7% of latest-small's) have neighbours.

## Speed and memory (8 GB Apple M2)

- Top 10 for a user with 40 ratings, over all 87,585 films of 32M: **2.6 ms** median, 3.6 ms
  at the 95th percentile (200 test users, their first 40 ratings each).
- Building the 32M neighbours takes about 4 minutes, once; a whole evaluation run takes 3.5
  minutes with a peak memory footprint of 2.9 GB. latest-small takes 2 seconds.

## Settings, chosen on development users (even IDs)

latest-small, 301 development users. Change one setting at a time from the chosen one (bold).

| Neighbours (K) | Shrink | Midpoint | Hit rate@10 | NDCG@10 |
|---:|---:|---:|---:|---:|
| **30** | **10** | **3.0** | **0.186** | **0.110** |
| 20 | 10 | 3.0 | 0.186 | 0.108 |
| 50 | 10 | 3.0 | 0.169 | 0.098 |
| 30 | 0 | 3.0 | 0.136 | 0.079 |
| 30 | 25 | 3.0 | 0.173 | 0.104 |
| 30 | 10 | 2.5 | 0.183 | 0.109 |
| 30 | 10 | 3.5 | 0.166 | 0.092 |

- **Shrink matters most.** Without it, films that one or two people rated alike look identical.
- **Midpoint 3.0** (the middle of the scale, as in the content model) lets a low rating count
  against a film's neighbours. 2.5 does as well; 3.5 does slightly worse.
- Two other designs were tried by temporary edits and dropped:
  - Averaging instead of summing (Σ similarity × rating / (Σ similarity + 1)): hit rate 0.146.
    It ranks a film with one weak neighbour almost as high as one with many strong ones.
  - Each film's length measured over shared raters only (Sarwar et al.'s exact formula): hit
    rate 0.120. It favours rarely rated films.

With 301 users a hit rate is only known to about ±0.04 (95%). Dropping shrink and the
shared-raters formula are clearly worse; the other settings are within that margin, so they are
sensible choices rather than finely tuned ones.
