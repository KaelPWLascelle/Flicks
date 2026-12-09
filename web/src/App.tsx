import { useEffect, useState } from "react";
import { fakeMovies, type Movie } from "./data/fakeMovies";
import { fakeProfiles, type Profile } from "./data/fakeProfiles";
import { useSavedState } from "./useSavedState";
import Row from "./components/Row";
import MovieDetails from "./components/MovieDetails";
import Player from "./components/Player";
import ProfilePicker from "./components/ProfilePicker";
import MyData from "./components/MyData";
import Logo from "./components/Logo";
import Avatar from "./components/Avatar";
import Intro from "./components/Intro";
import type { ProfileFields } from "./components/ProfileForm";

// Bump this when you change the fake data, so browsers drop their old saved copy.
const DATA_VERSION = 2; // 2: ratings changed from like/dislike to 0.5-5 stars

// A new profile starts with no ratings and nothing in progress.
const freshMovies: Movie[] = fakeMovies.map((m) => ({
  ...m,
  rating: null,
  position_seconds: 0,
}));

// Which screen is showing. Only one can be true at a time,
// and the details and player screens always know which movie they're for.
type Screen =
  | { name: "home" }
  | { name: "details"; movieId: number }
  | { name: "player"; movieId: number }
  | { name: "data" };

const HOME: Screen = { name: "home" };

export default function App() {
  const [profiles, setProfiles] = useSavedState<Profile[]>(
    `flicks:v${DATA_VERSION}:profiles`,
    fakeProfiles
  );
  const [moviesByProfile, setMoviesByProfile] = useSavedState<Record<number, Movie[]>>(
    `flicks:v${DATA_VERSION}:movies`,
    { 1: fakeMovies, 2: freshMovies }
  );
  const [profileId, setProfileId] = useState<number | null>(null);
  const [screen, setScreen] = useState<Screen>(HOME);
  const [search, setSearch] = useState("");
  const [introDone, setIntroDone] = useState(false);

  // The browser's Back button (and the back swipe on phones) moves between screens.
  useEffect(() => {
    function onPopState(e: PopStateEvent) {
      setScreen((e.state as Screen | null) ?? HOME);
    }
    window.addEventListener("popstate", onPopState);
    return () => window.removeEventListener("popstate", onPopState);
  }, []);

  // Go forward to a screen, adding it to the browser's history.
  function go(next: Screen) {
    window.history.pushState(next, "");
    setScreen(next);
    window.scrollTo(0, 0);
  }

  // Go back one screen, the same as pressing the browser's Back button.
  function back() {
    window.history.back();
  }

  const currentProfile = profiles.find((p) => p.id === profileId) ?? null;
  const movies = profileId !== null ? moviesByProfile[profileId] ?? freshMovies : [];
  const movieOnScreen =
    screen.name === "details" || screen.name === "player"
      ? movies.find((m) => m.movielens_id === screen.movieId) ?? null
      : null;

  function updateMovies(update: (prev: Movie[]) => Movie[]) {
    if (profileId === null) return;
    setMoviesByProfile((all) => ({
      ...all,
      [profileId]: update(all[profileId] ?? freshMovies),
    }));
  }

  function saveProgress(id: number, seconds: number) {
    updateMovies((prev) =>
      prev.map((m) =>
        m.movielens_id === id ? { ...m, position_seconds: Math.floor(seconds) } : m
      )
    );
  }

  function rate(id: number, rating: number | null) {
    updateMovies((prev) =>
      prev.map((m) => (m.movielens_id === id ? { ...m, rating } : m))
    );
  }

  function clearRatings() {
    updateMovies((prev) => prev.map((m) => ({ ...m, rating: null })));
  }

  function clearHistory() {
    updateMovies((prev) => prev.map((m) => ({ ...m, position_seconds: 0 })));
  }

  function createProfile(fields: ProfileFields) {
    const id = Math.max(0, ...profiles.map((p) => p.id)) + 1;
    setProfiles((prev) => [...prev, { id, ...fields }]);
    setMoviesByProfile((all) => ({ ...all, [id]: freshMovies }));
  }

  function updateProfile(id: number, fields: ProfileFields) {
    setProfiles((prev) => prev.map((p) => (p.id === id ? { ...p, ...fields } : p)));
  }

  // Deleting a profile also deletes its ratings and watch history.
  function deleteProfile(id: number) {
    setProfiles((prev) => prev.filter((p) => p.id !== id));
    setMoviesByProfile((all) => {
      const rest = { ...all };
      delete rest[id];
      return rest;
    });
  }

  function chooseProfile(profile: Profile) {
    window.history.replaceState(HOME, "");
    setScreen(HOME);
    setProfileId(profile.id);
  }

  function switchProfile() {
    window.history.replaceState(HOME, "");
    setScreen(HOME);
    setSearch("");
    setProfileId(null);
  }

  if (!introDone) {
    return <Intro onDone={() => setIntroDone(true)} />;
  }

  if (currentProfile === null) {
    return (
      <main>
        <ProfilePicker
          profiles={profiles}
          onChoose={chooseProfile}
          onCreate={createProfile}
          onUpdate={updateProfile}
          onDelete={deleteProfile}
        />
      </main>
    );
  }

  if (screen.name === "data") {
    return (
      <main>
        <MyData
          profileName={currentProfile.name}
          movies={movies}
          onBack={back}
          onClearRatings={clearRatings}
          onClearHistory={clearHistory}
        />
      </main>
    );
  }

  if (screen.name === "player" && movieOnScreen) {
    return (
      <Player
        movie={movieOnScreen}
        onClose={back}
        onProgress={(seconds) => saveProgress(movieOnScreen.movielens_id, seconds)}
        onRate={(rating) => rate(movieOnScreen.movielens_id, rating)}
      />
    );
  }

  if (screen.name === "details" && movieOnScreen) {
    return (
      <main>
        <MovieDetails
          movie={movieOnScreen}
          onBack={back}
          onPlay={() => go({ name: "player", movieId: movieOnScreen.movielens_id })}
          onRate={(rating) => rate(movieOnScreen.movielens_id, rating)}
        />
      </main>
    );
  }

  const select = (movie: Movie) => go({ name: "details", movieId: movie.movielens_id });
  const continueWatching = movies.filter((m) => m.position_seconds > 0);
  const notRated = movies.filter((m) => m.rating === null);
  const results = movies.filter((m) =>
    m.title.toLowerCase().includes(search.trim().toLowerCase())
  );

  return (
    <main>
      <header className="top-bar">
        <h1>
          <Logo size={32} />
        </h1>
        <div className="rate">
          <button className="rate-btn" onClick={() => go({ name: "data" })}>
            My data
          </button>
          <button className="rate-btn switch-btn" onClick={switchProfile}>
            <Avatar id={currentProfile.id} name={currentProfile.name} avatar={currentProfile.avatar} />
            {currentProfile.name} · Switch
          </button>
        </div>
      </header>

      <input
        className="search"
        type="search"
        placeholder="Search movies"
        aria-label="Search movies"
        value={search}
        onChange={(e) => setSearch(e.target.value)}
      />

      {search.trim() ? (
        results.length > 0 ? (
          <Row title={`Results for "${search.trim()}"`} movies={results} onSelect={select} />
        ) : (
          <p className="meta empty">No movies match "{search.trim()}".</p>
        )
      ) : (
        <>
          <Row title="Continue watching" movies={continueWatching} onSelect={select} />
          <Row title="Best Options for You" movies={notRated} onSelect={select} />
          <Row title="All movies" movies={movies} onSelect={select} />
        </>
      )}
    </main>
  );
}