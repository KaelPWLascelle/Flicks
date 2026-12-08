import sqlite3 #For the db
import requests #Used to pull from website data and API's (TMDB, MovieLens)
import os
import csv #For movie data import/export

from pathlib import Path #For Writing to .env
from dotenv import load_dotenv #needed to read the .env
from datetime import datetime

#Initalize the db based on the sql file
def init_db():
    """
    Intalizes the db
    """

    connection = sqlite3.connect("flicks.db")
    connection.execute("PRAGMA foreign_keys = ON")

    flicks_sql = Path("flicks.sql").read_text()
    connection.executescript(flicks_sql)

    connection.close()

    print("Database initialized.")

#Link TMDB command (to api key) store in .env

ENV_PATH = Path(".env")

    #Set the API key from the user into the .env
def set_api_key(api_key: str):
    """
    Writes/Replaces the TMDB api key into the .env without interfering with any other lines.

    For testing:
    >>> from <file name you are in> import set_api_key
    >>> set_api_key("your_key_here")
    """
    lines = ENV_PATH.read_text().splitlines() if ENV_PATH.exists() else []
    lines = [l for l in lines if not l.startswith("TMDB_API_KEY=")]
    lines.append(f"TMDB_API_KEY={api_key.strip()}")
    ENV_PATH.write_text("\n".join(lines) + "\n")
    print(f"Saved TMDB_API_KEY to {ENV_PATH}")

    #Get the api key from the .env
def get_api_key():
    '''
    Gets the TMDB api key
    Required for any requests to TMDB
    '''
    load_dotenv(ENV_PATH, override=True)
    api_key = os.getenv("TMDB_API_KEY")
    if not api_key:
        raise ValueError("TMDB API key not found. Please set the API key first.")
    return api_key

#Need a downloader to get the Movielens 32M dataset

#Get Movie Movielends ID

#Get Movie TMDB ID

TMDB_URL = "https://api.themoviedb.org/3"

#This is being replaced with get_tmdb_id_and_type, currently only used for add_one_movie
def get_movie_tmdb_id(title, year=None):
    """
    Search TMDB for a movie based on title and year (optional) and get the TMDB ID

    TMDB will also respond with 0 to 20 respones. You cannot limit the count other than
    manually getting the count you want from the results.

    This function can allow a searched item not in the database already to then get pulled into it.

    For testing:
    >>> from <file name you are in> import get_movie_tmdb_id
    >>> get_movie_tmdb_id(,)
    """
    params = {
        "api_key": get_api_key(),
        "query": title,
        "include_adult": False #False excludes any adult content
    }
    if year: #If year param is passed then add it to the params
        params["year"] = year

    response = requests.get(
        f"{TMDB_URL}/search/movie",
        params=params
    )
    response.raise_for_status()
    results = response.json()["results"]

    if not results: #If no result is found then print nothing was found.
        print("No movies found.")
        return None

    print("\nSearch results:")

    #Gets the first 10 movie results. for testing purposes
    #================================================================================== Can Delete this part when it is working fully
    for i, movie in enumerate(results[:10]):
        print(
            f"{i + 1}. {movie['title']} "
            f"({movie.get('release_date', 'Unknown')})"
        )

    #Returns the ID of the movie
    return results[0]["id"]

#Get Movie or TV Show TMDB ID
def get_tmdb_id_and_type(title, year=None):
    """
    Search TMDB for a movie or a tv show based on title and year (optional).
    Returns the TMDB ID and the media type ("movie" or "tv")

    Used for imports like letterboxd where the title could be a movie or a tv show.
    If a movie and a tv show match equally user input is required.

    For testing:
    >>> from <file name you are in> import get_tmdb_id_and_type
    >>> get_tmdb_id_and_type("Chernobyl", 2019)
    """
    params = {
        "api_key": get_api_key(),
        "query": title,
        "include_adult": False #False excludes any adult content
    }

    #search/multi searches movies, tv shows and people all at once
    #It does not take a year so the year is checked below instead
    response = requests.get(
        f"{TMDB_URL}/search/multi",
        params=params
    )
    response.raise_for_status()
    results = response.json()["results"]

    #Only keep movies and tv shows (removes people)
    results = [r for r in results if r.get("media_type") in ("movie", "tv")]

    if not results: #If no result is found then print nothing was found.
        print("No movies or tv shows found.")
        return None

    def get_info(result):
        #Movies use title and release_date, tv shows use name and first_air_date
        if result["media_type"] == "movie":
            name = result.get("title", "")
            date = result.get("release_date", "")
        else:
            name = result.get("name", "")
            date = result.get("first_air_date", "")

        result_year = int(date[:4]) if date else None
        return name, result_year

    def score(result):
        #Higher score is a better match needed to best guess what is the correct option to add to the database.
        name, result_year = get_info(result)
        points = 0

        if name.lower() == title.lower(): #Exact title match
            points += 4

        if year and result_year == year: #Exact year match
            points += 2
        elif year and result_year and abs(result_year - year) == 1: #Year is off by one (festival vs release date)
            points += 1

        if result["media_type"] == "movie": #Letterboxd is mostly movies so movies win a tie
            points += 0.5

        return points

    #Pick the best match. If scores are the same the first result (most popular) is kept
    best = max(results, key=score)

    #Check if there is a movie and a tv show with the exact same title and year
    #If so ask the user which one it is
    #This will be adjusted to be a user input function from the frontend once we are deeper into our implementation ======================================
    def is_exact(result):
        name, result_year = get_info(result)
        if name.lower() != title.lower():
            return False
        if year and result_year != year:
            return False
        return True

    exact_movies = [r for r in results if r["media_type"] == "movie" and is_exact(r)]
    exact_shows = [r for r in results if r["media_type"] == "tv" and is_exact(r)]

    #Without a year, only ask if the movie and tv show came out in the same year
    if exact_movies and exact_shows and not year:
        if get_info(exact_movies[0])[1] != get_info(exact_shows[0])[1]:
            exact_movies, exact_shows = [], []

    if exact_movies and exact_shows:
        movie_name, movie_year = get_info(exact_movies[0])
        show_name, show_year = get_info(exact_shows[0])

        print(f"\n{title} ({year or movie_year}) was found as both a movie and a tv show:")
        print(f"1. Movie: {movie_name} ({movie_year})")
        print(f"2. TV Show: {show_name} ({show_year})")

        #Keep asking until a valid choice is given
        choice = ""
        while choice not in ("1", "2"):
            choice = input("Is it a movie or tv show? Enter 1 or 2: ").strip()

        best = exact_movies[0] if choice == "1" else exact_shows[0]

    #If a year was given and the best match is not close to it, it is probably the wrong title
    best_name, best_year = get_info(best)
    if year and best_year and abs(best_year - year) > 1:
        print(f"No close match for {title} ({year}). Best was {best_name} ({best_year}).")
        return None

    return best["id"], best["media_type"]

#Get Movielends data if any?
#Get TMDB entry data (GET Cast, GET Genres, GET Director, Get Keywords) using TMDB ID

def get_tmdb_entry_data(tmdb_id, media_type="movie"):
    """
    Uses the TMDB_ID to get the details, genres, keywords, cast, and directors

    media_type: "movie" or "tv" (defaults to movie)
    """

    params = {
        "api_key": get_api_key(),
        "append_to_response": "credits,keywords"
    }

    response = requests.get( #Send a get request to TMDB with the params
        f"{TMDB_URL}/{media_type}/{tmdb_id}",
        params=params
    )

    response.raise_for_status()

    data = response.json() #Convert the response into a json.

    #Director
    director = next(
        (
            member["name"]
            for member in data.get("credits", {}).get("crew", []) #Gets all the members of the crew from the credits section
            if member["job"] == "Director" #If the crew members job is Director then they are the Director
        ),
        None #If no director is found set None
    )

    #Tv shows have a different director per episode so use the creator(s) instead
    if media_type == "tv":
        creators = [creator["name"] for creator in data.get("created_by", [])]
        director = ", ".join(creators) if creators else None

    #Cast
    cast = [
        member["name"]
        for member in data.get("credits", {}).get("cast", []) #Works the same as the director command but just gets all cast members.
    ]

    # Genres
    genres = [
        genre["name"]
        for genre in data.get("genres", []) #Get all the genres
    ]

    # Keywords
    keywords = [
        keyword["name"]
        for keyword in data.get("keywords", {}).get("keywords", []) #Get all the keywords.
    ]

    #Tv shows keep their keywords under "results" instead of "keywords"
    if media_type == "tv":
        keywords = [
            keyword["name"]
            for keyword in data.get("keywords", {}).get("results", [])
        ]

    # Production Countries
    production_countries = [
        (country["iso_3166_1"], country["name"]) #Keep the country code and the country name together
        for country in data.get("production_countries", []) #Get all the countries it was produced in.
    ]

    #Tv shows use different names for the title, date and runtime
    if media_type == "tv":
        title = data.get("name")
        release_date = data.get("first_air_date")
        episode_runtimes = data.get("episode_run_time", []) #A list of episode lengths, can be empty
        runtime = episode_runtimes[0] if episode_runtimes else None
    else:
        title = data.get("title")
        release_date = data.get("release_date")
        runtime = data.get("runtime")

    return {
        "tmdb_id": data["id"],
        "media_type": media_type,
        "title": title,
        "overview": data.get("overview"),
        "director": director,
        "release_date": release_date,
        "runtime": runtime,
        "original_language": data.get("original_language"),
        "poster_path": data.get("poster_path"),
        "backdrop_path": data.get("backdrop_path"),
        "vote_average": data.get("vote_average"), #TMDB user score out of 10
        "vote_count": data.get("vote_count"), #How many TMDB users voted
        "genres": genres,
        "cast": cast,
        "keywords": keywords,
        "production_countries": production_countries
    }

#Add a movie to the db
def add_media_to_db(media):
    """
    Put the movie data into the database.
    """
    #If the db isn't made, make it.
    #Only thing to think of for the future is if the table gets edited somehow it may not be happy with the layout.
    #So potentially check that all tables are present.
    if not Path("flicks.db").exists():
        init_db()

    connection = sqlite3.connect("flicks.db") #Connect to the sql database
    connection.execute("PRAGMA foreign_keys = ON")

    try:
        #Check if movie already exists
        #A movie and a tv show can share the same tmdb_id so the media_type has to be checked as well
        existing = connection.execute(
            "SELECT media_id FROM Media WHERE tmdb_id = ? AND media_type = ?",
            (media["tmdb_id"], media["media_type"])
        ).fetchone()

        if existing:
            print("Media already exists in database.")
            return existing[0]

        #Insert movie
        cursor = connection.execute("""
            INSERT INTO Media (
                tmdb_id,
                media_type,
                title,
                overview,
                director,
                release_date,
                runtime,
                original_language,
                poster_path,
                backdrop_path,
                vote_average,
                vote_count
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            media["tmdb_id"],
            media["media_type"],
            media["title"],
            media["overview"],
            media["director"],
            media["release_date"],
            media["runtime"],
            media["original_language"],
            media["poster_path"],
            media["backdrop_path"],
            media["vote_average"],
            media["vote_count"]
        ))

        media_id = cursor.lastrowid

        #Insert genres
        for genre in media["genres"]:

            connection.execute("""
                INSERT OR IGNORE INTO Genres (genre_name)
                VALUES (?)
            """, (genre,))

            genre_id = connection.execute(
                "SELECT genre_id FROM Genres WHERE genre_name = ?",
                (genre,)
            ).fetchone()[0]

            connection.execute("""
                INSERT OR IGNORE INTO MediaGenres
                (media_id, genre_id)
                VALUES (?, ?)
            """, (media_id, genre_id))

        #Insert keywords
        for keyword in media["keywords"]:

            connection.execute("""
                INSERT OR IGNORE INTO Keywords (keyword)
                VALUES (?)
            """, (keyword,))

            keyword_id = connection.execute(
                "SELECT keyword_id FROM Keywords WHERE keyword = ?",
                (keyword,)
            ).fetchone()[0]

            connection.execute("""
                INSERT OR IGNORE INTO MediaKeywords
                (media_id, keyword_id)
                VALUES (?, ?)
            """, (media_id, keyword_id))

        #Insert cast
        for actor in media["cast"]:

            connection.execute("""
                INSERT OR IGNORE INTO Actors (actor_name)
                VALUES (?)
            """, (actor,))

            actor_id = connection.execute(
                "SELECT actor_id FROM Actors WHERE actor_name = ?",
                (actor,)
            ).fetchone()[0]

            connection.execute("""
                INSERT OR IGNORE INTO MediaCast
                (media_id, actor_id)
                VALUES (?, ?)
            """, (media_id, actor_id))

        #Insert production countries
        for country_code, country_name in media["production_countries"]:

            connection.execute("""
                INSERT OR IGNORE INTO ProductionCountries (country_code, country_name)
                VALUES (?, ?)
            """, (country_code, country_name))

            connection.execute("""
                INSERT OR IGNORE INTO MediaProductionCountries
                (media_id, country_code)
                VALUES (?, ?)
            """, (media_id, country_code))

        connection.commit()

        print(f"Successfully added {media['title']}!")
        print(f"Internal Movie ID: {media_id}")

        return media_id

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()

#Test Command to get 1 new movie at a time, Once the project is built up should just call the add_media_to_db directly.
def add_one_movie():
    """
    Test command to search for a new movie and then add it to the DB.

    For testing:
    >>> from <file name you are in> import add_one_movie
    >>> add_one_movie()
    """

    title = input("Enter movie title: ").strip()

    year = input("Enter release year (optional): ").strip()

    tmdb_id = get_movie_tmdb_id(
        title,
        int(year) if year else None
    )

    if tmdb_id is None:
        return

    movie = get_tmdb_entry_data(tmdb_id)

    return add_media_to_db(movie)


#Command to add a new user
def add_user(username):
    '''
    Add a user to the database

    username: User name the new user will use.
    The id for the user is automatically incrememnted in the database.
    '''
    if not Path("flicks.db").exists():
        init_db()

    connection = sqlite3.connect("flicks.db")
    connection.execute("PRAGMA foreign_keys = ON")

    cursor = connection.execute(
        """
        INSERT INTO Users (username, created)
        VALUES (?, ?)
        """,
        (username, datetime.now().isoformat())

    )

    user_id = cursor.lastrowid

    connection.commit()
    connection.close()
    print(f"User {username} added with ID {user_id}")
    return user_id

#Command to rate a movie and add the rating to the database
def rate_movie(user_id, media_id, rating):
    '''
    Lets the user rate a movie.

    user_id: The id of the user rating the movie
    media_id: The movie id from the database
    rating: The rating of the movie (0.5 to 5, of 0.5 increments)
    '''
    #Check that the rating is between 0.5 and 5 of increments of half stars
    if rating < 0.5 or rating > 5 or rating * 2 != int(rating * 2):
        print("Rating must be between 0.5 and 5 in increments of 0.5.")
        return

    #Connect to the db
    connection = sqlite3.connect("flicks.db")
    connection.execute("PRAGMA foreign_keys = ON")

    #Get the user and check to make sure the id is valid
    user = connection.execute(
        "SELECT user_id FROM Users WHERE user_id = ?",
        (user_id,)
    ).fetchone()

    if user is None:
        print("User not found.")
        connection.close()
        return

    #Get the movie and check to make sure the id is valid
    movie = connection.execute(
        "SELECT media_id FROM Media WHERE media_id = ?",
        (media_id,)
    ).fetchone()

    if movie is None:
        print("Movie not found.")
        connection.close()
        return

    #Write the data into the database
    connection.execute(
        """
        INSERT INTO UserRatings (user_id, media_id, watched, rating, rated_at)
        VALUES (?, ?, ?, ?, ?)
        ON CONFLICT(user_id, media_id)
        DO UPDATE SET rating = excluded.rating,
                      watched = excluded.watched,
                      rated_at = excluded.rated_at
        """,
        (user_id, media_id, 1, rating, datetime.now().isoformat())
    )

    connection.commit()
    connection.close()

    print(f"Movie {media_id} rated {rating}/5 by user {user_id}.")

#Command to import LetterBoxd ratings.csv
def import_letterboxd_ratings(user_id, csv_path):
    '''
    Allows users to import there letterboxd ratings.

    user_id: The id of the user importing the ratings
    csv_path: The file path of the ratings. (Should always be a letterboxd ratings.csv)
    '''
    connection = sqlite3.connect("flicks.db")

    #Check if the user exists
    user = connection.execute(
        "SELECT user_id FROM Users WHERE user_id = ?",
        (user_id,)
    ).fetchone()

    connection.close()

    if user is None:
        print("User not found.")
        return

    #Keep track of how many get missed for whatever reason.
    imported = 0
    skipped = 0

    with open(csv_path, "r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)

        for row in reader:
            title = row["Name"].strip()
            year = int(row["Year"])
            rating = float(row["Rating"])
            watched_date = row["Date"]

            #Validate rating
            if rating < 0.5 or rating > 5 or rating * 2 != int(rating * 2):
                print(f"Invalid rating for {title}.")
                skipped += 1
                continue

            #Get TMDB ID
            #Letterboxd can have tv shows too so search both movies and tv shows
            match = get_tmdb_id_and_type(title, year)

            if match is None:
                print(f"Could not find {title}.")
                skipped += 1
                continue

            tmdb_id, media_type = match

            #Get movie metadata and add to database, if it is already in it the functions skip it.
            media = get_tmdb_entry_data(tmdb_id, media_type)
            media_id = add_media_to_db(media)

            if media_id is None:
                skipped += 1
                continue

            #Add or update user rating
            connection = sqlite3.connect("flicks.db")
            connection.execute("PRAGMA foreign_keys = ON")

            #Add it to the database
            connection.execute(
                """
                INSERT INTO UserRatings (user_id, media_id, watched, rating, rated_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(user_id, media_id)
                DO UPDATE SET
                    watched = excluded.watched,
                    rating = excluded.rating,
                    rated_at = excluded.rated_at
                """,
                (user_id, media_id, 1, rating, watched_date)
            )

            connection.commit()
            connection.close()

            imported += 1
            print(f"Imported: {title} ({year}) - {rating}/5")

    print(f"\nImport complete: {imported} imported, {skipped} skipped.")

#Make a test command that can request the system to get 1 new movie.
#   What is the best system to get a new movie?
#       Base it off of either TMDB most popular?
#       Should we get all the movies from the Movielens 32M first then do TMDB?
#       Could probably add apart of the search bar that any movie searched for but not included gets pulled from TMDB

#Testing


def test_get_top_500_movies():

    api_key = get_api_key()

    imported = 0

    #TMDB returns up to 20 movies per page
    for page in range(1, 200):

        response = requests.get(
            f"{TMDB_URL}/movie/popular",
            params={
                "api_key": api_key,
                "page": page,
                "include_adult": False
            }
        )

        response.raise_for_status()

        movies = response.json().get("results", [])

        if not movies:
            break

        for movie in movies:

            try:
                # Get full movie information from TMDB
                movie_data = get_tmdb_entry_data(movie["id"])

                # Add movie and its associated data to SQLite
                add_media_to_db(movie_data)

                imported += 1

                print(f"Imported {imported}/500: {movie_data['title']}")

            except Exception as e:
                print(f"Failed to import {movie.get('title')}: {e}")

            if imported >= 4000:
                break

        if imported >= 4000:
            break

    print(f"\nFinished! Imported {imported} movies.")


#Still need commands to add tv show episodes into the database and need a command to rate a tv show episode (or just do the entire show?)
#Should probably add a table to the database which describes how a movie was added to the database, that way we can do a pull on TMDB to check for new media, if a show was already impoted from TMDB then we stop the check as we would have gotten to that part of the new tab already before.

if __name__ == "__main__":
    user = str(input("Enter username: "))
    add_user(user)
    test_get_top_500_movies()
    import_letterboxd_ratings(1, 'ratings.csv')