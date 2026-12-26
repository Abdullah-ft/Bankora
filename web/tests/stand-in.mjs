// A stand-in for the API in the browser tests: fixed answers, no models, no database, no keys.
import { createServer } from "node:http";

const SOURCE = { source: "Meezan Schedule of Service Charges, Jan-Jun 2027", valid: "1 January 2027 to 30 June 2027", future: true };
const VALID = { kind: "valid", text: `Source: ${SOURCE.source}. Fees valid ${SOURCE.valid}. This list is not in force yet today.`, lists: [SOURCE] };
const answer = (sections, more = {}) => ({
  reply: sections.map((s) => s.text).join("\n"), sections, language: "en", route: "fee", question: false, status: "ok", notice: null,
  new_conversation: false, expired: false, ...more,
});
const question = (text) => answer([{ kind: "question", text }], { question: true });
const row = (more) => ({ who: null, fee: "PKR 3,500", charged: "yearly", tax: "tax is extra", condition: null, pdf_page: 14, note: null, ...more });
const table = (more) => ({ bank: "Meezan Bank", service: "card annual fee", message: null, rows: [row({ who: "Visa Classic Card (debit)", condition: "Only on activated cards." })],
  other_accounts: [], not_named: false, ...more });
const CASE = { places: ["Punjab"], bank_fee: "PKR 450", tax: "sales tax on services", tax_rate: "16%", tax_amount: "PKR 72", advance: "advance tax 236Y" };

const block = (fee, page, more = {}) => ({ fees: [{ who: null, fee }], more: "monthly", note: null, page, ...more });

const ANSWERS = {
  "SMS alert charges of all banks": () => answer([{ kind: "table", text: "...", before: ["Free: HBL; UBL."], after: ['"Not found in PDF" does not mean free.'],
    compare: [{ over: "HBL, Allied Bank", title: "SMS alerts", first: "Bank", columns: ["SMS alerts, digital transactions", "SMS alerts, branch transactions"], rows: [
      { name: "HBL", cells: [[block("free", "21")], [block("PKR 325", "19", { note: "Nothing with a balance of PKR 50,000 or above" })]] },
      { name: "Allied Bank", cells: [[block("not found in PDF", null, { more: null })], [block("PKR 250", "16", { fees: [{ who: "Current account", fee: "PKR 250" }, { who: "Saving account", fee: "PKR 425" }] })]] }] }] }, VALID]),
  "What is the annual fee of a debit card?": () => question("Which bank: HBL, UBL, MCB, Allied or Meezan?"),
  locker: () => answer([{ kind: "fees", text: "Allied Bank, locker breaking charge:\n- ...\nNote: the list does not say if you pay this in your case.",
    tables: [table({ bank: "Allied Bank", service: "locker breaking charge", not_named: true, other_accounts: ["Allied Express Account"],
      rows: [row({ who: "Normal locker (not digital)", fee: "PKR 6,000", condition: "Or the actual cost if that is higher.", pdf_page: 5 }), row({ fee: "PKR 10,000", condition: "Small digital locker.", pdf_page: 6 })] })] }, VALID]),
  cost: () => answer([{ kind: "answer", text: "The exchange rate gap is extra and not published.", costs: [{ bank: "HBL", card: ["Visa Chip (debit)"], purchase: "PKR 30,000", region: "Sindh",
    tax_status: "filer", total: "PKR 1,530", is_maximum: true, rows: [{ part: "bank fee", rate: "4%", amount: "PKR 1,200", pdf_pages: [21, 30] }, { part: "exchange rate gap", rate: "extra, not published", amount: null, pdf_pages: [] }] }] }, VALID]),
  cases: () => answer([{ kind: "note", text: "The cost depends on whether you are a tax filer.\n- Punjab, filer: bank fee PKR 450 + ... = PKR 572\n- Punjab, non-filer: bank fee PKR 450 + ... = PKR 622\nThe exchange rate gap is extra.\n- subject to the open market rate",
    cases: [{ bank: "Allied Bank", card: ["All cards (debit)"], purchase: "PKR 10,000", fee_rate: "4.5%, minimum PKR 100", pdf_pages: [12],
      rows: [{ ...CASE, tax_status: "filer", advance_rate: "0.5%", advance_amount: "PKR 50", total: "PKR 572" }, { ...CASE, tax_status: "non-filer", advance_rate: "1%", advance_amount: "PKR 100", total: "PKR 622" }] }] }]),
  rule: () => answer([{ kind: "answer", text: "The bank gives the reason in writing (PDF page 9).", costs: [] },
    { kind: "sources", text: "...", quotes: [{ document: "SBP Consolidated Customer Onboarding Framework", pdf_page: "9", text: "3. In case of decline, specific reason will be communicated in writing." }] }]),
  urdu: () => answer([{ kind: "note", text: "Main sirf fees ke bare mein bata sakta hoon." }], { language: "ur" }),
  simple: () => answer([{ kind: "fees", text: "...", tables: [table()] }], { status: "simple", notice: { en: "The language models have reached their limit.", ur: "Language models ki limit poori ho gayi hai." } }),
  html: () => answer([{ kind: "note", text: "<img src=x onerror=\"document.title='broken'\"><b>bold</b>" }]),
};

// The calculator. The totals are not the sum of the lines, so a page that adds up by itself fails the tests.
const account = (id, name, card, more = {}) => ({ id, name, islamic: false, partly: false, cards: [card], type: "asaan", card, compare: true, ...more });
const BANKS = { limits: {}, banks: [
  { bank: "UBL", name: "UBL", accounts: [account("ubl-asaan", "UBL Asaan Account", "UBL PayPak Debit Card"), account("ubl-mukammal", "UBL Mukammal Current Account", "UBL PayPak Debit Card", { type: "current" }), account("ubl-saving", "UBL Savings Account", "UBL PayPak Debit Card", { type: "saving", partly: true })] },
  { bank: "HBL", name: "HBL", accounts: [account("hbl-asaan", "HBL Asaan Account", "PayPak Chip", { cards: ["PayPak Chip", "Visa Chip"] }), account("hbl-current", "HBL Conventional Current Account", "PayPak Chip", { type: "current" }), account("hbl-saving", "HBL Regular PLS Saving Account", "PayPak Chip", { type: "saving" }), account("hbl-rutba", "HBL Rutba", "PayPak Chip", { type: null, compare: false })] },
  { bank: "ABL", name: "Allied Bank", accounts: [account("abl-asaan-current", "Allied Asaan Account, current", "UPI PayPak Basic", { partly: true, cards: ["UPI PayPak Basic", "Visa Classic"] })] },
  { bank: "MEEZAN", name: "Meezan Bank", accounts: [account("meezan-asaan-current", "Meezan Asaan Current Account", "PayPak", { islamic: true })] },
] };
const LIMITS = { "hbl-current": [50000], "ubl-mukammal": [50000], "abl-asaan-current": [25000, 5000000] };
const line = (more) => ({ id: "card", name: "Debit card annual fee, UPI PayPak Basic", how: "PKR 2,200, once a year", amount: 2200, most: null, tax: "tax is extra",
  condition: "One fee for issuance, annual and renewal.", pages: [9], notes: [], ...more });
const WHOLE = "The real charge can be higher if the bank charges the whole transfer that crosses PKR 25,000, and not only the part above it.";
const YEAR = {
  "ubl-asaan": () => ({ account: { id: "ubl-asaan", name: "UBL Asaan Account", bank: "UBL", islamic: false }, lines: [line({ id: "sms", name: "SMS alerts for branch transactions", amount: 3000, pages: [42] })],
    unknown: [], may_add: null, label: "PKR 3,000 a year, before extra tax", notes: [] }),
  "abl-asaan-current": (urdu) => ({ account: { id: "abl-asaan-current", name: "Allied Asaan Account, current", bank: "ABL", islamic: false },
    lines: [line(), line({ id: "transfers", name: "Transfers to other banks (IBFT)", how: "PKR 35 a month x 12, estimate", amount: 0, most: 420, tax: null, condition: null, pages: [10, 38], notes: [WHOLE] })],
    unknown: [
      { id: "service charge", name: "Account service charge", why: "The PDF does not name this account. It can be 0 or PKR 600 a year. Ask the bank.", most: 600, pages: [15] },
      { id: "digital sms", name: "SMS alerts for digital transactions", why: "The PDF does not give this fee. This does not mean that it is free.", most: null, pages: [] }],
    may_add: { amount: 600, text: urdu ? "Jo kharche nahi gine gaye, woh PKR 600 tak ho sakte hain" : "Not counted costs may add up to PKR 600, plus costs without an amount in the PDF" },
    label: urdu ? "Kam se kam PKR 9,999 saalana, extra tax se pehle" : "At least PKR 9,999 a year, before extra tax",
    notes: ["Source: Allied Bank Schedule of Charges, Jan-Jun 2027. Fees valid 1 January 2027 to 30 June 2027."] }),
};
YEAR["hbl-asaan"] = () => ({ ...YEAR["ubl-asaan"](), account: { id: "hbl-asaan", name: "HBL Asaan Account", bank: "HBL", islamic: false }, label: "PKR 7,777 a year, before extra tax" });
YEAR["ubl-mukammal"] = YEAR["ubl-asaan"];
YEAR["hbl-current"] = YEAR["hbl-saving"] = YEAR["hbl-asaan"];
const CHARGE = { id: "service charge", name: "Account service charge", why: "The PDF does not give this fee. This does not mean that it is free.", most: null, pages: [] };
YEAR["ubl-saving"] = () => ({ ...YEAR["ubl-asaan"](), unknown: [CHARGE], label: "At least PKR 3,000 a year, before extra tax", may_add: { amount: 0, text: "Not counted: costs without an amount in the PDF" } });
YEAR["meezan-asaan-current"] = () => ({ ...YEAR["ubl-asaan"](), account: { id: "meezan-asaan-current", name: "Meezan Asaan Current Account", bank: "MEEZAN", islamic: true } });
const WRONG = {
  "how many": { en: "Please choose 2 or 3 accounts.", ur: "2 ya 3 accounts chunein." },
  account: { en: "Please choose an account from the list.", ur: "List mein se account chunein." },
  card: { en: "Please choose a card of this account, or no card.", ur: "Is account ka card chunein, ya koi card nahi." },
};
/** The costs of a similar account, with the name of this one */
function yearOf(id, language) {
  const { name, islamic } = BANKS.banks.flatMap((bank) => bank.accounts).find((one) => one.id === id);
  const costs = YEAR[id](language === "ur");
  return { ...costs, account: { ...costs.account, id, name, islamic } };
}
function year({ account, card, language }) {
  const known = BANKS.banks.flatMap((bank) => bank.accounts).find((one) => one.id === account);
  const wrong = !known ? "account" : card !== null && !known.cards.includes(card) ? "card" : null;
  return wrong ? [422, { error: wrong, message: WRONG[wrong] }] : [200, yearOf(account, language)];
}
const ROWS = [["card", ["new card", "card", "card balance"]], ["sms", ["sms", "digital sms"]], ["service charge", ["service charge", "benefits"]], ["cheque books", ["cheque book", "dispatch"]], ["atm", ["atm"]], ["transfers", ["transfers", "raast"]]];
function sideBySide({ choices, language }) {
  if (choices.length < 2) return [422, { error: "how many", message: WRONG["how many"] }];
  const columns = choices.map(({ account, card }) => ({ card, result: yearOf(account, language) }));
  const unknown = columns.some((column) => column.result.unknown.length > 0);
  return [200, { type: "asaan", columns, rows: ROWS.map(([id, costs]) => ({ id, costs })), lowest: unknown ? null : choices[0].account, why: unknown ? "unknown" : null }];
}

// The card payment abroad. The totals are not the sum of their parts here either.
const abroad = (bank, name, percent, minimum, page, more = {}) => ({ bank, name, islamic: false, pages: [page], source: `${name} list`, status: "charged", percent, fixed: null, minimum, maximum: null, is_maximum: false,
  cards: [], condition: null, other_list: null, paypak: null, lowest: false, ...more });
const ABROAD = [
  abroad("HBL", "HBL", 4, null, 21, { lowest: true, cards: ["MasterCard Gold", "Visa Chip"], paypak: { cards: ["PayPak Chip"], pages: [21] } }), abroad("MEEZAN", "Meezan Bank", 4, null, 14, { lowest: true, islamic: true }),
  abroad("MCB", "MCB", 4.4, 120, 24, { condition: "If settled at open market rate, the difference will be charged separately." }), abroad("ABL", "Allied Bank", 4.5, 100, 12),
  abroad("UBL", "UBL", 4.5, 175, 40, { other_list: { status: "charged", percent: 4.5, fixed: null, minimum: 175, maximum: null, is_maximum: false, pages: [81] } }),
];
const PERIOD = { valid_from: "2027-01-01", valid_to: "2027-06-30" };
const RATES = { regions: ["Balochistan", "Islamabad", "KP", "Punjab", "Sindh"], region: "Punjab", ...PERIOD, banks: ABROAD, why: null };
const DOLLAR = { rate: 250.5, date: "2026-12-24", source: "Frankfurter (average of central bank rates)", page: "https://frankfurter.dev" }; // made up
function pay({ amount, currency = "PKR", rate = null, filer, region }) {
  const dollars = currency === "USD";
  if (dollars && !Number(amount)) return [422, { error: "dollar amount", message: { en: "Please type an amount in dollars that is above zero and not too large.", ur: "Dollars mein amount likhein, zero se zyada aur munasib." } }];
  if (dollars && !Number(rate)) return [422, { error: "exchange rate", message: { en: "Please type the exchange rate: how many rupees one dollar costs.", ur: "Exchange rate likhein: aik dollar kitne rupees ka hai." } }];
  if (!Number(amount)) return [422, { error: "payment amount", message: { en: "Please type an amount in rupees that is above zero and not too large.", ur: "Rupees mein amount likhein, zero se zyada aur munasib." } }];
  if (typeof filer !== "boolean") return [422, { error: "filer", message: { en: "Please choose if you are a tax filer.", ur: "Chunein ke aap tax filer hain ya nahi." } }];
  const capital = region === "Islamabad";
  const banks = ABROAD.map((bank, n) => ({ ...bank, fee: 1200 + n, fee_tax: 180.5, advance: filer ? 150 : 300, total: 7000 + 10 * Math.floor(n / 2) }));
  if (Number(amount) === 404) banks[4] = { ...banks[4], status: null, percent: null, minimum: null, pages: [], fee: null, fee_tax: null, advance: null, total: null };
  const unknown = Number(amount) === 404;
  return [200, { amount: dollars ? 31234.5 : Number(amount), paid: { currency, amount: Number(amount), rate: dollars ? Number(rate) : null }, filer, region: region ?? "Punjab", ...PERIOD, tax_name: capital ? "federal excise duty on services" : "sales tax on services", tax_percent: capital || (region ?? "Punjab") === "Punjab" ? 16 : 15, advance_percent: filer ? 0.5 : 1,
    tax_source: "https://example.org/tax", advance_source: "https://example.org/advance", banks: banks.map((bank) => ({ ...bank, lowest: !unknown && bank.lowest })), why: unknown ? "unknown" : null }];
}

createServer(async (request, response) => {
  let body = "";
  for await (const part of request) body += part;
  const known = /bankora_chat=talk/.test(request.headers.cookie ?? "");
  const send = (status, data, headers = {}) => response.writeHead(status, { "content-type": "application/json", ...headers }).end(JSON.stringify(data));

  if (request.url === "/health") return send(200, { ready: true });
  if (request.url === "/chat/new") return send(200, { ok: true }, { "set-cookie": "bankora_chat=; Max-Age=0; Path=/" });
  if (request.url === "/calculator/options") return send(200, BANKS);
  if (request.url === "/calculator/balance") return send(200, { limits: [...new Set(JSON.parse(body).choices.flatMap((one) => LIMITS[one.account] ?? []))].sort((a, b) => a - b) });
  if (request.url === "/calculator/compare") return send(...sideBySide(JSON.parse(body)));
  if (request.url === "/calculator/abroad") return request.method === "GET" ? send(200, RATES) : send(...pay(JSON.parse(body)));
  if (request.url === "/calculator/abroad/rate") return send(200, DOLLAR);
  if (request.url === "/calculator") return send(...year(JSON.parse(body)));
  const { message } = JSON.parse(body);
  if (message === "limit") return send(429, { error: "too many", message: { en: "Too many messages. Please try again in 42 seconds.", ur: "Bohat zyada messages." } }, { "retry-after": "42" });
  if (message === "broken") return response.writeHead(500).end("<html>Traceback secret</html>");
  if (message === "cut") return request.socket.destroy();
  if (message === "headers") return send(200, answer([{ kind: "note", text: `cookies: ${request.headers.cookie ?? "none"}; visitor: ${request.headers["x-bankora-visitor"] ?? "none"}; forwarded: ${request.headers["x-forwarded-for"] ?? "none"}; key: ${request.headers["x-bankora-key"] === "made-up-key-for-the-tests" ? "yes" : "no"}` }]));
  if (message === "slow") await new Promise((done) => setTimeout(done, 1500));
  // "Meezan" is only understood in the conversation that began before it
  const got = message === "Meezan" ? (known ? answer([{ kind: "fees", text: "...", tables: [table()] }, VALID]) : question("What do you want to know about Meezan?")) : (ANSWERS[message] ?? ANSWERS.rule)();
  send(200, got, { "set-cookie": "bankora_chat=talk; HttpOnly; Path=/; SameSite=lax" });
}).listen(8001, "127.0.0.1");
