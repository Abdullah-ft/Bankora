import type { Language } from "./types";

// Questions that were tested with the real program (tests/test_router.py)
export const EXAMPLES: Record<Language, string[]> = {
  en: [
    "What does HBL charge for a cheque book?",
    "How much is the yearly fee for a small locker at MCB?",
    "Can a bank refuse my account?",
    "I will buy shoes for 30,000 rupees on Amazon with my HBL debit card. I live in Karachi and I am a filer. What is the total extra cost?",
  ],
  ur: [
    "MCB mein online dusre bank ko paise bhejne ki kya fee lagti hai?",
    "Meezan bank ke ATM se dusre bank ke ATM par paise nikalne ki fee kitni hai?",
    "Kya bank mujhe account kholne se inkaar kar sakta hai? Wajah batani hogi?",
    "Agar main 15,000 ka software foreign website se MCB debit card par loon, non-filer hoon, Quetta mein rehta hoon, total extra kitna?",
  ],
};

// An example on the home page is asked in the chat, on the next page
const STORE = "bankora-ask";

export function askNext(question: string) {
  try {
    sessionStorage.setItem(STORE, question);
  } catch {
    // storage is switched off: the chat opens without the question
  }
}

/** The question from the home page, once. */
export function takeQuestion() {
  try {
    const question = sessionStorage.getItem(STORE);
    sessionStorage.removeItem(STORE);
    return question;
  } catch {
    return null;
  }
}
