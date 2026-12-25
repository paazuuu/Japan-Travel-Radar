// The admin screen shows data fetched with the server's own key, so the screen
// itself needs a login: HTTP Basic, any user name, password = ADMIN_API_KEY.

export function adminConfigured(): boolean {
  const key = process.env.ADMIN_API_KEY ?? "";
  // The example value is public in the repository.
  return key !== "" && !key.startsWith("CHANGE_ME");
}

export function isAdmin(authorization: string | null): boolean {
  if (!adminConfigured() || !authorization?.startsWith("Basic ")) return false;
  let decoded: string;
  try {
    decoded = atob(authorization.slice(6));
  } catch {
    return false;
  }
  const key = process.env.ADMIN_API_KEY!;
  const password = decoded.slice(decoded.indexOf(":") + 1);
  // Compare every character, so timing does not reveal how much matched.
  let diff = password.length ^ key.length;
  for (let i = 0; i < key.length; i++) diff |= key.charCodeAt(i) ^ password.charCodeAt(i);
  return diff === 0;
}
