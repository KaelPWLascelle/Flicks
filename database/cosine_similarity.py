"""
Content-based media recommender for flicks.db using cosine similarity.

How it works:
1. Every title becomes a vector of features (genres, keywords, director,
   cast, production countries, original language, release era, runtime and
   plot words). Rare features get a higher weight (IDF), and each feature
   group is normalized so a title with 30 keywords doesn't drown out its
   genres.
2. Each unrated title is compared (cosine similarity) against every title the
   user has rated. Its score has two parts:
   - a predicted rating from the rated titles it most resembles, and
   - a bonus for how closely it matches the user's TOP-rated titles
     (so near-clones of 5-star favorites rise to the top).
3. The top N are picked one at a time, with small penalties for repeating a
   genre or leaning on a favorite that has already been used, so the list
   covers different favorites instead of piling into one.

For testing:
>>> from recommender import recommend_movies
>>> recommend_movies(1)
"""

import math
import re
import sqlite3
from collections import defaultdict
from itertools import combinations

import numpy as np

DB_PATH = "flicks.db"

# How much each kind of feature matters (each group is normalized first, so
# these really are relative weights).
# set a weight to 0 to turn a group off.
FEATURE_WEIGHTS = {
    "genre": 1.0,
    "director": 0.5,
    "keyword": 0.75,
    "actor": 0.4,
    "country": 0.4,    #Media production countries
    "language": 0.4,   #original_language
    "era": 0.4,        #release_date (era as in a set of years)
    "runtime": 0.2,    
    "plot": 0.4,       # words from overview
}

# These groups are dominated by a few very common values ("en", "US"). If they
# were normalized like the others, every English title would match every other
# English title at full strength. Instead their values keep their IDF, so a
# match on a rare language or country counts for a lot and a match on "en" or
# "US" counts for very little.
IDF_SCALED_GROUPS = {"language", "country", "era", "runtime"}

#Words that appear in more than this share of titles say almost nothing about a plot ("story", "life"), and they make unrelated titles look alike, so they are dropped from that group. (Never fewer than 5 titles, for small databases.)
MAX_DOC_FRACTION = {"plot": 0.15}

#Hub correction. a rated title that shares alot of similarities with everything is set to not actually display a shared relation to them all.
# 0 = off, 1 = full correction.
HUBNESS_CORRECTION = 1.0


ERA_YEARS = 5
RUNTIME_MINUTES = 20
NEIGHBOR_BUCKET_STRENGTH = 0.5 #The strength on how close a year in eras relate

#Very common words that say nothing about a plot. Skipped for the "plot" group.
STOPWORDS = frozenset("""
    a about above after again all also am an and any are as at be because been
    before being below between both but by can could did do does doing down
    during each few for from further had has have having he her here hers him
    his how i if in into is it its just me more most my no nor not now of off
    on once only or other our out over own same she should so some such than
    that the their theirs them then there these they this those through to too
    under until up very was we were what when where which while who whom why
    will with would you your yours one two three first new when after into
    their his her has been out up who
""".split())

#Features that appear in fewer movies than this can never match another movie, so they are dropped (this also keeps the matrix small)
MIN_FEATURE_COUNT = 2

#Used as the "neutral" rating if every rating a user gave is identical.
NEUTRAL_RATING = 2.5

#How many of the most similar rated titles decide a candidate's score.
NEIGHBORS = 10

# Ratings are measured from this midpoint, not from the user's own average. (Measuring from an average like 3.7 makes every 2-star count far more than a 4-star counts, so a few duds drag a whole area down.)
RATING_MIDPOINT = 3.0

#Dislikes count for this fraction of what likes do. Below 1.0, a few low ratings can't cancel out many high ones.
DISLIKE_WEIGHT = 0.6

#Neighbors are weighted by similarity ** this power, so the closest matches dominate and loosely similar titles barely count. 1 = plain similarity.
SIMILARITY_POWER = 2

#Pulls predictions toward RATING_MIDPOINT when a candidate isn't very similar to anything rated. Higher = more cautious.
SIMILARITY_SHRINKAGE = 0.3

# A rated title "loves" strongly only if it is near the top of the scale:
#   love = ((rating - LOVE_FLOOR) / (5 - LOVE_FLOOR)) ** LOVE_POWER, 0 to 1.
# With the defaults: 5 stars = 1.0, 4.5 = 0.67, 4 = 0.33, 3.5 or less = 0.
# (LOVE_POWER was 2, which gave 4.5 = 0.44 and 4 = 0.11, so only the few
# 5-star titles really counted. At 1, 4 and 4.5 star titles boost too.)
LOVE_FLOOR = 4
LOVE_POWER = 1

# A candidate gets   FAVORITE_WEIGHT * (average of its FAVORITE_TOP_K highest
# love * similarity values)   added to its predicted rating.
# Using the average of the top few instead of only the best one means a title
# close to SEVERAL favorites beats a near-copy of a single favorite.
# FAVORITE_TOP_K = 1 is the old behavior (best match only).
# Raise FAVORITE_WEIGHT to make your top-rated titles count even more.
FAVORITE_WEIGHT = 3.0
FAVORITE_TOP_K = 3

# Each candidate is linked to the favorite it matches best. Once a pick has
# used up a favorite, later picks linked to that same favorite lose this many
# points per earlier pick, so different favorites each get represented.
FAVORITE_REPEAT_PENALTY = 1.0

# Titles in a language you rarely like lose up to LANGUAGE_PENALTY points. The
# penalty shrinks linearly to 0 as the number of titles you've LIKED (rated
# LANGUAGE_LIKED_RATING or higher) in that language reaches LANGUAGE_FULL_COUNT.
# So a language you clearly enjoy (e.g. 8 liked anime) is never penalized.
# Needs Media.original_language; titles with no language data are not penalized.
LANGUAGE_PENALTY = 1.0
LANGUAGE_LIKED_RATING = 3.5
LANGUAGE_FULL_COUNT = 5
# The language preference is only used if at least this share of the user's
# rated titles have a language recorded (otherwise English would look "unseen").
LANGUAGE_MIN_COVERAGE = 0.8

# Movies shorter than this many minutes (shorts, TV specials) are never
# recommended. Titles with no runtime recorded are kept. TV shows are not
# filtered, since their runtime is per episode. 0 = off.
MIN_RUNTIME = 60

# Uses TMDB's vote_average (0-10) and vote_count (Media columns), combined like
# IMDb's weighted rating so titles with few votes stay near the average:
#   quality = (v / (v + m)) * vote_average + (m / (v + m)) * C
# v = the title's vote count, m = QUALITY_MIN_VOTES, C = the average
# vote_average of every title in the database.
QUALITY_MIN_VOTES = 200
# Each point of quality above or below C adds or removes this many stars.
# Kept small so the list doesn't just become the most acclaimed titles.
QUALITY_WEIGHT = 0.25
# Titles whose quality is below this are never recommended. 0 = off.
MIN_QUALITY = 5.5

# Titles scoring below this are only recommended if there aren't enough
# better ones.
MIN_SCORE = 4

# "spread" mode: each time a genre has already been picked, the next
# candidate containing it loses this many stars (based on the candidate's most
# repeated genre), so the list spreads out instead of piling into one genre.
# Averaging over all of a candidate's genres let one genre (e.g. Animation)
# repeat 5 times, because its other genres had not been picked yet.
GENRE_REPEAT_PENALTY = 0.25

# When filling a genre-pair slot, candidates are ranked by predicted rating
# minus these penalties (in stars), so the title that best FITS the pair wins
# over a title that merely has the pair among many other genres.
PARTIAL_MATCH_PENALTY = 0.5  # per pair genre the candidate lacks
EXTRA_GENRE_PENALTY = 0.1    # per genre the candidate has beyond the pair

# Stops a genre pair with a single 5-star movie from outranking a pair with
# many consistently good ratings. Higher = needs more evidence.
PAIR_SHRINKAGE = 1.0


def _bucket_tokens(kind, value, size):
    """
    Soft bins for a number: its own bucket counts fully and the buckets either
    side count NEIGHBOR_BUCKET_STRENGTH, so nearby values still partly match.
    """
    if value is None or value <= 0:
        return {}
    bucket = int(value // size) * size
    return {
        f"{kind}:{bucket}": 1.0,
        f"{kind}:{bucket - size}": NEIGHBOR_BUCKET_STRENGTH,
        f"{kind}:{bucket + size}": NEIGHBOR_BUCKET_STRENGTH,
    }


def _plot_tokens(overview):
    """Words from a plot summary, each valued 1 + log(times it appears)."""
    if not overview:
        return {}
    counts = defaultdict(int)
    for word in re.findall(r"[a-z]{3,}", overview.lower()):
        if word not in STOPWORDS:
            counts[word] += 1
    return {f"plot:{word}": 1.0 + math.log(n) for word, n in counts.items()}


def load_movie_tokens(connection, media_type=None):
    """
    media_type: "movie" or "tv" to load only that kind of title, or None for all.

    Returns:
        titles: {media_id: title}
        tokens: {media_id: {"genre:Action": 1.0, "country:US": 1.0, ...}}
                (each value is how strongly the title has that feature)
    """
    titles = {}
    tokens = defaultdict(dict)

    sql = """
        SELECT media_id, title, director, original_language,
               release_date, runtime, overview
        FROM Media
    """
    params = ()
    if media_type is not None:
        sql += " WHERE media_type = ?"
        params = (media_type,)

    for (media_id, title, director, language,
         release_date, runtime, overview) in connection.execute(sql, params):
        titles[media_id] = title
        if director:
            tokens[media_id][f"director:{director}"] = 1.0
        if language:
            tokens[media_id][f"language:{language}"] = 1.0

        try:
            year = int(release_date[:4]) if release_date else None
        except ValueError:
            year = None
        tokens[media_id].update(_bucket_tokens("era", year, ERA_YEARS))
        tokens[media_id].update(_bucket_tokens("runtime", runtime, RUNTIME_MINUTES))
        tokens[media_id].update(_plot_tokens(overview))

    queries = {
        "genre": """
            SELECT mg.media_id, g.genre_name
            FROM MediaGenres mg JOIN Genres g ON g.genre_id = mg.genre_id
        """,
        "keyword": """
            SELECT mk.media_id, k.keyword
            FROM MediaKeywords mk JOIN Keywords k ON k.keyword_id = mk.keyword_id
        """,
        "actor": """
            SELECT c.media_id, a.actor_name
            FROM MediaCast c JOIN Actors a ON a.actor_id = c.actor_id
        """,
        "country": """
            SELECT media_id, country_code
            FROM MediaProductionCountries
        """,
    }
    for kind, sql in queries.items():
        for media_id, value in connection.execute(sql):
            tokens[media_id][f"{kind}:{value}"] = 1.0

    return titles, tokens


def build_feature_matrix(titles, tokens, weights=None):
    """
    Builds a (num_titles x num_features) matrix whose rows are unit length,
    so the dot product of two rows is their cosine similarity.

    weights: {group: weight}; defaults to FEATURE_WEIGHTS. A group with weight
             0 (or missing) is left out entirely.

    Returns:
        matrix: np.ndarray (float32)
        media_ids: list mapping row index -> media_id
        feature_names: list mapping column index -> feature name
    """
    weights = FEATURE_WEIGHTS if weights is None else weights
    media_ids = sorted(titles)
    n_titles = len(media_ids)

    # Document frequency of each feature
    doc_freq = defaultdict(int)
    for media_id in media_ids:
        for name in tokens.get(media_id, {}):
            doc_freq[name] += 1

    def keep(name, count):
        if count < MIN_FEATURE_COUNT:
            return False
        limit = MAX_DOC_FRACTION.get(name.split(":", 1)[0])
        return limit is None or count <= max(limit * n_titles, 5)

    feature_names = sorted(t for t, c in doc_freq.items() if keep(t, c))
    feature_index = {name: i for i, name in enumerate(feature_names)}

    matrix = np.zeros((n_titles, len(feature_names)), dtype=np.float32)

    for row, media_id in enumerate(media_ids):
        for name, strength in tokens.get(media_id, {}).items():
            col = feature_index.get(name)
            if col is not None:
                idf = math.log((n_titles + 1) / (doc_freq[name] + 1)) + 1
                matrix[row, col] = strength * idf

    # Apply each group's weight. Most groups are normalized per title first;
    # IDF_SCALED_GROUPS keep their IDF (scaled so the rarest possible value is 1).
    kinds = np.array([name.split(":", 1)[0] for name in feature_names])
    max_idf = math.log(n_titles + 1) + 1
    for kind in sorted(set(kinds.tolist())):
        mask = kinds == kind
        weight = weights.get(kind, 0.0)
        block = matrix[:, mask]
        if weight == 0:
            matrix[:, mask] = 0
        elif kind in IDF_SCALED_GROUPS:
            matrix[:, mask] = block / max_idf * weight
        else:
            norms = np.linalg.norm(block, axis=1, keepdims=True)
            norms[norms == 0] = 1
            matrix[:, mask] = block / norms * weight

    # Unit-length rows -> dot product == cosine similarity
    row_norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    row_norms[row_norms == 0] = 1
    matrix /= row_norms

    return matrix, media_ids, feature_names


def load_user_ratings(connection, user_id, media_type=None):
    """
    Returns {media_id: rating} for titles the user has rated.
    media_type: "movie" or "tv" to include only that kind, or None for all.
    """
    sql = """
        SELECT ur.media_id, ur.rating
        FROM UserRatings ur JOIN Media m ON m.media_id = ur.media_id
        WHERE ur.user_id = ? AND ur.rating IS NOT NULL
    """
    params = [user_id]
    if media_type is not None:
        sql += " AND m.media_type = ?"
        params.append(media_type)
    rows = connection.execute(sql, params).fetchall()
    return {media_id: rating for media_id, rating in rows}


def rating_votes(values):
    """How far each rating is from RATING_MIDPOINT (dislikes scaled down)."""
    votes = values - RATING_MIDPOINT
    return np.where(votes < 0, votes * DISLIKE_WEIGHT, votes)


def predict_from_similarities(sims, votes):
    """
    Predicted rating for every row of sims (titles x rated titles): the
    NEIGHBORS most similar rated titles vote, weighted by similarity **
    SIMILARITY_POWER, pulled toward RATING_MIDPOINT by SIMILARITY_SHRINKAGE.
    """
    k = min(NEIGHBORS, sims.shape[1])
    nearest = np.argpartition(-sims, k - 1, axis=1)[:, :k]
    top_sims = np.take_along_axis(sims, nearest, axis=1)
    weights = top_sims ** SIMILARITY_POWER

    return RATING_MIDPOINT + (weights * votes[nearest]).sum(axis=1) / (
        weights.sum(axis=1) + SIMILARITY_SHRINKAGE
    )


def love_weights(values):
    """0..1 for each rating: 5 stars = 1, falling to 0 at LOVE_FLOOR."""
    return np.clip((values - LOVE_FLOOR) / (5.0 - LOVE_FLOOR), 0, 1) ** LOVE_POWER


def hub_adjusted_similarities(sims, rated_rows, hubness=None):
    """
    Corrects for "hub" titles that look somewhat similar to everything.

    sims: (all titles x rated titles) cosine similarities
    rated_rows: for each column of sims, the row of that same title
    hubness: strength 0..1 (default HUBNESS_CORRECTION)

    A rated title's "typical" similarity is its average similarity to every
    OTHER title in the database. That is subtracted (and the result rescaled so
    a perfect match is still 1), and anything at or below typical becomes 0.

    Returns (adjusted sims, typical similarity per rated title)
    """
    h = HUBNESS_CORRECTION if hubness is None else hubness
    n = sims.shape[0]
    own = sims[rated_rows, np.arange(len(rated_rows))]
    typical = (sims.sum(axis=0) - own) / max(n - 1, 1)
    if h <= 0:
        return sims, typical

    shift = np.clip(typical * h, 0.0, 0.9)
    return np.maximum((sims - shift) / (1.0 - shift), 0.0), typical


def score_candidates(matrix, media_ids, ratings):
    """
    Predicts how much the user would like every title.

    For each title, finds the NEIGHBORS rated titles it is most similar to
    (cosine similarity). Each neighbor "votes" with how far its rating is from
    RATING_MIDPOINT (dislikes scaled by DISLIKE_WEIGHT), weighted by
    similarity ** SIMILARITY_POWER:

        RATING_MIDPOINT + sum(weight * vote) / (sum(weight) + SIMILARITY_SHRINKAGE)

    Titles unlike anything rated stay near RATING_MIDPOINT.

    Similarities are hub-corrected first (see hub_adjusted_similarities).

    Returns (predicted, sims, rated_ids, mean_rating, raw_sims)
        predicted: predicted rating per row of the matrix
        sims: (num_titles x num_rated) hub-corrected similarities
        rated_ids: media_ids matching the columns of sims
        mean_rating: the user's average rating (for display)
        raw_sims: the same grid before the correction (for display)
    """
    row_of = {m: i for i, m in enumerate(media_ids)}
    rated_ids = [m for m in ratings if m in row_of]
    rated_rows = np.array([row_of[m] for m in rated_ids])
    values = np.array([ratings[m] for m in rated_ids], dtype=np.float32)

    votes = rating_votes(values)

    raw_sims = matrix @ matrix[rated_rows].T  # cosine, thanks to unit rows
    sims, _ = hub_adjusted_similarities(raw_sims, rated_rows)

    predicted = predict_from_similarities(sims, votes)
    return np.clip(predicted, 0.5, 5.0), sims, rated_ids, float(values.mean()), raw_sims


def top_k_mean(weighted, k=None):
    """
    Per row, the average of the k highest values (k defaults to FAVORITE_TOP_K).
    If there are fewer than k columns, all of them are averaged.
    """
    k = FAVORITE_TOP_K if k is None else k
    k = max(1, min(k, weighted.shape[1]))
    top = np.partition(weighted, -k, axis=1)[:, -k:]
    return top.mean(axis=1)


def favorite_affinity(sims, rated_ids, ratings):
    """
    How closely each title matches the user's highest-rated titles.

    Returns (affinity, anchors, love)
        affinity: per title, the average of its FAVORITE_TOP_K highest
                  love * similarity values
        anchors: per title, the column (index into rated_ids) of the favorite
                 it matches best, or -1 if it matches none
        love: per rated title, 0..1 (see LOVE_FLOOR / LOVE_POWER)
    """
    values = np.array([ratings[m] for m in rated_ids], dtype=np.float32)
    love = love_weights(values)

    weighted = sims * love
    anchors = weighted.argmax(axis=1)
    best = weighted[np.arange(len(weighted)), anchors]
    anchors = np.where(best > 0, anchors, -1)  # still linked to the single best favorite
    affinity = top_k_mean(weighted)
    return affinity, anchors, love


def explain(sims_row, love, rated_ids, ratings, titles, top_n=3, shown_row=None):
    """
    Returns (loved, warnings):
        loved: the titles you rated LIKED_AT_LEAST or higher that this pick is
               closest to (closest first, not highest-rated first, so the
               reasons differ from pick to pick)
        warnings: low-rated titles it is also close to

    sims_row: hub-corrected similarities (used to decide what supports the pick)
    shown_row: plain cosine similarities to print (defaults to sims_row)
    """
    shown_row = sims_row if shown_row is None else shown_row

    def describe(i):
        return (f"{titles[rated_ids[i]]} "
                f"({ratings[rated_ids[i]]:g}\u2605, sim {shown_row[i]:.2f})")

    liked = np.array([ratings[m] >= LIKED_AT_LEAST for m in rated_ids])
    support = np.where(liked, sims_row, 0.0)
    by_love = np.argsort(support)[::-1][:top_n]
    strongest = support[by_love[0]] if len(by_love) else 0
    loved = [
        describe(i) for i in by_love
        if support[i] > 0 and support[i] >= 0.3 * strongest  # skip weak matches
    ]

    close = np.argsort(sims_row)[::-1][:5]
    warnings = [
        describe(i) for i in close
        if ratings[rated_ids[i]] <= 2.5 and shown_row[i] >= 0.3
    ]
    return loved, warnings


def load_movie_genres(connection):
    """Returns {media_id: [genre names]}."""
    genres = defaultdict(list)
    for media_id, genre in connection.execute(
        """
        SELECT mg.media_id, g.genre_name
        FROM MediaGenres mg JOIN Genres g ON g.genre_id = mg.genre_id
        """
    ):
        genres[media_id].append(genre)
    return genres


def load_languages(connection):
    """Returns {media_id: original_language code}, or {} if the column is missing."""
    try:
        return {
            media_id: language
            for media_id, language in connection.execute(
                "SELECT media_id, original_language FROM Media"
            )
            if language
        }
    except sqlite3.OperationalError:  # column not added yet
        return {}


def load_quality_info(connection):
    """
    Returns {media_id: (runtime, vote_average, vote_count)}, or {} if the vote
    columns are missing (an older database).
    """
    try:
        return {
            media_id: (runtime, vote_average, vote_count)
            for media_id, runtime, vote_average, vote_count in connection.execute(
                "SELECT media_id, runtime, vote_average, vote_count FROM Media"
            )
        }
    except sqlite3.OperationalError:  # columns not added yet
        return {}


def quality_scores(media_ids, info):
    """
    Weighted TMDB rating per title (see QUALITY_MIN_VOTES), aligned with
    media_ids. Titles with no votes get the database average C.

    Returns (quality, C), or (None, None) if there is no vote data at all.
    """
    voted = [
        (avg, count) for _, avg, count in info.values()
        if avg is not None and count
    ]
    if not voted:
        return None, None

    c = float(np.mean([avg for avg, _ in voted]))
    m = QUALITY_MIN_VOTES
    quality = np.full(len(media_ids), c, dtype=np.float32)
    for row, media_id in enumerate(media_ids):
        _, avg, count = info.get(media_id, (None, None, None))
        if avg is not None and count:
            quality[row] = (count / (count + m)) * avg + (m / (count + m)) * c
    return quality, c


def language_penalties(media_ids, ratings, languages):
    """
    Per-title penalty for original languages the user doesn't tend to like.

    Returns (penalties, liked_counts, active)
        penalties: array aligned with media_ids
        liked_counts: {language: number of titles rated >= LANGUAGE_LIKED_RATING}
        active: False if there isn't enough language data to use the feature
    """
    penalties = np.zeros(len(media_ids), dtype=np.float32)
    liked = defaultdict(int)

    known = sum(1 for m in ratings if m in languages)
    if not languages or known < LANGUAGE_MIN_COVERAGE * len(ratings):
        if languages:
            print(f"Note: original language is known for only {known} of "
                  f"{len(ratings)} rated titles, so the language preference "
                  f"was skipped (backfill the missing languages to use it).")
        return penalties, liked, False

    for media_id, rating in ratings.items():
        language = languages.get(media_id)
        if language and rating >= LANGUAGE_LIKED_RATING:
            liked[language] += 1

    for row, media_id in enumerate(media_ids):
        language = languages.get(media_id)
        if language:
            share = min(1.0, liked[language] / LANGUAGE_FULL_COUNT)
            penalties[row] = LANGUAGE_PENALTY * (1.0 - share)

    return penalties, liked, True


def genre_pairs(genre_list):
    """
    All unordered genre pairs of a movie, e.g. [Action, Sci-Fi, Drama] ->
    (Action, Drama), (Action, Sci-Fi), (Drama, Sci-Fi).
    A movie with a single genre uses that genre alone as its "pair".
    """
    unique = sorted(set(genre_list))
    if len(unique) >= 2:
        return list(combinations(unique, 2))
    return [tuple(unique)] if unique else []


def rank_genre_pairs(ratings, genres):
    """
    Scores each genre pair by how much the user likes it, using ONLY the
    user's ratings (nothing about what is available to recommend).

    A pair's affinity is the sum of (rating - user's mean) over the user's
    rated titles containing that pair, divided by (count + PAIR_SHRINKAGE).

    Returns [(pair, affinity, rated_count)] for the positive pairs, best first.
    """
    media_ids = list(ratings)
    values = np.array([ratings[m] for m in media_ids], dtype=float)

    weights = values - values.mean()
    if np.allclose(weights, 0):
        weights = values - NEUTRAL_RATING

    sums = defaultdict(float)
    counts = defaultdict(int)
    for media_id, weight in zip(media_ids, weights):
        for pair in genre_pairs(genres.get(media_id, [])):
            sums[pair] += weight
            counts[pair] += 1

    ranked = [
        (pair, sums[pair] / (counts[pair] + PAIR_SHRINKAGE), counts[pair])
        for pair in sums
        if sums[pair] > 0
    ]
    ranked.sort(key=lambda item: item[1], reverse=True)
    return ranked


def pair_fit_score(score, candidate_genres, pair):
    """
    A candidate's predicted rating adjusted for how well it fits a genre pair.
    Returns None if it shares no genre with the pair.
    """
    candidate_genres = set(candidate_genres)
    overlap = len(candidate_genres & set(pair))
    if overlap == 0:
        return None
    extra = max(0, len(candidate_genres) - len(pair))
    return (
        score
        - PARTIAL_MATCH_PENALTY * (len(pair) - overlap)
        - EXTRA_GENRE_PENALTY * extra
    )


def pick_by_genre_pairs(candidates, media_ids, genres, ranked_pairs, n,
                        min_score=0.0, debug=False):
    """
    Step 1 (taste only): the slots are the user's liked genre pairs, best
    first. If n is larger than the number of pairs it wraps around and goes
    through them again, starting from the most liked.

    Step 2 (availability): each slot gets the best available unrated title
    for its pair (see pair_fit_score), never the same title twice. If nothing
    contains the whole pair, the closest partial match is used.

    candidates: [(row, score)] of unrated titles
    ranked_pairs: [(pair, affinity, rated_count)] from rank_genre_pairs
    min_score: titles predicted below this are not used for pair slots (they
               are only used to top up at the end).
    Returns [(row, score, pair_label)]
    """
    eligible = [(row, score) for row, score in candidates if score >= min_score]

    pool = {}
    for pair, _, _ in ranked_pairs:
        options = []
        for row, score in eligible:
            fit = pair_fit_score(score, genres.get(media_ids[row], []), pair)
            if fit is not None:
                options.append((fit, row, score))
        options.sort(key=lambda option: option[0], reverse=True)
        pool[pair] = options

    if debug:
        print("\nYour liked genre pairs, best first:")
        print(f"  {'pair':<35}{'affinity':>9}{'rated':>7}{'available':>11}")
        for pair, affinity, count in ranked_pairs[:15]:
            full = sum(
                1 for row, _ in eligible
                if set(pair) <= set(genres.get(media_ids[row], []))
            )
            print(f"  {' + '.join(pair):<35}{affinity:>9.2f}{count:>7}{full:>11}")

    pairs_in_order = [pair for pair, _, _ in ranked_pairs]
    picked, used = [], set()
    cursor = {pair: 0 for pair in pairs_in_order}

    while len(picked) < n:
        progress = False
        for pair in pairs_in_order:  # one full pass = one pick per pair
            if len(picked) >= n:
                break
            options = pool[pair]
            while cursor[pair] < len(options) and options[cursor[pair]][1] in used:
                cursor[pair] += 1
            if cursor[pair] < len(options):
                _, row, score = options[cursor[pair]]
                used.add(row)
                picked.append((row, score, " + ".join(pair)))
                progress = True
        if not progress:  # nothing left for any liked pair
            break

    # Top up with the best remaining titles overall if we still fall short
    if len(picked) < n:
        for row, score in candidates:
            if len(picked) >= n:
                break
            if row not in used:
                used.add(row)
                picked.append((row, score, "other"))

    return picked


def pick_spread(candidates, media_ids, genres, n, min_score=0.0,
                anchors=None):
    """
    Greedy pick of n titles: always take the candidate with the best score
    after subtracting
      - GENRE_REPEAT_PENALTY for every time each of its genres was picked, and
      - FAVORITE_REPEAT_PENALTY for every time its anchor favorite was used.

    candidates: [(row, score)] of unrated titles
    min_score: titles scoring below this are only used if there aren't
               enough better ones.
    anchors: per-row index of the favorite each title is linked to (-1 for
             none), from favorite_affinity. None turns that penalty off.
    Returns [(row, score, genre_label)]
    """
    remaining = {row: score for row, score in candidates if score >= min_score}
    seen = defaultdict(int)
    anchor_seen = defaultdict(int)
    picked = []

    def anchor_of(row):
        return -1 if anchors is None else int(anchors[row])

    def label_for(row):
        return ", ".join(sorted(set(genres.get(media_ids[row], [])))[:3])

    while remaining and len(picked) < n:
        best_row, best_adjusted = None, -float("inf")
        for row, score in remaining.items():
            its_genres = set(genres.get(media_ids[row], []))
            repeats = max((seen[g] for g in its_genres), default=0) #Most repeated genre
            anchor = anchor_of(row)
            adjusted = score - GENRE_REPEAT_PENALTY * repeats
            if anchor >= 0:
                adjusted -= FAVORITE_REPEAT_PENALTY * anchor_seen[anchor]
            if adjusted > best_adjusted:
                best_row, best_adjusted = row, adjusted

        picked.append((best_row, remaining.pop(best_row), label_for(best_row)))
        for g in set(genres.get(media_ids[best_row], [])):
            seen[g] += 1
        if anchor_of(best_row) >= 0:
            anchor_seen[anchor_of(best_row)] += 1

    if len(picked) < n:  # not enough above min_score; top up with the rest
        used = {row for row, _, _ in picked}
        for row, score in candidates:
            if len(picked) >= n:
                break
            if row not in used:
                picked.append((row, score, label_for(row)))

    return picked


def recommend_movies(user_id, n=10, show_reasons=True, diversify="spread",
                     debug=False, media_type="movie"):
    """
    Recommend the next n titles for a user.

    user_id: The id of the user to recommend for
    n: How many recommendations to return (default 10)
    media_type: "movie" (default) or "tv". Only titles of this type are
                recommended, and only the user's ratings of this type are used
                (movies and TV shows use different genre labels, so mixing
                them would muddy the taste profile).
    diversify: How to spread the list out.
               "spread" (default, or True): best scores, with penalties for
                   repeating a genre or a favorite (see pick_spread).
               "pairs": one slot per liked genre pair (pick_by_genre_pairs).
               False: just the n highest scores.
    debug: Also show how each score splits into predicted rating, favorites
           boost and language penalty (and, in "pairs" mode, the genre pair
           table).

    Returns a list of (media_id, title, score) tuples, best first.
    """
    connection = sqlite3.connect(DB_PATH)

    try:
        ratings = load_user_ratings(connection, user_id, media_type)
        if not ratings:
            print(f"This user has no {media_type} ratings yet.")
            return []

        titles, tokens = load_movie_tokens(connection, media_type)
        if not titles:
            print(f"No {media_type} titles in the database.")
            return []
        genres = load_movie_genres(connection)
        languages = load_languages(connection)
        info = load_quality_info(connection)
    finally:
        connection.close()

    matrix, media_ids, _ = build_feature_matrix(titles, tokens)
    predicted, sims, rated_ids, mean_rating, raw_sims = score_candidates(
        matrix, media_ids, ratings
    )
    affinity, anchors, love = favorite_affinity(sims, rated_ids, ratings)
    penalties, liked_by_language, language_active = language_penalties(
        media_ids, ratings, languages
    )

    # Quality adjustment: + for well rated titles on TMDB, - for poorly rated
    quality, quality_avg = quality_scores(media_ids, info)
    if quality is None:
        print("Note: no TMDB vote data found, so quality was skipped "
              "(rebuild the database to collect it).")
        quality_adjust = np.zeros(len(media_ids), dtype=np.float32)
    else:
        quality_adjust = QUALITY_WEIGHT * (quality - quality_avg)

    scores = predicted + FAVORITE_WEIGHT * affinity - penalties + quality_adjust

    def allowed(row, media_id):
        # Leaves out titles that are too short or too poorly rated
        runtime = info.get(media_id, (None, None, None))[0]
        if media_type == "movie" and MIN_RUNTIME and runtime and runtime < MIN_RUNTIME:
            return False
        if quality is not None and MIN_QUALITY and quality[row] < MIN_QUALITY:
            return False
        return True

    # Rank everything the user has NOT already rated
    candidates = [
        (i, float(scores[i])) for i, m in enumerate(media_ids)
        if m not in ratings and allowed(i, m)
    ]
    if not candidates:
        print("No unrated titles in the database to recommend. "
              "Add more first.")
        return []

    candidates.sort(key=lambda item: item[1], reverse=True)

    mode = "spread" if diversify is True else diversify
    ranked_pairs = rank_genre_pairs(ratings, genres) if mode == "pairs" else []

    if mode == "spread":
        top = pick_spread(candidates, media_ids, genres, n, min_score=MIN_SCORE, anchors=anchors)
    elif ranked_pairs:
        top = pick_by_genre_pairs(
            candidates, media_ids, genres, ranked_pairs, n,
            min_score=MIN_SCORE, debug=debug
        )
    else:  # diversify off, or no genre pair has a positive rating
        top = [(row, score, None) for row, score in candidates[:n]]

    if debug and language_active:
        print("\nTitles you liked per original language "
              f"(no penalty at {LANGUAGE_FULL_COUNT}+):")
        for language, count in sorted(liked_by_language.items(), key=lambda kv: -kv[1]):
            print(f"  {language}: {count}")

    results = []
    print(f"\nTop {len(top)} recommendations for user {user_id} "
          f"(your average rating: {mean_rating:.2f}):\n")
    for rank, (row, score, label) in enumerate(top, start=1):
        media_id = media_ids[row]
        results.append((media_id, titles[media_id], float(score)))
        language = languages.get(media_id)
        line = f"{rank:>2}. {titles[media_id]}  (score {score:.2f})"
        tag = " \u00b7 ".join(part for part in (label, language) if part)
        if tag:
            line += f"  [{tag}]"
        if debug:
            line += (f"\n      predicted {predicted[row]:.2f}"
                     f" + favorites boost {FAVORITE_WEIGHT * affinity[row]:.2f}"
                     f" - language penalty {penalties[row]:.2f}"
                     f" + quality {quality_adjust[row]:+.2f}")
        if show_reasons:
            loved, warnings = explain(
                sims[row], love, rated_ids, ratings, titles, shown_row=raw_sims[row]
            )
            if loved:
                line += f"\n      because you liked -> {', '.join(loved)}"
            else:  # no highly rated match; show the closest rated titles
                nearest = np.argsort(sims[row])[::-1][:3]
                line += "\n      similar to -> " + ", ".join(
                    f"{titles[rated_ids[i]]} ({ratings[rated_ids[i]]:g}\u2605, "
                    f"sim {raw_sims[row][i]:.2f})" for i in nearest if sims[row][i] > 0
                )
            if warnings:
                line += f"\n      but also close to -> {', '.join(warnings)}"
        print(line)

    return results


def _ranks(values):
    """Ranks of values from 0, with tied values sharing their average rank."""
    values = np.asarray(values, dtype=float)
    order = np.argsort(values, kind="mergesort")
    sorted_values = values[order]
    ranks = np.empty(len(values))
    i = 0
    while i < len(values):
        j = i
        while j + 1 < len(values) and sorted_values[j + 1] == sorted_values[i]:
            j += 1
        ranks[order[i:j + 1]] = (i + j) / 2
        i = j + 1
    return ranks


def _spearman(a, b):
    """Rank correlation: 1 = same order, 0 = unrelated, -1 = reversed."""
    ra, rb = _ranks(a), _ranks(b)
    if ra.std() == 0 or rb.std() == 0:
        return float("nan")
    return float(np.corrcoef(ra, rb)[0, 1])


def _leave_one_out(matrix, media_ids, ratings, hubness=None):
    """
    Hides each rated title in turn, scores it using only the user's OTHER
    ratings (the same way recommendations are scored), and compares with the
    rating the user really gave.

    Returns a dict with:
        n: number of rated titles tested
        mae: average error of the predicted rating, in stars
        spearman: how well the final scores put the user's titles in order
        hit_rate: share of the top 20% by score that the user rated LIKED_AT_LEAST+
        base_rate: share of ALL tested titles the user rated LIKED_AT_LEAST+
    """
    row_of = {m: i for i, m in enumerate(media_ids)}
    rated = [m for m in ratings if m in row_of]
    if len(rated) < 5:
        return None

    rows = np.array([row_of[m] for m in rated])
    values = np.array([ratings[m] for m in rated], dtype=np.float32)

    all_sims = matrix @ matrix[rows].T
    all_sims, _ = hub_adjusted_similarities(all_sims, rows, hubness)
    sims = all_sims[rows]
    np.fill_diagonal(sims, 0.0)  # a title can't vouch for itself

    predicted = np.clip(predict_from_similarities(sims, rating_votes(values)), 0.5, 5.0)
    affinity = top_k_mean(sims * love_weights(values))
    scores = predicted + FAVORITE_WEIGHT * affinity

    top = max(5, int(round(0.2 * len(rated))))
    best = np.argsort(scores)[::-1][:top]
    liked = values >= LIKED_AT_LEAST

    return {
        "n": len(rated),
        "mae": float(np.abs(predicted - values).mean()),
        "spearman": _spearman(scores, values),
        "hit_rate": float(liked[best].mean()),
        "base_rate": float(liked.mean()),
    }


# A rating this high counts as "liked" when measuring accuracy.
LIKED_AT_LEAST = 4.0


def evaluate_accuracy(user_id, media_type="movie", weights=None, hubness=None):
    """
    Measures how well the similarity scoring predicts the user's own ratings
    (leave-one-out: each rated title is hidden and predicted from the rest).

    Lower mae is better; higher spearman and hit_rate are better. hit_rate
    should be well above base_rate if the scoring is finding what you like.

    weights: feature group weights to test (default FEATURE_WEIGHTS)
    hubness: hub correction strength to test (default HUBNESS_CORRECTION);
             compare evaluate_accuracy(1, hubness=0) with evaluate_accuracy(1)

    For testing:
    >>> from recommender import evaluate_accuracy
    >>> evaluate_accuracy(1)
    """
    connection = sqlite3.connect(DB_PATH)
    try:
        ratings = load_user_ratings(connection, user_id, media_type)
        titles, tokens = load_movie_tokens(connection, media_type)
    finally:
        connection.close()

    matrix, media_ids, _ = build_feature_matrix(titles, tokens, weights)
    result = _leave_one_out(matrix, media_ids, ratings, hubness)
    if result is None:
        print("Need at least 5 rated titles to measure accuracy.")
        return None

    print(f"\nLeave-one-out accuracy for user {user_id} "
          f"({result['n']} rated {media_type} titles):")
    print(f"  average error of predicted rating: {result['mae']:.2f} stars")
    print(f"  rank correlation with your ratings: {result['spearman']:.2f}")
    print(f"  liked titles in the top 20%: {result['hit_rate']:.0%} "
          f"(vs {result['base_rate']:.0%} overall)")
    return result


def compare_features(user_id, media_type="movie"):
    """
    Tests whether each of the newer feature groups (country, language, era,
    runtime, plot) actually improves predictions of the user's own ratings,
    by running evaluate_accuracy with each one added to the original four.

    Use the result to set FEATURE_WEIGHTS: keep what helps, set a group to 0 if
    it doesn't. With ~100 ratings, differences under about 0.03 in rank
    correlation are mostly noise.

    For testing:
    >>> from recommender import compare_features
    >>> compare_features(1)
    """
    connection = sqlite3.connect(DB_PATH)
    try:
        ratings = load_user_ratings(connection, user_id, media_type)
        titles, tokens = load_movie_tokens(connection, media_type)
    finally:
        connection.close()

    original = ["genre", "director", "keyword", "actor"]
    newer = [g for g in FEATURE_WEIGHTS if g not in original]
    base = {g: FEATURE_WEIGHTS[g] for g in original}

    variants = {"original four (genre, director, keyword, cast)": base}
    for group in newer:
        variants[f"+ {group}"] = {**base, group: FEATURE_WEIGHTS[group]}
    variants["all of the above (current FEATURE_WEIGHTS)"] = dict(FEATURE_WEIGHTS)

    results = {}
    for label, weights in variants.items():
        matrix, media_ids, _ = build_feature_matrix(titles, tokens, weights)
        results[label] = _leave_one_out(matrix, media_ids, ratings)

    if any(r is None for r in results.values()):
        print("Need at least 5 rated titles to measure accuracy.")
        return None

    first = next(iter(results.values()))
    print(f"\nFeature comparison for user {user_id} "
          f"({first['n']} rated {media_type} titles, leave-one-out)")
    print(f"Overall, {first['base_rate']:.0%} of your titles are rated "
          f"{LIKED_AT_LEAST:g}+.\n")
    print(f"  {'features':<48}{'error':>7}{'rank corr':>11}{'top-20% liked':>15}")
    best = max(results, key=lambda k: np.nan_to_num(results[k]["spearman"], nan=-9))
    for label, r in results.items():
        mark = "  <- best" if label == best else ""
        print(f"  {label:<48}{r['mae']:>7.2f}{r['spearman']:>11.2f}"
              f"{r['hit_rate']:>15.0%}{mark}")
    return results


def explain_hubs(user_id, media_type="movie", n=8):
    """
    Shows which of your rated titles are "hubs": ones that look at least a
    little similar to everything in your database, so they get picked as the
    "closest favorite" for lots of unrelated candidates.

    For each of your top-rated titles it prints its typical similarity to the
    whole database, and the share of unrated titles it is the closest favorite
    for, before and after the hub correction.

    For testing:
    >>> from recommender import explain_hubs
    >>> explain_hubs(1)
    """
    connection = sqlite3.connect(DB_PATH)
    try:
        ratings = load_user_ratings(connection, user_id, media_type)
        titles, tokens = load_movie_tokens(connection, media_type)
    finally:
        connection.close()
    if not ratings:
        print(f"This user has no {media_type} ratings yet.")
        return None

    matrix, media_ids, _ = build_feature_matrix(titles, tokens)
    row_of = {m: i for i, m in enumerate(media_ids)}
    rated_ids = [m for m in ratings if m in row_of]
    rated_rows = np.array([row_of[m] for m in rated_ids])
    values = np.array([ratings[m] for m in rated_ids], dtype=np.float32)
    love = love_weights(values)

    raw = matrix @ matrix[rated_rows].T
    fixed, typical = hub_adjusted_similarities(raw, rated_rows)
    unrated = np.array([i for i, m in enumerate(media_ids) if m not in ratings])
    if len(unrated) == 0:
        print("No unrated titles in the database.")
        return None

    def anchor_share(sims):
        weighted = (sims * love)[unrated]
        anchors = weighted.argmax(axis=1)
        anchors = np.where(weighted.max(axis=1) > 0, anchors, -1)
        return np.array([(anchors == j).mean() for j in range(len(rated_ids))])

    before, after = anchor_share(raw), anchor_share(fixed)

    print(f"\nYour top-rated {media_type} titles and how 'generic' each one is:")
    print(f"  {'title':<40}{'rated':>6}{'typical sim':>13}{'closest favorite for':>23}")
    print(f"  {'':<40}{'':>6}{'(to everything)':>13}{'before -> after fix':>23}")
    for j in np.argsort(-love)[:n]:
        if love[j] <= 0:
            continue
        name = titles[rated_ids[j]][:38]
        print(f"  {name:<40}{values[j]:>6g}{typical[j]:>13.2f}"
              f"{before[j]:>12.0%} ->{after[j]:>5.0%}")
    return before, after


def _resolve_title(titles, text):
    """Finds the media_id whose title matches text (exact, else shortest partial)."""
    needle = text.lower()
    matches = [m for m, t in titles.items() if needle in t.lower()]
    if not matches:
        print(f"No title containing '{text}' found.")
        return None
    exact = [m for m in matches if titles[m].lower() == needle]
    return exact[0] if exact else min(matches, key=lambda m: len(titles[m]))


def explain_similarity(title_a, title_b, top_n=12):
    """
    Shows exactly why two titles are (or aren't) similar: the total cosine
    similarity, how much each feature group contributes, and the shared
    features that contribute the most.

    For testing:
    >>> from recommender import explain_similarity
    >>> explain_similarity("A Christmas Carol", "Back to the Future")
    """
    connection = sqlite3.connect(DB_PATH)
    try:
        titles, tokens = load_movie_tokens(connection)
    finally:
        connection.close()

    a = _resolve_title(titles, title_a)
    b = _resolve_title(titles, title_b)
    if a is None or b is None:
        return None

    matrix, media_ids, feature_names = build_feature_matrix(titles, tokens)
    row_of = {m: i for i, m in enumerate(media_ids)}
    contributions = matrix[row_of[a]] * matrix[row_of[b]]
    total = float(contributions.sum())

    by_group = defaultdict(float)
    for i in np.nonzero(contributions)[0]:
        by_group[feature_names[i].split(":", 1)[0]] += float(contributions[i])

    print(f"\n{titles[a]}  vs  {titles[b]}")
    print(f"Cosine similarity: {total:.2f}\n")
    if not by_group:
        print("They share no features.")
        return total

    print("By feature group:")
    for kind, value in sorted(by_group.items(), key=lambda kv: -kv[1]):
        print(f"  {kind:<10}{value:.2f}")

    print("\nShared features contributing the most:")
    for i in np.argsort(contributions)[::-1][:top_n]:
        if contributions[i] <= 0:
            break
        print(f"  {feature_names[i].replace(':', ': ', 1):<45}{contributions[i]:.3f}")
    return total


def find_similar(title, n=10, user_id=None):
    """
    Lists the titles in the database most similar to a given title. Useful for
    checking whether lookalikes of a favorite exist in the database and how
    similar the recommender thinks they are.

    title: Full or partial title (case-insensitive), e.g. "bullet train"
    n: How many similar titles to show
    user_id: Optional; marks which of the results this user has rated

    For testing:
    >>> from recommender import find_similar
    >>> find_similar("bullet train", user_id=1)
    """
    connection = sqlite3.connect(DB_PATH)
    try:
        titles, tokens = load_movie_tokens(connection)
        ratings = (load_user_ratings(connection, user_id)
                   if user_id is not None else {})
        genres = load_movie_genres(connection)
    finally:
        connection.close()

    target = _resolve_title(titles, title)
    if target is None:
        return []

    matrix, media_ids, _ = build_feature_matrix(titles, tokens)
    row_of = {m: i for i, m in enumerate(media_ids)}
    sims = matrix @ matrix[row_of[target]]

    print(f"\nTitles most similar to {titles[target]} "
          f"[{', '.join(sorted(genres.get(target, [])))}]:\n")
    results = []
    for row in np.argsort(sims)[::-1]:
        media_id = media_ids[row]
        if media_id == target:
            continue
        status = (f"you rated {ratings[media_id]:g}\u2605"
                  if media_id in ratings else "not rated")
        print(f"{len(results) + 1:>2}. {titles[media_id]}  "
              f"(sim {sims[row]:.2f}, {status})")
        results.append((media_id, titles[media_id], float(sims[row])))
        if len(results) >= n:
            break
    return results

#Just for testing purposes
if __name__ == "__main__":
    recommend_movies(int(input("Enter user id: ")))