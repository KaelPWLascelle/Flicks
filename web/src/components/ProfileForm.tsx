import { useRef, useState } from "react";
import type { Profile } from "../data/fakeProfiles";
import { imageFileToAvatar } from "../utils";
import Avatar from "./Avatar";

export type ProfileFields = {
  name: string;
  pin: string | null;
  avatar: string | null;
};

type Props = {
  title: string;
  previewId: number; // used to pick the letter colour in the preview
  initial?: Profile;
  onSave: (fields: ProfileFields) => void;
  onCancel: () => void;
  onDelete?: () => void; // only shown when editing an existing profile
};

// The form for adding a profile and for editing one.
export default function ProfileForm({ title, previewId, initial, onSave, onCancel, onDelete }: Props) {
  const [name, setName] = useState(initial?.name ?? "");
  const [pin, setPin] = useState(initial?.pin ?? "");
  const [avatar, setAvatar] = useState<string | null>(initial?.avatar ?? null);
  const [error, setError] = useState("");
  const fileInput = useRef<HTMLInputElement>(null);

  async function pickPicture(file: File | undefined) {
    if (!file) return;
    try {
      setAvatar(await imageFileToAvatar(file));
      setError("");
    } catch {
      setError("That file couldn't be used as a picture. Try a JPG or PNG.");
    }
  }

  function save() {
    const trimmed = name.trim();
    if (!trimmed) {
      setError("Give the profile a name.");
      return;
    }
    const cleanPin = pin.trim();
    if (cleanPin && !/^\d{4,8}$/.test(cleanPin)) {
      setError("A PIN must be 4 to 8 digits.");
      return;
    }
    onSave({ name: trimmed, pin: cleanPin || null, avatar });
  }

  function remove() {
    if (onDelete && window.confirm(`Delete ${initial?.name}? Their ratings and history will be deleted too.`)) {
      onDelete();
    }
  }

  return (
    <div className="profile-form fade-in">
      <h1 className="welcome-title">{title}</h1>

      <div className="profile-form-picture">
        <Avatar id={previewId} name={name || "?"} avatar={avatar} />
        <div className="rate">
          <button className="rate-btn" onClick={() => fileInput.current?.click()}>
            {avatar ? "Change picture" : "Add picture"}
          </button>
          {avatar && (
            <button className="rate-btn" onClick={() => setAvatar(null)}>
              Remove picture
            </button>
          )}
        </div>
        <input
          ref={fileInput}
          type="file"
          accept="image/*"
          hidden
          onChange={(e) => {
            pickPicture(e.target.files?.[0]);
            e.target.value = "";
          }}
        />
      </div>

      <label className="field">
        <span>Name</span>
        <input
          className="search"
          value={name}
          maxLength={20}
          autoFocus
          onChange={(e) => setName(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && save()}
        />
      </label>

      <label className="field">
        <span>PIN (optional)</span>
        <input
          className="search"
          type="password"
          inputMode="numeric"
          placeholder="Leave empty for no PIN"
          value={pin}
          onChange={(e) => setPin(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && save()}
        />
      </label>

      {error && <p className="meta form-error">{error}</p>}

      <div className="rate">
        <button className="play" onClick={save}>
          Save
        </button>
        <button className="rate-btn" onClick={onCancel}>
          Cancel
        </button>
      </div>

      {onDelete && (
        <button className="danger-link" onClick={remove}>
          Delete this profile
        </button>
      )}
    </div>
  );
}