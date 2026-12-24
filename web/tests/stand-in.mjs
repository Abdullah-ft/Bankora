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

createServer(async (request, response) => {
  let body = "";
  for await (const part of request) body += part;
  const known = /bankora_chat=talk/.test(request.headers.cookie ?? "");
  const send = (status, data, headers = {}) => response.writeHead(status, { "content-type": "application/json", ...headers }).end(JSON.stringify(data));

  if (request.url === "/health") return send(200, { ready: true });
  if (request.url === "/chat/new") return send(200, { ok: true }, { "set-cookie": "bankora_chat=; Max-Age=0; Path=/" });
  const { message } = JSON.parse(body);
  if (message === "limit") return send(429, { error: "too many", message: { en: "Too many messages. Please try again in 42 seconds.", ur: "Bohat zyada messages." } }, { "retry-after": "42" });
  if (message === "broken") return response.writeHead(500).end("<html>Traceback secret</html>");
  if (message === "cut") return request.socket.destroy();
  if (message === "headers") return send(200, answer([{ kind: "note", text: `cookies: ${request.headers.cookie ?? "none"}; address: ${request.headers["x-forwarded-for"] ? "yes" : "no"}` }]));
  if (message === "slow") await new Promise((done) => setTimeout(done, 1500));
  // "Meezan" is only understood in the conversation that began before it
  const got = message === "Meezan" ? (known ? answer([{ kind: "fees", text: "...", tables: [table()] }, VALID]) : question("What do you want to know about Meezan?")) : (ANSWERS[message] ?? ANSWERS.rule)();
  send(200, got, { "set-cookie": "bankora_chat=talk; HttpOnly; Path=/; SameSite=lax" });
}).listen(8001, "127.0.0.1");
