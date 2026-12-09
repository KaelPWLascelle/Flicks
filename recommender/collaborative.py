"""Item-to-item collaborative filtering: recommends films that people with similar taste rated well.

Two films are similar when the same MovieLens users rate both above, or both below, their own
average rating (adjusted cosine similarity, Sarwar et al., WWW 2001). A film that only a few
people rated alongside another gets a weaker similarity, scaled by n / (n + SHRINK) where n is
the number of people who rated both: two films one person happened to love are not alike.
Each film keeps its K most similar films, its neighbours.

To recommend, each film the user rated passes its rating to its neighbours: a rating above
MIDPOINT raises them, a rating below lowers them, in proportion to how similar they are.

Only public MovieLens ratings build the neighbours. A Flicks user's own ratings are looked up
against them on the user's computer and are never part of the computation.
"""

from collections.abc import Callable

import numpy as np
from scipy import sparse

from recommender.movielens import Ratings

K = 30  # neighbours kept per film
SHRINK = 10.0  # how many shared raters it takes for a similarity to count at half strength
MIDPOINT = 3.0  # ratings above it count for a film's neighbours, ratings below count against
BLOCK = 256  # films compared at once; a larger block is faster but needs more memory

# K, SHRINK and MIDPOINT were chosen on development users only (docs/results/collaborative.md).


def build_neighbours(
    training: Ratings, movies: np.ndarray, k: int = K, shrink: float = SHRINK
) -> sparse.csr_array:
    """Each film's k most similar films, as a films × films matrix (positions in `movies`).

    Row i holds film i's neighbours and their similarities, all above 0. A film no one rated, or
    one with no positive similarity, has an empty row.
    """
    k = min(k, len(movies) - 1)  # a film can have at most every other film as a neighbour
    users = training.users

    # Each rating as a difference from that user's own average, so a generous rater's 4 stars and
    # a harsh rater's 3 stars can mean the same thing. (32-bit numbers: on MovieLens 32M each
    # array of ratings is then 128 MB rather than 256 MB.)
    with np.errstate(divide="ignore", invalid="ignore"):  # user IDs with no ratings
        average = np.bincount(users, weights=training.stars) / np.bincount(users)
    difference = training.stars - average.astype(np.float32)[users]

    # users × films: the differences, and a 1 wherever a user rated a film. `rated` shares
    # `centred`'s index arrays instead of copying them.
    shape = (int(users.max()) + 1, len(movies))
    films = np.searchsorted(movies, training.movies)
    centred = sparse.csr_array((difference, (users, films)), shape=shape)
    del difference, films
    rated = sparse.csr_array(
        (np.ones_like(centred.data), centred.indices, centred.indptr), shape=shape
    )
    length = np.sqrt((centred * centred).sum(axis=0))  # each film's column length, for the cosine
    centred_by_film = centred.T.tocsr()  # films × users
    rated_by_film = sparse.csr_array(
        (np.ones_like(centred_by_film.data), centred_by_film.indices, centred_by_film.indptr),
        shape=centred_by_film.shape,
    )

    rows, columns, values = [], [], []
    for start in range(0, len(movies), BLOCK):
        stop = min(start + BLOCK, len(movies))
        block = np.arange(start, stop)
        # Products of the block's films with every film, summed over the users who rated both.
        products = (centred_by_film[start:stop] @ centred).toarray()
        shared_raters = (rated_by_film[start:stop] @ rated).toarray()
        with np.errstate(divide="ignore", invalid="ignore"):
            cosine = products / (length[block, None] * length[None, :])
            similarity = cosine * shared_raters / (shared_raters + shrink)
        similarity[~np.isfinite(similarity)] = 0  # a film whose ratings all equal the averages
        similarity[block - start, block] = 0  # a film is not its own neighbour

        nearest = np.argpartition(-similarity, k, axis=1)[:, :k]  # the k largest, unordered
        nearest_similarity = np.take_along_axis(similarity, nearest, axis=1)
        keep = nearest_similarity > 0
        rows.append(np.broadcast_to(block[:, None], nearest.shape)[keep])
        columns.append(nearest[keep])
        values.append(nearest_similarity[keep])

    return sparse.csr_array(
        (np.concatenate(values), (np.concatenate(rows), np.concatenate(columns))),
        shape=(len(movies), len(movies)),
    )


def collaborative(
    neighbours: sparse.csr_array, movies: np.ndarray
) -> Callable[[dict[int, float]], np.ndarray]:
    """Scores each film by Σ similarity × (rating − MIDPOINT) over the user's rated films that
    have it as a neighbour. Films no rated film points to score 0."""
    passed_on = neighbours.T.tocsr()  # row i: the films that have film i as a neighbour

    def score(profile: dict[int, float]) -> np.ndarray:
        positions = np.searchsorted(movies, list(profile))
        opinion = np.zeros(len(movies))
        opinion[positions] = np.fromiter(profile.values(), float) - MIDPOINT
        return passed_on @ opinion

    return score
