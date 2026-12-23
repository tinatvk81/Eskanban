export const SOURCES = ["sheypoor", "divar", "ihome", "kilid", "sesooot"] as const;
export type CollectedSource = (typeof SOURCES)[number];
