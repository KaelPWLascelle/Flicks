import { useState } from "react";
import type { Profile } from "../data/fakeProfiles";
import Logo from "./Logo";
import Avatar from "./Avatar";
import ProfileForm, { type ProfileFields } from "./ProfileForm";

type Props = {
  profiles: Profile[];
  onChoose: (profile: Profile) => void;
  onCreate: (fields: ProfileFields) => void;
  onUpdate: (id: number, fields: ProfileFields) => void;
  onDelete: (id: number) => void;
};

// What a PIN is being asked for: to open the profile, or to edit it.
type Locked = { profile: Profile; then: "open" | "edit" };

export default function ProfilePicker({ profiles, onChoose, onCreate, onUpdate, onDelete }: Props) {
  const [managing, setManaging] = useState(false);
  const [adding, setAdding] = useState(false);
  const [editing, setEditing] = useState<Profile | null>(null);
  const [locked, setLocked] = useState<Locked | null>(null);
  const [pinInput, setPinInput] = useState("");
  const [pinError, setPinError] = useState(false);

  const nextId = Math.max(0, ...profiles.map((p) => p.id)) + 1;

  function tap(profile: Profile) {
    const then = managing ? "edit" : "open";
    if (profile.pin) {
      setLocked({ profile, then });
      setPinInput("");
      setPinError(false);
    } else if (then === "edit") {
      setEditing(profile);
    } else {
      onChoose(profile);
    }
  }

  function checkPin() {
    if (!locked) return;
    if (pinInput !== locked.profile.pin) {
      setPinError(true);
      return;
    }
    if (locked.then === "edit") {
      setEditing(locked.profile);
    } else {
      onChoose(locked.profile);
    }
    setLocked(null);
  }

  if (locked) {
    return (
      <section className="welcome">
        <div className="welcome-logo">
          <Logo size={44} />
        </div>
        <Avatar id={locked.profile.id} name={locked.profile.name} avatar={locked.profile.avatar} />
        <h1 className="welcome-title">Enter PIN for {locked.profile.name}</h1>
        <div className="welcome-form">
          <input
            className="search"
            type="password"
            inputMode="numeric"
            aria-label="PIN"
            autoFocus
            value={pinInput}
            onChange={(e) => setPinInput(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && checkPin()}
          />
          {pinError && <p className="meta form-error">Wrong PIN, try again.</p>}
          <div className="rate">
            <button className="play" onClick={checkPin}>
              Continue
            </button>
            <button className="rate-btn" onClick={() => setLocked(null)}>
              Back
            </button>
          </div>
        </div>
      </section>
    );
  }

  if (adding) {
    return (
      <section className="welcome">
        <ProfileForm
          title="Add a profile"
          previewId={nextId}
          onSave={(fields) => {
            onCreate(fields);
            setAdding(false);
          }}
          onCancel={() => setAdding(false)}
        />
      </section>
    );
  }

  if (editing) {
    return (
      <section className="welcome">
        <ProfileForm
          title="Edit profile"
          previewId={editing.id}
          initial={editing}
          onSave={(fields) => {
            onUpdate(editing.id, fields);
            setEditing(null);
          }}
          onCancel={() => setEditing(null)}
          onDelete={() => {
            onDelete(editing.id);
            setEditing(null);
          }}
        />
      </section>
    );
  }

  return (
    <section className="welcome">
      <div className="welcome-logo">
        <Logo size={56} />
      </div>
      <h1 className="welcome-title">{managing ? "Manage profiles" : "Who's watching?"}</h1>

      <div className="welcome-profiles">
        {profiles.map((p, i) => (
          <button
            key={p.id}
            className={managing ? "profile-btn managing" : "profile-btn pop-in"}
            style={{ animationDelay: `${0.25 + i * 0.08}s` }}
            onClick={() => tap(p)}
            aria-label={managing ? `Edit ${p.name}` : p.name}
          >
            <span className="avatar-wrap">
              <Avatar id={p.id} name={p.name} avatar={p.avatar} />
              {managing && (
                <span className="edit-badge" aria-hidden="true">
                  ✎
                </span>
              )}
            </span>
            <span>{p.name}</span>
            {p.pin && <span className="meta">PIN</span>}
          </button>
        ))}

        {!managing && (
          <button
            className="profile-btn pop-in"
            style={{ animationDelay: `${0.25 + profiles.length * 0.08}s` }}
            onClick={() => setAdding(true)}
          >
            <span className="avatar avatar-add">+</span>
            <span>Add profile</span>
          </button>
        )}
      </div>

      {profiles.length > 0 && (
        <button
          className={managing ? "play" : "rate-btn"}
          onClick={() => setManaging(!managing)}
        >
          {managing ? "Done" : "Manage profiles"}
        </button>
      )}
    </section>
  );
}