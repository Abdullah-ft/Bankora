/** The logos (public/banks/SOURCES.md). A bank that is not here has a plain icon beside its name. SBP is the State Bank, whose rules the site shows. */
type Logo = { file: string; width: number; height: number };
const LOGOS: Record<string, Logo> = {
  HBL: { file: "/banks/hbl.svg", width: 263.812, height: 52.25 },
  UBL: { file: "/banks/ubl.svg", width: 920, height: 419.75 },
  MCB: { file: "/banks/mcb.svg", width: 319.68, height: 265.21 },
  ABL: { file: "/banks/abl.svg", width: 1532.25, height: 301 },
  MEEZAN: { file: "/banks/meezan.svg", width: 1036, height: 294.25 },
};

/** The logo with this area in pixels. The same area, not the same height, makes a wide and a square logo look equally large. */
export function logoOf(bank: string, area: number) {
  const logo = LOGOS[bank];
  if (!logo) return undefined;
  const ratio = logo.width / logo.height;
  return { file: logo.file, width: Math.sqrt(area * ratio), height: Math.sqrt(area / ratio) };
}

// The names of the banks in the answers of the API (BANK_NAMES in src/answers.py). UBL Ameen has a logo of its own, which is not UBL's.
const CODES: Record<string, string> = { HBL: "HBL", UBL: "UBL", "UBL conventional": "UBL", "UBL Ameen": "AMEEN", MCB: "MCB", "Allied Bank": "ABL", "Meezan Bank": "MEEZAN" };
/** The bank with this name, or undefined if the text is something else, for example a card */
export const bankCalled = (name: string): string | undefined => (Object.hasOwn(CODES, name) ? CODES[name] : undefined);
