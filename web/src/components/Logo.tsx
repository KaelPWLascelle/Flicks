type Props = {
  size?: number;
};

export default function Logo({ size = 40 }: Props) {
  return (
    <span className="logo">
      <svg width={size} height={size} viewBox="0 0 48 48" aria-hidden="true">
        <g className="logo-lines">
          <line x1="2" y1="17" x2="8" y2="17" stroke="var(--accent)" strokeWidth="2.5" strokeLinecap="round" />
          <line x1="0.5" y1="24" x2="8" y2="24" stroke="var(--accent)" strokeWidth="2.5" strokeLinecap="round" />
          <line x1="3" y1="31" x2="8" y2="31" stroke="var(--accent)" strokeWidth="2.5" strokeLinecap="round" />
        </g>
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
      </svg>
      <span className="logo-text" style={{ fontSize: size * 0.7 }}>
        flicks
      </span>
    </span>
  );
}