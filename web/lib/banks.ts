/** The official logo of a bank, from its own website (public/banks/SOURCES.md). A bank that is not here has a plain icon beside its name. */
type Logo = { file: string; width: number; height: number };
const LOGOS: Record<string, { large: Logo; small: Logo }> = {
  UBL: { large: { file: "/banks/ubl.png", width: 232, height: 139 }, small: { file: "/banks/ubl-small.png", width: 106, height: 49 } },
  MEEZAN: { large: { file: "/banks/meezan.png", width: 500, height: 153 }, small: { file: "/banks/meezan.png", width: 500, height: 153 } },
};
export const logoOf = (bank: string) => LOGOS[bank];

// The names of the banks in the answers of the API (BANK_NAMES in src/answers.py). UBL Ameen has a logo of its own, which is not UBL's.
const CODES: Record<string, string> = { HBL: "HBL", UBL: "UBL", "UBL conventional": "UBL", "UBL Ameen": "AMEEN", MCB: "MCB", "Allied Bank": "ABL", "Meezan Bank": "MEEZAN" };
/** The bank with this name, or undefined if the text is something else, for example a card */
export const bankCalled = (name: string): string | undefined => (Object.hasOwn(CODES, name) ? CODES[name] : undefined);
