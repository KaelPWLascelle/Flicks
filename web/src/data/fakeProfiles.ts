export type Profile = {
  id: number;
  name: string;
  pin: string | null; // optional PIN
  avatar: string | null; // optional picture, stored as an image data URL
};

export const fakeProfiles: Profile[] = [
  { id: 1, name: "Billy-Bob", pin: null, avatar: null },
  { id: 2, name: "Guest", pin: "1234", avatar: null },
];