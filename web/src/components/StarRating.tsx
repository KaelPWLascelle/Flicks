import { useId, useRef, useState, type KeyboardEvent } from "react";

// Ratings go from 0.5 to 5 stars in half-star steps, the same scale as the
// database (UserRatings.rating) and Letterboxd, so imported ratings fit as-is.
const MIN_RATING = 0.5;
const MAX_RATING = 5;
const STEP = 0.5;
const STARS = 5;

type Props = {
    value: number | null; // null = not rated
    onChange: (rating: number | null) => void;
    label?: string; // read out by screen readers
};

function clamp(rating: number): number {
    return Math.min(MAX_RATING, Math.max(MIN_RATING, rating));
}

// One star, filled by "fill" (0, 0.5 or 1). A clip path draws half stars.
function Star({ fill }: { fill: number }) {
    const clipId = useId();
    const path =
        "M12 2.5l2.9 6.1 6.6.8-4.9 4.6 1.3 6.6L12 17.3l-5.9 3.3 1.3-6.6-4.9-4.6 6.6-.8z";
    return (
        <svg viewBox="0 0 24 24" className="star" aria-hidden="true">
            <defs>
                <clipPath id={clipId}>
                    <rect x="0" y="0" width={24 * fill} height="24" />
                </clipPath>
            </defs>
            <path d={path} className="star-empty" />
            {fill > 0 && <path d={path} className="star-full" clipPath={`url(#${clipId})`} />}
        </svg>
    );
}

// Tap or drag across the stars to rate: the left half of a star gives a
// half star. On a keyboard, arrow keys move by half a star and Delete clears.
// It is one slider for screen readers, and the whole row is the touch target,
// so it stays easy to hit on a phone.
export default function StarRating({ value, onChange, label = "Your rating" }: Props) {
    const ref = useRef<HTMLDivElement>(null);
    const [preview, setPreview] = useState<number | null>(null);
    const dragging = useRef(false);

    function ratingAt(clientX: number): number {
        const box = ref.current!.getBoundingClientRect();
        const fraction = (clientX - box.left) / box.width;
        return clamp(Math.ceil(fraction * STARS / STEP) * STEP);
    }

    function onKeyDown(e: KeyboardEvent) {
        const current = value ?? 0;
        let next: number | null | undefined;
        if (e.key === "ArrowRight" || e.key === "ArrowUp") next = clamp(current + STEP);
        else if (e.key === "ArrowLeft" || e.key === "ArrowDown") next = clamp(current - STEP);
        else if (e.key === "Home") next = MIN_RATING;
        else if (e.key === "End") next = MAX_RATING;
        else if (e.key === "Delete" || e.key === "Backspace") next = null;
        if (next !== undefined) {
            e.preventDefault();
            onChange(next);
        }
    }

    const shown = preview ?? value ?? 0;

    return (
        <div
            ref={ref}
            className="stars"
            role="slider"
            tabIndex={0}
            aria-label={label}
            aria-valuemin={MIN_RATING}
            aria-valuemax={MAX_RATING}
            aria-valuenow={value ?? undefined}
            aria-valuetext={value === null ? "Not rated" : `${value} out of 5 stars`}
            onKeyDown={onKeyDown}
            onPointerDown={(e) => {
                dragging.current = true;
                e.currentTarget.setPointerCapture(e.pointerId);
                setPreview(ratingAt(e.clientX));
            }}
            onPointerMove={(e) => {
                // Show the rating under the pointer while dragging, or while hovering
                // with a mouse. Touch screens only get this while the finger is down.
                if (dragging.current || e.pointerType === "mouse") setPreview(ratingAt(e.clientX));
            }}
            onPointerUp={(e) => {
                if (!dragging.current) return;
                dragging.current = false;
                setPreview(null);
                onChange(ratingAt(e.clientX));
            }}
            onPointerCancel={() => {
                dragging.current = false;
                setPreview(null);
            }}
            onPointerLeave={() => {
                if (!dragging.current) setPreview(null);
            }}
        >
            {Array.from({ length: STARS }, (_, i) => (
                <Star key={i} fill={Math.min(1, Math.max(0, shown - i))} />
            ))}
        </div>
    );
}