export const SOURCES = ["sheypoor", "divar", "ihome", "kilid", "sesooot", "nabsh2"] as const;
export type CollectedSource = (typeof SOURCES)[number];
