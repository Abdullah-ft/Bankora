import type { Language } from "@/lib/types";

/** The costs of src/calculator.py in Roman Urdu. "{card}" is the name of the card, as the bank writes it. */
const URDU: Record<string, string> = {
  card: "Debit card ki saalana fee, {card}",
  "new card": "Naya debit card banwane ki fee, {card}",
  "card balance": "Balance kam hone par card ki mahana fee, {card}",
  sms: "Branch transactions ke SMS alerts",
  "digital sms": "Digital transactions ke SMS alerts",
  "service charge": "Account ka service charge",
  benefits: "Account ke faidon ki mahana fee",
  "cheque book": "Cheque books",
  dispatch: "Cheque books bhejne ka kharcha",
  atm: "Doosre bank ke ATM se cash nikalna",
  transfers: "Doosre bank ke account mein paise bhejna (IBFT)",
  raast: "Raast se paise bhejna",
};

/** The name of a cost for the page. The API writes the name of a card after the first comma. */
export function costName({ id, name }: { id: string; name: string }, language: Language) {
  const urdu = language === "ur" ? URDU[id] : undefined;
  return urdu ? urdu.replace("{card}", () => name.slice(name.indexOf(", ") + 2)) : name;
}
