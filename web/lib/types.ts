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
/** Several banks (or cards) next to each other. A cell has one block for each different condition. */
export type CompareBlock = { fees: { who: string | null; fee: string }[]; more: string | null; note: string | null; page: string | null };
export type CompareTableData = {
  over: string;
  title: string;
  first: string;
  columns: string[];
  rows: { name: string; cells: CompareBlock[][] }[];
};
export type Quote = { document: string; pdf_page: string; text: string };

// "text" is always the whole section as plain text. The other fields are the same facts as tables.
export type Section = {
  kind: "question" | "note" | "fees" | "answer" | "sources" | "pages" | "valid" | "table";
  text: string;
  tables?: FeeTableData[];
  costs?: CostTableData[];
  cases?: CasesTableData[];
  quotes?: Quote[];
  compare?: CompareTableData[];
  before?: string[];
  after?: string[];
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

// The calculator (GET /calculator/options and POST /calculator, src/calculator.py)
export type AccountType = "current" | "saving" | "asaan";
export type BankAccount = {
  id: string;
  name: string;
  islamic: boolean;
  cards: string[];
  partly: boolean; // the PDF does not say everything about the service charge
  type: AccountType | null;
  card: string | null; // the lowest-priced plastic card
  compare: boolean; // the PDF has enough of its costs
};
export type Bank = { bank: string; name: string; accounts: BankAccount[] };
export type AccountChoice = { account: string; card: string | null };
/** What the visitor does. The numbers go as they were typed, without commas: the API reads and checks them. */
export type UseSent = {
  new_card: boolean;
  sms: boolean;
  balance: string;
  cheque_books: string;
  leaves: string;
  atm_uses: string;
  transfers: string;
  transfer_amount: string;
  raast_transfers: string;
};
/** most: the highest amount if the cost is a range, else null */
export type YearlyLine = {
  id: string;
  name: string;
  how: string;
  amount: number;
  most: number | null;
  tax: string | null;
  condition: string | null;
  pages: number[];
  notes: string[];
};
export type Calculation = {
  account: { id: string; name: string; bank: string; islamic: boolean };
  lines: YearlyLine[];
  unknown: { id: string; name: string; why: string; most: number | null; pages: number[] }[];
  label: string;
  may_add: { amount: number | null; text: string } | null;
  notes: string[];
};
/** A row of the comparison, and the ids of the costs that stand in it */
export type CompareRow = { id: "card" | "sms" | "service charge" | "cheque books" | "atm" | "transfers"; costs: string[] };
/** POST /calculator/compare. why: the reason if no total is marked as the lowest */
export type Comparison = {
  type: AccountType;
  columns: { card: string; result: Calculation }[];
  rows: CompareRow[];
  lowest: string | null;
  why: "unknown" | "overlap" | null;
};

// The card payment abroad (GET and POST /calculator/abroad, src/card_abroad.py)
/** status null: the list has no clear fee. minimum and maximum: null if the list has none */
export type AbroadFee = { status: string | null; percent: number | null; fixed: number | null; minimum: number | null; maximum: number | null; is_maximum: boolean | null; pages: number[] };
export type AbroadBank = AbroadFee & {
  bank: string;
  name: string;
  lowest: boolean;
  condition: string | null;
  other_list: AbroadFee | null; // UBL Ameen
  paypak: { cards: string[]; pages: number[] } | null; // cards that may not work abroad
};
export type AbroadRates = { regions: string[]; region: string; banks: AbroadBank[]; why: "unknown" | "overlap" | null };
export type Currency = "PKR" | "USD";
/** Rupees for one dollar. No rate: the source did not answer. */
export type DollarRate = { rate: number | null; date: string | null; source: string; page: string };
export type AbroadSent = { amount: string; currency: Currency; rate: string | null; filer: boolean | null; region: string | null };
export type AbroadPaymentBank = AbroadBank & { fee: number | null; fee_tax: number | null; advance: number | null; total: number | null };
export type AbroadPayment = {
  amount: number; // in rupees
  paid: { currency: Currency; amount: number; rate: number | null }; // as it was typed
  filer: boolean;
  region: string;
  tax_name: string;
  tax_percent: number;
  advance_percent: number;
  banks: AbroadPaymentBank[];
  why: "unknown" | null;
};
