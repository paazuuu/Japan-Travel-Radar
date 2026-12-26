/** A red sun over the ridge; the same drawing as public/icon.svg. */
export function Logo() {
  return (
    <svg viewBox="0 0 64 64" aria-hidden="true">
      <rect width="64" height="64" rx="15" fill="#e4edf1" />
      <circle cx="38" cy="25" r="13" fill="#cf3f22" />
      <path d="M0 50 L19 27 L30 39 L41 30 L64 52 V49 A15 15 0 0 1 49 64 H15 A15 15 0 0 1 0 49Z" fill="#1f4e79" />
      <path d="M19 27 L12.4 35 L17 33.6 L20 37 L24.6 33.1Z" fill="#fff" />
    </svg>
  );
}
