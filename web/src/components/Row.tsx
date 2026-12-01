import type { Movie } from "../data/fakeMovies";
import MovieCard from "./Moviecard";

type Props = {
  title: string;
  movies: Movie[];
  onSelect: (movie: Movie) => void;
};

export default function Row({ title, movies, onSelect }: Props) {
  if (movies.length === 0) return null;
  return (
    <section className="row">
      <h2>{title}</h2>
      <div className="row-scroll">
        {movies.map((movie) => (
          <MovieCard key={movie.movielens_id} movie={movie} onSelect={onSelect} />
        ))}
      </div>
    </section>
  );
}