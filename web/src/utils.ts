// Small helpers shared by several components.

// A muted colour picked from the movie's id, used when there's no poster.
// The same id always gets the same colour, on the card and the details page.
export function placeholderColor(id: number): string {
  const hue = (id * 137) % 360;
  return `hsl(${hue}, 35%, 28%)`;
}

// 78 -> "1h 18m", 45 -> "45m"
export function formatRuntime(minutes: number): string {
  const hours = Math.floor(minutes / 60);
  const rest = minutes % 60;
  return hours > 0 ? `${hours}h ${rest}m` : `${rest}m`;
}

// Turns a picture the user picked into a small square image, cropped from the
// centre. Shrinking it keeps saved profiles small, and the picture never
// leaves this computer.
export function imageFileToAvatar(file: File, size = 256): Promise<string> {
  return new Promise((resolve, reject) => {
    const url = URL.createObjectURL(file);
    const img = new Image();
    img.onload = () => {
      const side = Math.min(img.width, img.height);
      const canvas = document.createElement("canvas");
      canvas.width = size;
      canvas.height = size;
      const ctx = canvas.getContext("2d");
      if (!ctx) {
        URL.revokeObjectURL(url);
        reject(new Error("Canvas not supported"));
        return;
      }
      ctx.drawImage(
        img,
        (img.width - side) / 2,
        (img.height - side) / 2,
        side,
        side,
        0,
        0,
        size,
        size
      );
      URL.revokeObjectURL(url);
      resolve(canvas.toDataURL("image/jpeg", 0.85));
    };
    img.onerror = () => {
      URL.revokeObjectURL(url);
      reject(new Error("That file isn't an image we can read"));
    };
    img.src = url;
  });
}

// The colour behind a profile's letter when it has no picture.
export function avatarColor(id: number): string {
  const hue = (id * 137) % 360;
  return `hsl(${hue}, 40%, 32%)`;
}
// Star ratings for display: 4.5 -> "4½", 3 -> "3"
export function formatRating(rating: number): string {
  return Number.isInteger(rating) ? `${rating}` : `${Math.floor(rating)}½`;
}