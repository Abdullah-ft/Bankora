import { text } from "./text";
import type { Language, UseSent } from "./types";

/** The answers about the use, as they stand in the form. One account and the comparison share them. */
export const DEFAULTS = {
  atm: "0", atm_other: "", // "other": the number is in atm_other
  sends: "no", transfer_amount: "", transfers: "1",
  balance: 0, // one of the limits of the API, or 0 for "below the first limit"
  sms: true, new_card: false, cheque_books: "", leaves: "25", raast_transfers: "",
};
export type Usage = typeof DEFAULTS;

export const typed = (value: string) => value.replace(/[,\s]/g, "");
const number = (value: string) => typed(value) || "0";
export const wantsBooks = (usage: Usage) => /[1-9]/.test(usage.cheque_books);

/** The answer that fits these limits: the highest limit that the visitor has reached */
export const reached = (usage: Usage, limits: number[]) => Math.max(0, ...limits.filter((limit) => limit <= usage.balance));

/** What the API gets. A question that is open but has no answer is never sent as 0: the API then says what is missing. */
export function toSend(usage: Usage, limits: number[], hasCard: boolean): UseSent {
  const amount = number(usage.transfer_amount);
  const sends = usage.sends === "yes";
  return {
    new_card: hasCard && usage.new_card,
    sms: usage.sms,
    balance: String(reached(usage, limits)),
    cheque_books: number(usage.cheque_books),
    leaves: number(usage.leaves),
    atm_uses: !hasCard ? "0" : usage.atm === "other" ? typed(usage.atm_other) : usage.atm,
    transfers: !sends ? "0" : amount === "0" ? "1" : number(usage.transfers),
    transfer_amount: sends ? amount : "0",
    raast_transfers: number(usage.raast_transfers),
  };
}

const rupees = (amount: number) => amount.toLocaleString("en-US");

/** The answers to the question about the balance: one part below, between and above the limits */
export function balanceChoices(limits: number[], language: Language) {
  return [0, ...limits].map((from, n) => {
    const next = limits[n];
    const key = !from ? "below" : next ? "between" : "orMore";
    return { value: String(from), name: text(key, language).replace("{from}", rupees(from)).replace("{to}", next ? rupees(next) : "") };
  });
}

/** Every answer that the visitor has left as it was, in one line */
export function countedLine(usage: Usage, limits: number[], hasCard: boolean, language: Language) {
  const say = (key: Parameters<typeof text>[0]) => text(key, language);
  const parts = [
    hasCard && usage.atm === "0" && say("countedAtm"),
    usage.sends === "no" ? say("countedSends") : usage.transfers === DEFAULTS.transfers && say("countedOneTransfer"),
    limits.length > 0 && !reached(usage, limits) && `${say("countedBalance")} ${balanceChoices(limits, language)[0].name.replace(/^Below/, "below")}`,
    usage.sms && say("countedSms"),
    hasCard && !usage.new_card && say("countedOldCard"),
    !wantsBooks(usage) ? say("countedNoBooks") : usage.leaves === DEFAULTS.leaves && say("countedLeaves"),
    !/[1-9]/.test(usage.raast_transfers) && say("countedNoRaast"),
  ].filter(Boolean);
  return parts.length ? `${say("countedWith")}: ${parts.join("; ")}.` : null;
}
