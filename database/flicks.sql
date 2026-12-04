-- MEDIA
CREATE TABLE Media (
    media_id INTEGER PRIMARY KEY AUTOINCREMENT,
    movielens_id INTEGER UNIQUE,
    -- TMDB uses seperate ids for Movies and Tv Shows so a movie and tv show may have the same id.
    tmdb_id INTEGER,
    media_type TEXT NOT NULL DEFAULT 'movie'
        CHECK (media_type IN ('movie', 'tv')),

    title TEXT NOT NULL,
    overview TEXT,
    director TEXT,
    release_date TEXT,
    runtime INTEGER,

    original_language TEXT,
    poster_path TEXT,
    backdrop_path TEXT,
    vote_average REAL,
    vote_count INTEGER,

    UNIQUE (tmdb_id, media_type)
);

-- GENRES
CREATE TABLE Genres (
    genre_id INTEGER PRIMARY KEY AUTOINCREMENT,
    genre_name TEXT UNIQUE NOT NULL
);

CREATE TABLE MediaGenres (
    media_id INTEGER NOT NULL,
    genre_id INTEGER NOT NULL,

    PRIMARY KEY (media_id, genre_id),

    FOREIGN KEY (media_id) REFERENCES Media(media_id) ON DELETE CASCADE,
    FOREIGN KEY (genre_id) REFERENCES Genres(genre_id) ON DELETE CASCADE
);

-- KEYWORDS
CREATE TABLE Keywords (
    keyword_id INTEGER PRIMARY KEY AUTOINCREMENT,
    keyword TEXT NOT NULL UNIQUE
);

CREATE TABLE MediaKeywords (
    media_id INTEGER NOT NULL,
    keyword_id INTEGER NOT NULL,

    PRIMARY KEY (media_id, keyword_id),

    FOREIGN KEY (media_id) REFERENCES Media(media_id) ON DELETE CASCADE,
    FOREIGN KEY (keyword_id) REFERENCES Keywords(keyword_id) ON DELETE CASCADE
);


-- CAST
CREATE TABLE Actors (
    actor_id INTEGER PRIMARY KEY AUTOINCREMENT,
    actor_name TEXT UNIQUE NOT NULL
);

CREATE TABLE MediaCast (
    media_id INTEGER NOT NULL,
    actor_id INTEGER NOT NULL,

    PRIMARY KEY (media_id, actor_id),

    FOREIGN KEY (media_id) REFERENCES Media(media_id) ON DELETE CASCADE,
    FOREIGN KEY (actor_id) REFERENCES Actors(actor_id) ON DELETE CASCADE
);


-- Country(ies) movie or show was produced in.
CREATE TABLE ProductionCountries (
    country_code TEXT PRIMARY KEY,
    country_name TEXT NOT NULL
);

CREATE TABLE MediaProductionCountries (
    media_id INTEGER NOT NULL,
    country_code TEXT NOT NULL,

    PRIMARY KEY (media_id, country_code),

    FOREIGN KEY (media_id) REFERENCES Media(media_id) ON DELETE CASCADE,
    FOREIGN KEY (country_code) REFERENCES ProductionCountries(country_code)
        ON DELETE CASCADE
);


-- USERS
CREATE TABLE Users (
    user_id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    created TEXT
);


-- USER RATINGS AND MOVIE PLAYBACK
--
-- One row per (user, title). Movies use the playback position in the respesctive column, tv shows use the tv show related table
--
-- Rows with rating NULL are accepted (started watching, never rated)

CREATE TABLE UserRatings (
    user_id INTEGER NOT NULL,
    media_id INTEGER NOT NULL,

    watched INTEGER NOT NULL DEFAULT 0
        CHECK (watched IN (0, 1)),

    -- 0.5 to 5 in steps of 0.5, or NULL for "not rated"
    rating REAL
        CHECK (rating IS NULL OR (
            rating >= 0.5 AND rating <= 5
            AND rating * 2 = CAST(rating * 2 AS INTEGER)
        )),

    watch_progress_seconds INTEGER NOT NULL DEFAULT 0
        CHECK (watch_progress_seconds >= 0),

    -- when the rating was given / the title was watched (ISO 8601 text)
    rated_at TEXT,

    PRIMARY KEY (user_id, media_id),

    FOREIGN KEY (user_id) REFERENCES Users(user_id) ON DELETE CASCADE,
    FOREIGN KEY (media_id) REFERENCES Media(media_id) ON DELETE CASCADE
);

-- TV EPISODES
CREATE TABLE Episodes (
    episode_id INTEGER PRIMARY KEY AUTOINCREMENT,
    tmdb_id INTEGER UNIQUE,
    media_id INTEGER NOT NULL,
    season_number INTEGER NOT NULL,
    episode_number INTEGER NOT NULL,
    title TEXT,
    overview TEXT,
    runtime INTEGER,

    FOREIGN KEY (media_id) REFERENCES Media(media_id) ON DELETE CASCADE,

    UNIQUE (media_id, season_number, episode_number)
);


-- USER EPISODE PROGRESS
-- (current playback state per episode)
CREATE TABLE UserEpisodeProgress (
    user_id INTEGER NOT NULL,
    episode_id INTEGER NOT NULL,
    watched INTEGER NOT NULL DEFAULT 0
        CHECK (watched IN (0, 1)),
    watch_progress_seconds INTEGER NOT NULL DEFAULT 0
        CHECK (watch_progress_seconds >= 0),
    updated_at TEXT,

    PRIMARY KEY (user_id, episode_id),

    FOREIGN KEY (user_id) REFERENCES Users(user_id) ON DELETE CASCADE,
    FOREIGN KEY (episode_id) REFERENCES Episodes(episode_id) ON DELETE CASCADE
);


-- VIEWING HISTORY
-- a log of what was watched and when for "continue watching" the playback position is in UserRatings / UserEpisodeProgress
CREATE TABLE LastWatched (
    watch_id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    media_id INTEGER NOT NULL,
    episode_id INTEGER,
    watched_at TEXT NOT NULL,
    watch_progress_seconds INTEGER NOT NULL DEFAULT 0
        CHECK (watch_progress_seconds >= 0),

    FOREIGN KEY (user_id) REFERENCES Users(user_id) ON DELETE CASCADE,
    FOREIGN KEY (media_id) REFERENCES Media(media_id) ON DELETE CASCADE,
    FOREIGN KEY (episode_id) REFERENCES Episodes(episode_id) ON DELETE SET NULL
);


-- INDEXES (These are for future use where you can now sort by a specific genre or actor very quickly)
CREATE INDEX idx_lastwatched_user_date
ON LastWatched(user_id, watched_at DESC);

CREATE INDEX idx_mediagenres_genre
ON MediaGenres(genre_id);

CREATE INDEX idx_mediakeywords_keyword
ON MediaKeywords(keyword_id);

CREATE INDEX idx_mediacast_actor
ON MediaCast(actor_id);

CREATE INDEX idx_mediaproductioncountries_country
ON MediaProductionCountries(country_code);