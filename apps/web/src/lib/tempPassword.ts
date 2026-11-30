/**
 * Temporary password generation for manager actions (add user, reset password).
 * The manager does not pick the password: the app generates a strong one, the
 * backend stores its hash, and the UI shows the plain value exactly once.
 */

const ALPHABET = "abcdefghjkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789";
const LENGTH = 12;

/** Cryptographically random integer in [0, max). */
function randomIndex(max: number): number {
  // rejection sampling keeps the distribution uniform even for non-power-of-two alphabets
  const limit = Math.floor(0x100000000 / max) * max;
  const buf = new Uint32Array(1);
  let value = 0;
  do {
    crypto.getRandomValues(buf);
    value = buf[0];
  } while (value >= limit);
  return value % max;
}

export function generateTempPassword(length: number = LENGTH): string {
  let password = "";
  for (let i = 0; i < length; i += 1) {
    password += ALPHABET[randomIndex(ALPHABET.length)];
  }
  return password;
}