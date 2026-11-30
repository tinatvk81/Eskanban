import { describe, expect, it } from "vitest";
import { generateTempPassword } from "./tempPassword";

const ALPHABET = "abcdefghjkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789";
const LOOKALIKES = ["0", "1", "i", "l", "o", "I", "O"];

describe("generateTempPassword", () => {
  it("creates a 12-character password by default", () => {
    expect(generateTempPassword()).toHaveLength(12);
  });

  it("honors a custom length", () => {
    expect(generateTempPassword(20)).toHaveLength(20);
    expect(generateTempPassword(4)).toHaveLength(4);
  });

  it("only uses characters without look-alikes", () => {
    for (let i = 0; i < 50; i += 1) {
      const p = generateTempPassword();
      for (const ch of p) expect(ALPHABET).toContain(ch);
      for (const banned of LOOKALIKES) expect(p).not.toContain(banned);
    }
  });

  it("produces different passwords on repeated calls", () => {
    const set = new Set(Array.from({ length: 20 }, () => generateTempPassword()));
    expect(set.size).toBeGreaterThan(1);
  });
});
