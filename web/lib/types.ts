// What the API sends (src/api/main.py, answer() in src/router.py)
export type Language = "en" | "ur";
export type Both = Record<Language, string>;

export type FeeRow = {
  who: string | null;
  fee: string;
  charged: string | null;
  tax: string | null;
  condition: string | null;
  pdf_page: number | null;
  note: string | null;
};
export type FeeTableData = {
  bank: string;
  service: string | null;
  message: string | null;
  rows: FeeRow[];
  other_accounts: string[];
  not_named: boolean;
};
export type CostTableData = {
  bank: string;
  card: string[];
  purchase: string;
  region: string;
  tax_status: string;
  rows: { part: string; rate: string; amount: string | null; pdf_pages: number[] }[];
  total: string;
  is_maximum: boolean;
};
export type CasesTableData = {
  bank: string;
  card: string[];
  purchase: string;
  fee_rate: string;
  pdf_pages: number[];
  rows: {
    places: string[];
    tax_status: string;
    bank_fee: string;
    tax: string;
    tax_rate: string;
    tax_amount: string;
    advance: string;
    advance_rate: string;
    advance_amount: string;
    total: string;
  }[];
};
export type Quote = { document: string; pdf_page: string; text: string };

// "text" is always the whole section as plain text. The other fields are the same facts as tables.
export type Section = {
  kind: "question" | "note" | "fees" | "answer" | "sources" | "pages" | "valid";
  text: string;
  tables?: FeeTableData[];
  costs?: CostTableData[];
  cases?: CasesTableData[];
  quotes?: Quote[];
};

export type Answer = {
  reply: string;
  sections: Section[];
  language: Language;
  question: boolean;
  status: "ok" | "simple";
  notice: Both | null;
  expired: boolean;
};
export type Failure = { error: string; message: Both };

export type ChatMessage =
  | { from: "visitor"; text: string }
  | { from: "bankora"; answer: Answer }
  | { from: "error"; message: Both };
