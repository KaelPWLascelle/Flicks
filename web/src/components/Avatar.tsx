import { avatarColor } from "../utils";

type Props = {
  id: number;
  name: string;
  avatar: string | null;
};

// A profile's circle: their picture if they have one, otherwise their first letter.
export default function Avatar({ id, name, avatar }: Props) {
  return (
    <span className="avatar" style={avatar ? undefined : { background: avatarColor(id) }}>
      {avatar ? <img src={avatar} alt="" /> : (name.trim()[0] ?? "?").toUpperCase()}
    </span>
  );
}