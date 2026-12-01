import { useEffect } from "react";

type Props = {
  onDone: () => void;
};

// Full-screen opening animation. It plays once when the app loads,
// then hands over to the profile screen. Click or press any key to skip.
export default function Intro({ onDone }: Props) {
  useEffect(() => {
    // Backup timer in case the browser never fires the animation's end event.
    const timer = setTimeout(onDone, 3200);
    const skip = () => onDone();
    window.addEventListener("keydown", skip);
    return () => {
      clearTimeout(timer);
      window.removeEventListener("keydown", skip);
    };
  }, [onDone]);

  return (
    <div
      className="intro"
      onClick={onDone}
      onAnimationEnd={(e) => {
        // Only the whole screen's fade-out ends the intro, not the pieces inside it.
        if (e.target === e.currentTarget) onDone();
      }}
    >
      <div className="intro-logo" role="img" aria-label="Flicks">
        <svg viewBox="0 0 48 48" aria-hidden="true">
          <g className="intro-lines">
            <line className="intro-line" x1="2" y1="17" x2="8" y2="17" stroke="var(--accent)" strokeWidth="2.5" strokeLinecap="round" />
            <line className="intro-line" x1="0.5" y1="24" x2="8" y2="24" stroke="var(--accent)" strokeWidth="2.5" strokeLinecap="round" />
            <line className="intro-line" x1="3" y1="31" x2="8" y2="31" stroke="var(--accent)" strokeWidth="2.5" strokeLinecap="round" />
          </g>
          <g className="intro-frame">
            <g transform="skewX(-8) translate(4 0)">
              <rect x="12" y="9" width="33" height="30" rx="7" fill="var(--accent)" />
              <circle cx="17" cy="15" r="1.6" fill="var(--accent-text)" />
              <circle cx="17" cy="24" r="1.6" fill="var(--accent-text)" />
              <circle cx="17" cy="33" r="1.6" fill="var(--accent-text)" />
              <circle cx="40" cy="15" r="1.6" fill="var(--accent-text)" />
              <circle cx="40" cy="24" r="1.6" fill="var(--accent-text)" />
              <circle cx="40" cy="33" r="1.6" fill="var(--accent-text)" />
              <path d="M24.5 17 L24.5 31 L35 24 Z" fill="var(--accent-text)" />
            </g>
          </g>
        </svg>
        <span className="intro-word">flicks</span>
      </div>
    </div>
  );
}