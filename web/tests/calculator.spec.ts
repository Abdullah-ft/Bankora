import { expect, test, type Page } from "@playwright/test";

const errors: string[] = [];
test.beforeEach(async ({ page }) => {
  errors.length = 0;
  page.on("pageerror", (error) => errors.push(error.message));
  await page.goto("/calculator");
});
test.afterEach(() => expect(errors).toEqual([]));

async function choose(page: Page, bank: string, account: string, card: string) {
  await page.getByLabel("Bank", { exact: true }).selectOption(bank);
  await page.getByLabel("Account", { exact: true }).selectOption(account);
  await page.getByLabel("Debit card", { exact: true }).selectOption(card);
}
const pick = (page: Page, question: string | RegExp, answer: string) => page.getByRole("group", { name: question }).getByText(answer, { exact: true }).click();
const moreOptions = (page: Page) => page.getByText("More options", { exact: true }).click();
/** The body of the next request to this address of the website */
const nextBody = async (page: Page, path: string, action: () => Promise<void>) => {
  const sent = page.waitForRequest((request) => request.url().endsWith(path) && request.method() === "POST");
  await action();
  return (await sent).postDataJSON();
};
const calculate = (page: Page) => page.getByRole("button", { name: "Calculate" }).click();

test("the menu leads to the page, and the page says when the fees are valid", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("banner").getByRole("link", { name: "Calculator" }).click();
  await expect(page).toHaveURL("/calculator");
  await expect(page).toHaveTitle("Calculator - Bankora");
  await expect(page.getByRole("banner").getByRole("link", { name: "Calculator" })).toHaveAttribute("aria-current", "page");
  await expect(page.getByText("The fees are valid from 1 January to 30 June 2027.")).toBeVisible();
});

test("each line with its page, the total of the API, and what is not counted", async ({ page }) => {
  await choose(page, "Allied Bank", "Allied Asaan Account, current", "UPI PayPak Basic");
  await calculate(page);
  // The total of the stand-in is not the sum of its lines: the page must show it as it comes
  await expect(page.getByText("At least PKR 9,999 a year, before extra tax")).toBeVisible();
  await expect(page.getByText("Not counted costs may add up to PKR 600, plus costs without an amount in the PDF")).toBeVisible();
  const table = page.getByRole("table", { name: "Allied Asaan Account, current: Counted costs" });
  await expect(table.getByRole("row")).toHaveCount(3);
  await expect(table.getByRole("row").nth(1)).toHaveText(
    "Debit card annual fee, UPI PayPak BasicPKR 2,200PKR 2,200, once a yeartax is extraOne fee for issuance, annual and renewal.9",
  );
  await expect(table.getByRole("row").nth(2)).toContainText("PKR 0 to 420");
  await expect(table.getByRole("row").nth(2)).toContainText("10, 38");
  await expect(table.getByRole("row").nth(2)).toContainText("The real charge can be higher");
  const apart = page.getByRole("region", { name: "Not counted" });
  await expect(apart.getByRole("listitem")).toHaveCount(2);
  await expect(apart).toContainText("Account service charge");
  await expect(apart).toContainText("It can be 0 or PKR 600 a year. Ask the bank.");
  await expect(apart).toContainText("PDF page 15");
  await expect(table).not.toContainText("Account service charge");
  await expect(page.getByText("Source: Allied Bank Schedule of Charges, Jan-Jun 2027.")).toBeVisible();
});

test("a total without unknown costs has no list of them", async ({ page }) => {
  await choose(page, "UBL", "UBL Asaan Account", "No debit card");
  await calculate(page);
  await expect(page.getByText("PKR 3,000 a year, before extra tax")).toBeVisible();
  await expect(page.getByRole("region", { name: "Not counted" })).toHaveCount(0);
});

test("the short form: the first questions, and every default is said", async ({ page }) => {
  await choose(page, "UBL", "UBL Asaan Account", "UBL PayPak Debit Card");
  await expect(page.getByLabel("I want SMS alerts")).toBeHidden();
  await expect(page.getByLabel("Total amount in a month")).toHaveCount(0);
  const counted = page.locator("form").getByText(/^Counted:/);
  await expect(counted).toHaveText("Counted: no cash from ATMs of other banks; not more than Rs. 25,000 a month to other banks; SMS alerts on; a card that you already have; no cheque books; no Raast transfers.");
  expect(await nextBody(page, "/api/calculator", () => calculate(page))).toEqual({
    account: "ubl-asaan", card: "UBL PayPak Debit Card", new_card: false, sms: true, balance: "0", cheque_books: "0", leaves: "25", atm_uses: "0", transfers: "0", transfer_amount: "0", raast_transfers: "0", language: "en",
  });
  await expect(page.getByRole("region", { name: "Yearly cost" })).toContainText("Counted: no cash from ATMs of other banks;");
  await pick(page, /ATMs of other banks/, "10");
  await moreOptions(page);
  await page.getByLabel("I want SMS alerts").uncheck();
  await page.getByLabel("Cheque books in a year").fill("1");
  await expect(counted).toHaveText("Counted: not more than Rs. 25,000 a month to other banks; a card that you already have; 25 leaves in a cheque book; no Raast transfers.");
});

test("the balance is asked only where it changes the result, with the limits of that account", async ({ page }) => {
  const question = page.getByRole("group", { name: "Your average balance" });
  await choose(page, "UBL", "UBL Asaan Account", "No debit card");
  await expect(question).toHaveCount(0);
  await expect(page.getByRole("group", { name: /ATMs of other banks/ })).toHaveCount(0); // no card, no cash from an ATM
  await choose(page, "UBL", "UBL Mukammal Current Account", "UBL PayPak Debit Card");
  await expect(question.getByRole("radio")).toHaveCount(2);
  await expect(page.locator("form").getByText(/^Counted:.*average balance below PKR 50,000/)).toBeVisible();
  await question.getByText("PKR 50,000 or more").click();
  expect((await nextBody(page, "/api/calculator", () => calculate(page))).balance).toBe("50000");
  await choose(page, "Allied Bank", "Allied Asaan Account, current", "Visa Classic");
  await expect(question.getByRole("radio")).toHaveCount(3);
  await expect(question).toContainText("PKR 25,000 to below 5,000,000");
});

test("more than Rs. 25,000 without the amount is not counted as nothing", async ({ page }) => {
  await choose(page, "UBL", "UBL Asaan Account", "UBL PayPak Debit Card");
  await pick(page, /more than Rs. 25,000 a month/, "Yes");
  await page.getByLabel("Number of transfers in a month").fill("");
  const sent = await nextBody(page, "/api/calculator", () => calculate(page));
  expect([sent.transfers, sent.transfer_amount]).toEqual(["1", "0"]); // the API then asks for the amount
  await pick(page, /ATMs of other banks/, "Other");
  expect((await nextBody(page, "/api/calculator", () => calculate(page))).atm_uses).toBe(""); // and says that this is not a number
});

test("the side panel: open on a desktop, a closed box above the form on a phone", async ({ page }) => {
  const disclaimer = page.getByText("This is an estimate, not a bank statement. Fees are from each bank's schedule for 1 January to 30 June 2027. Totals are before extra tax. Actual charges depend on your account and use. Confirm with your bank. Bankora is a student project and is not connected with any bank or SBP.");
  await expect(disclaimer).toBeVisible();
  await expect(page.getByRole("complementary").getByRole("listitem")).toHaveCount(4);
  const [panel, form] = [await page.getByRole("complementary").boundingBox(), await page.locator("form").boundingBox()];
  expect(panel!.x).toBeGreaterThan(form!.x + form!.width);
  await page.setViewportSize({ width: 360, height: 740 });
  await expect(disclaimer).toBeHidden();
  const box = page.getByRole("button", { name: "How to use, and disclaimer" });
  await expect(box).toHaveAttribute("aria-expanded", "false");
  expect((await box.boundingBox())!.y).toBeLessThan((await page.locator("form").boundingBox())!.y);
  await box.click();
  await expect(disclaimer).toBeVisible();
});

test("the API gets everything that the visitor has filled in", async ({ page }) => {
  await choose(page, "UBL", "UBL Asaan Account", "UBL PayPak Debit Card");
  await pick(page, /ATMs of other banks/, "Other");
  await page.getByLabel("Times a month").fill("3");
  await pick(page, /more than Rs. 25,000 a month/, "Yes");
  await moreOptions(page);
  await page.getByLabel("I get the card new this year").check();
  await page.getByLabel("I want SMS alerts").uncheck();
  for (const [label, value] of [["Cheque books in a year", "2"], ["Leaves in one cheque book", "50"], ["Number of transfers in a month", "4"], ["Total amount in a month", "1 00 000"], ["Raast transfers in a month", "5"]]) {
    await page.getByLabel(label).fill(value);
  }
  expect(await nextBody(page, "/api/calculator", () => calculate(page))).toEqual({
    account: "ubl-asaan", card: "UBL PayPak Debit Card", new_card: true, sms: false, balance: "0", cheque_books: "2", leaves: "50",
    atm_uses: "3", transfers: "4", transfer_amount: "100000", raast_transfers: "5", language: "en",
  });
});

test("another bank empties the account and the card, and a change removes the old total", async ({ page }) => {
  await choose(page, "UBL", "UBL Asaan Account", "UBL PayPak Debit Card");
  await calculate(page);
  await expect(page.getByText("PKR 3,000 a year, before extra tax")).toBeVisible();
  await pick(page, /ATMs of other banks/, "5");
  await expect(page.getByText("PKR 3,000 a year, before extra tax")).toHaveCount(0);
  await page.getByLabel("Bank", { exact: true }).selectOption("Allied Bank");
  await expect(page.getByLabel("Account", { exact: true })).toHaveValue("");
  await expect(page.getByLabel("Debit card", { exact: true })).toBeDisabled();
});

test("an account that is only partly known says so before the calculation", async ({ page }) => {
  const note = page.getByText("The PDF does not say everything about the service charge of this account.");
  await choose(page, "UBL", "UBL Asaan Account", "No debit card");
  await expect(note).toHaveCount(0);
  await choose(page, "Allied Bank", "Allied Asaan Account, current", "No debit card");
  await expect(note).toBeVisible();
});

test("what is missing or wrong is said in the language of the page", async ({ page }) => {
  await expect(page.getByLabel("Bank", { exact: true })).toBeEnabled();
  await calculate(page);
  await expect(page.getByRole("main").getByRole("alert")).toHaveText("Please choose an account from the list.");
  await page.getByRole("button", { name: "Roman Urdu" }).click();
  await expect(page.getByRole("main").getByRole("alert")).toHaveText("List mein se account chunein.");
  await page.getByRole("button", { name: "English" }).click();
  await page.getByLabel("Bank", { exact: true }).selectOption("UBL");
  await page.getByLabel("Account", { exact: true }).selectOption("UBL Asaan Account");
  await calculate(page); // no choice of a card is not the same as "No debit card"
  await expect(page.getByRole("main").getByRole("alert")).toHaveText("Please choose a card of this account, or no card.");
});

test("in Roman Urdu the page and the result change together", async ({ page }) => {
  await choose(page, "Allied Bank", "Allied Asaan Account, current", "UPI PayPak Basic");
  await calculate(page);
  await expect(page.getByText("At least PKR 9,999 a year, before extra tax")).toBeVisible();
  await page.getByRole("button", { name: "Roman Urdu" }).click();
  await expect(page.getByText("Kam se kam PKR 9,999 saalana, extra tax se pehle")).toBeVisible();
  await expect(page.getByRole("region", { name: "Jo nahi gina gaya" })).toBeVisible();
  await expect(page.getByRole("table")).toContainText("PKR 0 se 420");
  await expect(page.getByRole("table")).toContainText("Debit card ki saalana fee, UPI PayPak Basic");
  await expect(page.getByRole("region", { name: "Jo nahi gina gaya" })).toContainText("Digital transactions ke SMS alerts");
  await expect(page.getByRole("group", { name: "Kya aap mahine mein Rs. 25,000 se zyada IBFT se bhejte hain (IBFT: doosre bank ke account mein paise bhejna)?" })).toBeVisible();
  await expect(page.getByText("Fees 1 January se 30 June 2027 tak valid hain.")).toBeVisible();
  await expect(page.getByLabel("Account", { exact: true })).toHaveValue("abl-asaan-current"); // nothing that was filled in is lost
});

test("without the API the page says so and can try again", async ({ page }) => {
  await page.route("**/api/calculator/options", (route) => route.fulfill({ status: 502, json: { error: "offline", message: { en: "The server can not be reached.", ur: "Server se rabta nahi." } } }));
  await page.reload();
  await expect(page.getByRole("main").getByRole("alert")).toHaveText("The server can not be reached.");
  await page.unroute("**/api/calculator/options");
  await page.getByRole("button", { name: "Try again" }).click();
  await expect(page.getByLabel("Bank", { exact: true })).toBeEnabled();
  await expect(page.getByRole("main").getByRole("alert")).toHaveCount(0);
});

for (const [device, width, height] of [["phone", 360, 740], ["desktop", 1280, 800]] as const) {
  for (const language of ["English", "Roman Urdu"]) {
    test(`${device}, ${language}, dark: the result is in view and nothing is wider than the window`, async ({ page }) => {
      await page.setViewportSize({ width, height });
      await page.emulateMedia({ colorScheme: "dark" });
      await page.reload();
      await choose(page, "Allied Bank", "Allied Asaan Account, current", "UPI PayPak Basic");
      await page.getByRole("button", { name: language }).click();
      await page.getByRole("button", { name: /^(Calculate|Hisab lagayein)$/ }).click();
      await expect(page.getByText(/PKR 9,999/)).toBeInViewport({ ratio: 1 });
      const [header, receipt] = [await page.locator("header").boundingBox(), await page.getByRole("region", { name: /^(Yearly cost|Saal ka kharcha)$/ }).boundingBox()];
      expect(receipt!.y).toBeGreaterThan(header!.y + header!.height);
      await expect(page.locator("body")).toHaveCSS("background-color", "rgb(12, 18, 32)");
      expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
    });
  }
}
