import { useEffect, useState } from "react";

// Works like useState, but also saves the value in the browser's localStorage,
// so it survives a page refresh. The data never leaves this computer.
// This is a stand-in until the backend's database stores it.
export function useSavedState<T>(key: string, initial: T) {
  const [value, setValue] = useState<T>(() => {
    try {
      const saved = localStorage.getItem(key);
      return saved ? (JSON.parse(saved) as T) : initial;
    } catch {
      return initial;
    }
  });

  useEffect(() => {
    try {
      localStorage.setItem(key, JSON.stringify(value));
    } catch {
      // Storage is full or blocked: keep working, just without saving.
    }
  }, [key, value]);

  return [value, setValue] as const;
}