export const SOURCES = ["sheypoor", "divar", "ihome", "kilid"] as const;
export type CollectedSource = (typeof SOURCES)[number];
