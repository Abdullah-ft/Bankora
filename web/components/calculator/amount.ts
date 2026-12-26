import { text } from "@/lib/text";
import type { Language, YearlyLine } from "@/lib/types";

const rupees = (amount: number) => amount.toLocaleString("en-US", { maximumFractionDigits: 2 });

/** "1,530" or "1,702.50" */
export const plainMoney = (amount: number) => amount.toLocaleString("en-US", { minimumFractionDigits: Number.isInteger(amount) ? 0 : 2, maximumFractionDigits: 2 });
/** "PKR 1,530" or "PKR 1,702.50" */
export const money = (amount: number) => `PKR ${plainMoney(amount)}`;

/** "26 December 2026" from "2026-12-26" */
export const dayOf = (iso: string) => new Date(iso).toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });

/** "PKR 3,000", or "PKR 0 to 420" if the cost is a range */
export const amountOf = (line: YearlyLine, language: Language) =>
  `PKR ${rupees(line.amount)}${line.most === null ? "" : ` ${text("to", language)} ${rupees(line.most)}`}`;
