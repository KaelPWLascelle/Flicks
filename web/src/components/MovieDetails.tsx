import type { Movie } from "../data/fakeMovies";
import { formatRuntime, placeholderColor } from "../utils";

type Props = {
  movie: Movie;
  onBack: () => void;
  onPlay: () => void;
  onRate: (rating: 1 | -1 | null) => void;
};

export default function MovieDetails({ movie, onBack, onPlay, onRate }: Props) {
  const length = formatRuntime(movie.runtime);

  return (
    <section className="details">
      <button className="back" onClick={onBack}>
        ← Back
      </button>

      <div className="details-top">
        <div
          className="poster details-poster"
          style={movie.poster ? undefined : { background: placeholderColor(movie.movielens_id) }}
        >
          {movie.poster ? <img src={movie.poster} alt="" /> : movie.title}
        </div>

        <div className="details-info">
          <h1>{movie.title}</h1>
          <p className="meta">
            {movie.release_date} · {length} · {movie.genres.join(", ")}
          </p>
          <p className="reason">Why this pick: {movie.reason}</p>

          {movie.playable ? (
            <button className="play" onClick={onPlay}>
              {movie.position_seconds > 0 ? "Resume" : "Play"}
            </button>
          ) : (
            <p className="meta">No video file for this movie yet.</p>
          )}

          <div className="rate">
            <button
              className={movie.rating === 1 ? "rate-btn active" : "rate-btn"}
              aria-pressed={movie.rating === 1}
              onClick={() => onRate(movie.rating === 1 ? null : 1)}
            >
              Like
            </button>
            <button
              className={movie.rating === -1 ? "rate-btn active" : "rate-btn"}
              aria-pressed={movie.rating === -1}
              onClick={() => onRate(movie.rating === -1 ? null : -1)}
            >
              Not for me
            </button>
          </div>
        </div>
      </div>

      <p>{movie.overview}</p>
      <p className="meta">Director: {movie.director}</p>
      <p className="meta">Cast: {movie.cast.join(", ")}</p>
    </section>
  );
}