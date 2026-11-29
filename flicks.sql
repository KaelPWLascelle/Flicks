CREATE TABLE Movies (
    media_id INTEGER PRIMARY KEY AUTOINCREMENT,
    movielens_id INTEGER UNIQUE,
    tmdb_id INTEGER UNIQUE,
    title TEXT,
    overview TEXT,
    director TEXT,
    release_date TEXT,
    runtime INTEGER
);

CREATE TABLE Genres (
    genre_id INTEGER PRIMARY KEY AUTOINCREMENT,
    genre_name TEXT UNIQUE
);

CREATE TABLE MovieGenres (
    media_id INTEGER NOT NULL,
    genre_id INTEGER NOT NULL,
    PRIMARY KEY (media_id, genre_id),
    FOREIGN KEY (media_id) REFERENCES Movies(media_id),
    FOREIGN KEY (genre_id) REFERENCES Genres(genre_id)
);

CREATE TABLE Keywords (
    keyword_id INTEGER PRIMARY KEY AUTOINCREMENT,
    keyword TEXT NOT NULL UNIQUE
);

CREATE TABLE MovieKeywords (
    media_id INTEGER NOT NULL,
    keyword_id INTEGER NOT NULL,
    PRIMARY KEY (media_id, keyword_id),
    FOREIGN KEY (media_id) REFERENCES Movies(media_id),
    FOREIGN KEY (keyword_id) REFERENCES Keywords(keyword_id)
);

CREATE TABLE Actors (
    actor_id INTEGER PRIMARY KEY AUTOINCREMENT,
    actor_name TEXT UNIQUE
);

CREATE TABLE Cast (
    media_id INTEGER NOT NULL,
    actor_id INTEGER NOT NULL,
    PRIMARY KEY (media_id, actor_id),
    FOREIGN KEY (media_id) REFERENCES Movies(media_id),
    FOREIGN KEY (actor_id) REFERENCES Actors(actor_id)
);

CREATE TABLE Users (
    user_id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT,
    created TEXT
);

CREATE TABLE UserRatings (
    user_id INTEGER NOT NULL,
    media_id INTEGER NOT NULL,
    watched INTEGER,
    rating REAL,
    timestamp TEXT,
    PRIMARY KEY (user_id, media_id),
    FOREIGN KEY (user_id) REFERENCES Users(user_id),
    FOREIGN KEY (media_id) REFERENCES Movies(media_id)
);