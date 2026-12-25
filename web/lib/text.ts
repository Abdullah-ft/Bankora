import type { Both, Language } from "./types";

// Every text of the page, in both languages
const TEXT = {
  // Top of every page
  home: { en: "Home", ur: "Home" },
  chat: { en: "Chat", ur: "Chat" },
  about: { en: "About", ur: "About" },
  pages: { en: "Pages", ur: "Pages" },
  pageLanguage: { en: "Language of the page", ur: "Page ki zaban" },
  theme: { en: "Switch between light and dark", ur: "Light ya dark karein" },
  valid: { en: "Fees valid 1 Jan - 30 Jun 2027", ur: "Fees valid: 1 Jan - 30 Jun 2027" },
  early: { en: "Not in force yet", ur: "Abhi laagu nahi" },
  confirm: { en: "Confirm with your branch", ur: "Apni branch se confirm karein" },

  // Home
  headline: { en: "Know the bank fee", ur: "Bank ki fee jaanein," },
  headlineMarked: { en: "before you pay it.", ur: "dene se pehle." },
  lead: {
    en: "Ask about fees of HBL, UBL, MCB, Allied and Meezan, card costs abroad, and banking rules. Every fee comes from the bank's own list, with its PDF page.",
    ur: "HBL, UBL, MCB, Allied aur Meezan ki fees, bahar card ke kharch aur banking rules ke bare mein poochein. Har fee bank ki apni list se hai, PDF page ke saath.",
  },
  start: { en: "Ask a question", ur: "Sawal poochein" },
  receipt: { en: "What you can ask", ur: "Aap kya pooch sakte hain" },
  fees: { en: "Bank fees", ur: "Bank fees" },
  feesMore: { en: "Cards, lockers, cheque books, transfers", ur: "Cards, lockers, cheque books, transfers" },
  abroad: { en: "Card costs abroad", ur: "Bahar card ke kharch" },
  abroadMore: { en: "Bank fee and taxes on a purchase", ur: "Khareedari par bank fee aur tax" },
  rules: { en: "Banking rules", ur: "Banking rules" },
  rulesMore: { en: "Opening an account, documents, your rights", ur: "Account kholna, documents, aap ke haq" },
  examples: { en: "Try a question", ur: "Yeh pooch kar dekhein" },
  examplesMore: {
    en: "Ask in English or Roman Urdu. The answer comes in the same language.",
    ur: "English ya Roman Urdu mein poochein. Jawab usi zaban mein aata hai.",
  },
  banks: { en: "Five banks", ur: "Paanch banks" },

  // About
  aboutTitle: { en: "About Bankora", ur: "Bankora ke bare mein" },
  aboutLead: {
    en: "Bankora finds fees and rules in the published documents of five banks and the State Bank of Pakistan (SBP). Bankora is not a bank.",
    ur: "Bankora paanch banks aur State Bank of Pakistan (SBP) ke published documents mein fees aur rules dhoondta hai. Bankora bank nahi hai.",
  },
  privacy: { en: "Do not type private details", ur: "Private details na likhein" },
  privacyMore: {
    en: "Never type an account number, card number, PIN or password. Your messages go to Groq and Google, because their language models read the questions.",
    ur: "Account number, card number, PIN ya password kabhi na likhein. Aap ke messages Groq aur Google ko jaate hain, kyun ke unke language models sawal parhte hain.",
  },
  documents: { en: "Documents behind the answers", ur: "Jawab in documents se aate hain" },
  documentsMore: {
    en: "For HBL, MCB and Allied, this is the list for conventional banking.",
    ur: "HBL, MCB aur Allied ke liye yeh conventional banking ki list hai.",
  },
  how: { en: "How an answer is made", ur: "Jawab kaise banta hai" },
  how1: {
    en: "A language model reads your question. If you do not name a bank or a card, you see all of them together. Bankora asks only if it can not answer without a detail.",
    ur: "Language model aap ka sawal parhta hai. Agar aap bank ya card na likhein, to sab aik saath nazar aate hain. Bankora sirf tab poochta hai jab us detail ke baghair jawab mumkin na ho.",
  },
  how2: {
    en: "The fees are copied from the bank's list, not written by the model. Totals are calculated by the program.",
    ur: "Fees bank ki list se aati hain, model unhein nahi likhta. Total program khud calculate karta hai.",
  },
  how3: {
    en: "You see the PDF page of each fee and rule, so you can check it yourself.",
    ur: "Har fee aur rule ka PDF page nazar aata hai, taake aap khud check kar sakein.",
  },
  limits: { en: "What Bankora can not do", ur: "Bankora kya nahi kar sakta" },
  limit1: {
    en: "The fees are for 1 January to 30 June 2027 only. A bank can change its list, so confirm with your branch.",
    ur: "Fees sirf 1 January se 30 June 2027 tak ki hain. Bank apni list badal sakta hai, is liye apni branch se confirm karein.",
  },
  limit2: {
    en: "The exchange rate gap of a purchase abroad is extra. Banks do not publish it.",
    ur: "Bahar ki khareedari mein exchange rate ka farq alag hai. Banks isay publish nahi karte.",
  },
  limit3: {
    en: "Not covered yet: profit rates of accounts, and the annual fee, markup and limit of credit cards.",
    ur: "Abhi shamil nahi: accounts ke profit rates, aur credit card ki annual fee, markup aur limit.",
  },
  limit4: {
    en: "The rules and the conditions of fees stay in English, as in the PDFs.",
    ur: "Rules aur fees ki sharten English mein hain, jaise PDF mein.",
  },

  // Chat
  you: { en: "You asked", ur: "Aap ka sawal" },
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
