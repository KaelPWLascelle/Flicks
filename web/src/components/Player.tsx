import { useEffect, useRef, useState } from "react";
import type { Movie } from "../data/fakeMovies";

type Props = {
  movie: Movie;
  onClose: () => void;
  onProgress: (seconds: number) => void;
  onRate: (rating: 1 | -1 | null) => void;
};

export default function Player({ movie, onClose, onProgress, onRate }: Props) {
  const videoRef = useRef<HTMLVideoElement>(null);
  const lastSaved = useRef(0);
  const [error, setError] = useState(false);
  const [ended, setEnded] = useState(false);

  function close() {
    if (videoRef.current && !ended) onProgress(videoRef.current.currentTime);
    onClose();
  }

  useEffect(() => {
    // Save the exact spot if the tab is closed or the phone switches apps.
    function saveNow() {
      if (videoRef.current && !videoRef.current.ended) {
        onProgress(videoRef.current.currentTime);
      }
    }
    // Escape leaves the player (unless the video is fullscreen,
    // where Escape just exits fullscreen).
    function onKey(e: KeyboardEvent) {
      if (e.key === "Escape" && !document.fullscreenElement) {
        saveNow();
        onClose();
      }
    }
    window.addEventListener("pagehide", saveNow);
    window.addEventListener("keydown", onKey);
    return () => {
      window.removeEventListener("pagehide", saveNow);
      window.removeEventListener("keydown", onKey);
    };
  }, [onProgress, onClose]);

  return (
    <div className="player">
      <button className="back" onClick={close}>
        ← Back
      </button>

      {error || !movie.video ? (
        <p>This video can't be played in your browser.</p>
      ) : (
        <video
          ref={videoRef}
          src={movie.video}
          controls
          autoPlay
          playsInline
          onLoadedMetadata={(e) => {
            e.currentTarget.currentTime = movie.position_seconds;
          }}
          onTimeUpdate={(e) => {
            const time = e.currentTarget.currentTime;
            if (Math.abs(time - lastSaved.current) >= 5) {
              lastSaved.current = time;
              onProgress(time);
            }
          }}
          onEnded={() => {
            onProgress(0);
            setEnded(true);
          }}
          onError={() => setError(true)}
        />
      )}

      {ended && (
        <div className="end-prompt">
          <p>Did you like {movie.title}?</p>
          <div className="rate">
            <button className="rate-btn" onClick={() => { onRate(1); onClose(); }}>
              Like
            </button>
            <button className="rate-btn" onClick={() => { onRate(-1); onClose(); }}>
              Not for me
            </button>
            <button className="rate-btn" onClick={onClose}>
              Skip
            </button>
          </div>
        </div>
      )}
    </div>
  );
}