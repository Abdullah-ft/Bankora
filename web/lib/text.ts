import type { Both, Language } from "./types";

// Every text of the page, in both languages
const TEXT = {
  title: { en: "Bankora", ur: "Bankora" },
  welcome: {
    en: "Ask about a fee of HBL, UBL, MCB, Allied or Meezan, the cost of a card purchase abroad, or a banking rule.",
    ur: "HBL, UBL, MCB, Allied ya Meezan ki fees, bahar card se khareedari ke kharch, ya banking rules ke bare mein poochein.",
  },
  placeholder: { en: "Type your question", ur: "Apna sawal likhein" },
  send: { en: "Send", ur: "Bhejein" },
  newChat: { en: "New chat", ur: "Nayi chat" },
  loading: { en: "Looking it up...", ur: "Dekh raha hoon..." },
  expired: {
    en: "The earlier conversation has ended, so this is a new one.",
    ur: "Pichli baat cheet khatam ho chuki hai, yeh nayi hai.",
  },
  offline: {
    en: "The server can not be reached. Please try again later.",
    ur: "Server se rabta nahi ho raha. Baad mein dobara koshish karein.",
  },
  tooLong: { en: "The message is too long.", ur: "Message bohat lamba hai." },
  badAnswer: { en: "Something went wrong. Please try again.", ur: "Kuch ghalat ho gaya. Dobara koshish karein." },
  valid: { en: "Fees valid 1 Jan - 30 Jun 2027.", ur: "Fees ki muddat: 1 Jan - 30 Jun 2027." },
  confirm: { en: "Confirm with your branch.", ur: "Apni branch se confirm karein." },
  for: { en: "For", ur: "Kis ke liye" },
  fee: { en: "Fee", ur: "Fee" },
  charged: { en: "Charged", ur: "Kab" },
  tax: { en: "Tax", ur: "Tax" },
  condition: { en: "Condition", ur: "Shart" },
  page: { en: "PDF page", ur: "PDF page" },
  otherAccounts: { en: "Other accounts with their own fee", ur: "In accounts ki apni alag fee hai" },
  part: { en: "Part", ur: "Hissa" },
  rate: { en: "Rate", ur: "Rate" },
  amount: { en: "Amount", ur: "Raqam" },
  total: { en: "Total extra cost", ur: "Kul extra kharcha" },
  maximum: { en: "maximum", ur: "zyada se zyada" },
  purchase: { en: "Purchase", ur: "Khareedari" },
  case: { en: "Case", ur: "Soorat" },
  bankFee: { en: "Bank fee", ur: "Bank fee" },
  taxOnFee: { en: "Tax on the bank fee", ur: "Bank fee par tax" },
  advanceTax: { en: "Advance tax", ur: "Advance tax" },
  sources: { en: "Source text from the PDF", ur: "PDF ka asal text" },
} satisfies Record<string, Both>;

export type TextKey = keyof typeof TEXT;

export const text = (key: TextKey, language: Language) => TEXT[key][language];
export const both = (key: TextKey): Both => TEXT[key];
