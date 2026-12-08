"""Smoke tests for the database controller.

They use a fresh database in a temporary folder and never contact TMDB,
so they run offline and leave no files behind.
"""

import shutil
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

import db_controller

SCHEMA = Path(__file__).parent.parent / "database" / "flicks.sql"


@pytest.fixture(autouse=True)
def empty_folder(tmp_path, monkeypatch):
    # db_controller opens "flicks.db" and "flicks.sql" in the current folder,
    # so each test runs in its own temporary folder with a copy of the schema.
    shutil.copy(SCHEMA, tmp_path / "flicks.sql")
    monkeypatch.chdir(tmp_path)


def fake_media(**changes):
    # The same shape get_tmdb_entry_data returns, without calling TMDB.
    media = {
        "tmdb_id": 329865,
        "media_type": "movie",
        "title": "Arrival",
        "overview": "A linguist works with the military to talk to alien visitors.",
        "director": "Denis Villeneuve",
        "release_date": "2016-11-10",
        "runtime": 116,
        "original_language": "en",
        "poster_path": None,
        "backdrop_path": None,
        "vote_average": 7.6,
        "vote_count": 18000,
        "genres": ["Drama", "Science Fiction"],
        "cast": ["Amy Adams", "Jeremy Renner"],
        "keywords": ["linguistics"],
        "production_countries": [("US", "United States of America")],
    }
    media.update(changes)
    return media


def connect():
    # `with sqlite3.connect(...)` only commits; closing() also closes the file,
    # which Windows needs before the temporary folder can be deleted.
    return closing(sqlite3.connect("flicks.db"))


def query(sql, params=()):
    with connect() as connection:
        return connection.execute(sql, params).fetchall()


def test_init_db_creates_the_core_tables():
    db_controller.init_db()

    tables = {name for (name,) in query("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert {"Media", "Genres", "Users", "UserRatings", "Episodes"} <= tables


def test_add_media_stores_it_once():
    first = db_controller.add_media_to_db(fake_media())
    second = db_controller.add_media_to_db(fake_media())

    assert first == second
    assert query("SELECT COUNT(*) FROM Media") == [(1,)]
    genres = query(
        "SELECT genre_name FROM Genres JOIN MediaGenres USING (genre_id) WHERE media_id = ?",
        (first,),
    )
    assert sorted(g for (g,) in genres) == ["Drama", "Science Fiction"]


def test_a_movie_and_a_show_can_share_a_tmdb_id():
    movie = db_controller.add_media_to_db(fake_media())
    show = db_controller.add_media_to_db(fake_media(media_type="tv", title="A show"))

    assert movie != show


def test_rating_again_replaces_the_old_rating():
    user = db_controller.add_user("kael")
    media = db_controller.add_media_to_db(fake_media())

    db_controller.rate_movie(user, media, 3.5)
    db_controller.rate_movie(user, media, 4.5)

    assert query("SELECT rating FROM UserRatings") == [(4.5,)]


def test_the_schema_refuses_a_rating_off_the_half_star_scale():
    user = db_controller.add_user("kael")
    media = db_controller.add_media_to_db(fake_media())

    with connect() as connection, pytest.raises(sqlite3.IntegrityError):
        connection.execute(
            "INSERT INTO UserRatings (user_id, media_id, rating) VALUES (?, ?, ?)",
            (user, media, 3.3),
        )
