import type { Movie } from "../data/fakeMovies";
import { formatRuntime, placeholderColor } from "../utils";
import StarRating from "./StarRating";

type Props = {
  movie: Movie;
  onBack: () => void;
  onPlay: () => void;
  onRate: (rating: number | null) => void;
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

          <div className="rating-row">
            <StarRating value={movie.rating} onChange={onRate} />
            {movie.rating !== null && (
              <button className="rate-btn" onClick={() => onRate(null)}>
                Clear rating
              </button>
            )}
          </div>
        </div>
      </div>

      <p>{movie.overview}</p>
      <p className="meta">Director: {movie.director}</p>
      <p className="meta">Cast: {movie.cast.join(", ")}</p>
    </section>
  );
}