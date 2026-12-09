import type { Movie } from "../data/fakeMovies";
import { formatRating } from "../utils";

type Props = {
  profileName: string;
  movies: Movie[];
  onBack: () => void;
  onClearRatings: () => void;
  onClearHistory: () => void;
};

export default function MyData({
  profileName,
  movies,
  onBack,
  onClearRatings,
  onClearHistory,
}: Props) {
  // Highest rated first.
  const rated = movies
    .filter((m) => m.rating !== null)
    .sort((a, b) => (b.rating ?? 0) - (a.rating ?? 0));
  const history = movies.filter((m) => m.position_seconds > 0);

  function exportData() {
    const data = {
      profile: profileName,
      exported_at: new Date().toISOString(),
      ratings: movies
        .filter((m) => m.rating !== null)
        .map((m) => ({ movielens_id: m.movielens_id, title: m.title, rating: m.rating })),
      history: history.map((m) => ({
        movielens_id: m.movielens_id,
        title: m.title,
        position_seconds: m.position_seconds,
      })),
    };
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `flicks-${profileName.toLowerCase()}-data.json`;
    link.click();
    URL.revokeObjectURL(url);
  }

  function clearRatings() {
    if (window.confirm("Delete all your ratings? This can't be undone.")) onClearRatings();
  }

  function clearHistory() {
    if (window.confirm("Delete your watch history? This can't be undone.")) onClearHistory();
  }

  const minutes = (seconds: number) => `${Math.floor(seconds / 60)} min in`;

  return (
    <section className="my-data">
      <button className="back" onClick={onBack}>
        ← Back
      </button>
      <h1>My data</h1>
      <p className="meta">
        Everything here is stored only on this computer, for the profile {profileName}.
      </p>

      <h2>Ratings ({rated.length})</h2>
      {rated.length === 0 ? (
        <p className="meta">Nothing yet.</p>
      ) : (
        <ul>
          {rated.map((m) => (
            <li key={m.movielens_id}>
              {m.title} <span className="meta">· ★ {formatRating(m.rating!)}</span>
            </li>
          ))}
        </ul>
      )}

      <h2>Watch history ({history.length})</h2>
      {history.length === 0 ? (
        <p className="meta">Nothing yet.</p>
      ) : (
        <ul>
          {history.map((m) => (
            <li key={m.movielens_id}>
              {m.title} <span className="meta">· {minutes(m.position_seconds)}</span>
            </li>
          ))}
        </ul>
      )}

      <div className="rate">
        <button className="play" onClick={exportData}>
          Export my data
        </button>
        <button className="rate-btn" onClick={clearRatings}>
          Delete ratings
        </button>
        <button className="rate-btn" onClick={clearHistory}>
          Delete history
        </button>
      </div>
    </section>
  );
}