import type { Movie } from "../data/fakeMovies";
import { placeholderColor } from "../utils";

type Props = {
  movie: Movie;
  onSelect: (movie: Movie) => void;
};

export default function MovieCard({ movie, onSelect }: Props) {
  const percent = Math.min(100, (movie.position_seconds / (movie.runtime * 60)) * 100);

  return (
    <button className="card" onClick={() => onSelect(movie)}>
      <div
        className="poster"
        style={movie.poster ? undefined : { background: placeholderColor(movie.movielens_id) }}
      >
        {movie.poster ? <img src={movie.poster} alt="" /> : movie.title}
        {movie.position_seconds > 0 && (
          <div className="progress" aria-hidden="true">
            <span style={{ width: `${percent}%` }} />
          </div>
        )}
      </div>
      <span className="card-title">{movie.title}</span>
      <span className="card-year">{movie.release_date}</span>
    </button>
  );
}