import { expect, test, type Page } from "@playwright/test";

const errors: string[] = [];
test.beforeEach(async ({ page }) => {
  errors.length = 0;
  page.on("pageerror", (error) => errors.push(error.message));
  await page.goto("/calculator");
  await page.getByRole("tab", { name: "Compare" }).click();
  await page.getByRole("group", { name: "Type of account" }).getByText("Asaan", { exact: true }).click();
});
test.afterEach(() => expect(errors).toEqual([]));

const account = (page: Page, n: number) => page.getByLabel(new RegExp(`^Account ${n}`));
const card = (page: Page, n: number) => page.getByLabel(new RegExp(`^Card for account ${n}`));
const compare = (page: Page) => page.getByRole("button", { name: "Compare" }).click();
async function sent(page: Page) {
  const request = page.waitForRequest((one) => one.url().endsWith("/api/calculator/compare"));
  await compare(page);
  return (await request).postDataJSON();
}

test("only accounts of the chosen type that can be compared, each conventional or Islamic", async ({ page }) => {
  const names = await account(page, 1).locator("option:not([disabled])").allTextContents();
  expect(names).toEqual(["UBL Asaan Account (conventional)", "HBL Asaan Account (conventional)", "Allied Asaan Account, current (conventional)", "Meezan Asaan Current Account (Islamic)"]);
  await account(page, 1).selectOption("ubl-asaan");
  await account(page, 3).selectOption("meezan-asaan-current");
  // Also below the field: a long name can hide the end of the option
  await expect(page.locator("form").getByText("Conventional", { exact: true })).toBeVisible();
  await expect(page.locator("form").getByText("Islamic", { exact: true })).toBeVisible();
  await expect(account(page, 2).locator('option[value="ubl-asaan"]')).toBeDisabled(); // not the same account two times
  await page.getByRole("group", { name: "Type of account" }).getByText("Current", { exact: true }).click();
  await expect(account(page, 1)).toHaveValue("");
  expect(await account(page, 1).locator("option:not([disabled])").allTextContents()).toEqual(["UBL Mukammal Current Account (conventional)", "HBL Conventional Current Account (conventional)"]);
});

test("the cheapest card is chosen and can be changed, and all accounts get the same use", async ({ page }) => {
  await account(page, 1).selectOption("ubl-asaan");
  await account(page, 2).selectOption("hbl-asaan");
  await expect(card(page, 1)).toHaveValue("UBL PayPak Debit Card");
  await expect(card(page, 2)).toHaveValue("PayPak Chip");
  await expect(page.getByText("The lowest-priced plastic card of this account.")).toHaveCount(2);
  await card(page, 2).selectOption("Visa Chip");
  await expect(page.getByText("The lowest-priced plastic card of this account.")).toHaveCount(1);
  await page.getByRole("group", { name: /ATMs of other banks/ }).getByText("5", { exact: true }).click();
  expect(await sent(page)).toEqual({
    choices: [{ account: "ubl-asaan", card: "UBL PayPak Debit Card" }, { account: "hbl-asaan", card: "Visa Chip" }],
    new_card: false, sms: true, balance: "0", cheque_books: "0", leaves: "25", atm_uses: "5", transfers: "0", transfer_amount: "0", raast_transfers: "0", language: "en",
  });
});

test("three columns with every row, what is not counted, and no mark when a cost is unknown", async ({ page }) => {
  await account(page, 1).selectOption("ubl-asaan");
  await account(page, 2).selectOption("abl-asaan-current");
  await account(page, 3).selectOption("meezan-asaan-current");
  await expect(page.getByRole("group", { name: "Your average balance" }).getByRole("radio")).toHaveCount(3); // the limits of the Allied account
  await compare(page);
  const columns = page.getByRole("article");
  await expect(columns).toHaveCount(3);
  for (const n of [0, 1, 2]) {
    expect(await columns.nth(n).getByRole("term").allTextContents()).toEqual(["Card", "SMS alerts", "Service charge", "Cheque books", "ATMs of other banks", "Transfers", "Total", "May add up to", "Not counted"]);
  }
  await expect(columns.nth(0)).toContainText("Conventional");
  await expect(columns.nth(2)).toContainText("Islamic");
  const allied = columns.nth(1);
  await expect(allied).toContainText("UPI PayPak Basic");
  await expect(allied).toContainText("At least PKR 9,999 a year, before extra tax"); // as the API says it, not a sum
  await expect(allied).toContainText("Not counted costs may add up to PKR 600");
  await expect(allied).toContainText("It can be 0 or PKR 600 a year. Ask the bank.");
  await expect(allied).toContainText("PKR 0 to 420");
  await expect(page.getByText("No total is marked as the lowest, because some costs are not known.")).toBeVisible();
  await expect(page.getByText("Lowest total of these accounts")).toHaveCount(0);
  // On a desktop the rows of the columns are level
  const tops = await Promise.all([0, 1, 2].map(async (n) => (await columns.nth(n).getByRole("term").filter({ hasText: /^Total$/ }).boundingBox())!.y));
  expect(new Set(tops.map(Math.round)).size).toBe(1);
  await expect(page.getByRole("main")).not.toContainText(/\b(best|winner)\b/i);
});

test("a sure lowest total is marked, and a change of the use removes the comparison", async ({ page }) => {
  await account(page, 1).selectOption("ubl-asaan");
  await account(page, 2).selectOption("hbl-asaan");
  await compare(page);
  await expect(page.getByRole("article").nth(0)).toContainText("Lowest total of these accounts");
  await expect(page.getByRole("article").nth(1)).not.toContainText("Lowest total of these accounts");
  await page.getByRole("group", { name: /ATMs of other banks/ }).getByText("2", { exact: true }).click();
  await expect(page.getByRole("article")).toHaveCount(0);
});

const type = (page: Page, name: string) => page.getByRole("group", { name: "Type of account" }).getByText(name, { exact: true }).click();
const summary = (page: Page) => page.getByRole("list", { name: "Short summary" }).getByRole("listitem");

test("the short summary stands above the columns: name, kind, total and what may be added", async ({ page }) => {
  await account(page, 1).selectOption("ubl-asaan");
  await account(page, 2).selectOption("abl-asaan-current");
  await account(page, 3).selectOption("meezan-asaan-current");
  await compare(page);
  await expect(summary(page)).toHaveText([
    "UBL Asaan AccountConventionalPKR 3,000 a year, before extra taxMay add up to: nothing",
    "Allied Asaan Account, currentConventionalAt least PKR 9,999 a year, before extra taxNot counted costs may add up to PKR 600, plus costs without an amount in the PDF",
    "Meezan Asaan Current AccountIslamicPKR 3,000 a year, before extra taxMay add up to: nothing",
  ]);
  expect((await summary(page).nth(2).boundingBox())!.y).toBeLessThan((await page.getByRole("article").first().boundingBox())!.y);
});

test("Current accounts: IBFT with an amount, and the balance question of these accounts", async ({ page }) => {
  await type(page, "Current");
  await account(page, 1).selectOption("ubl-mukammal");
  await account(page, 2).selectOption("hbl-current");
  await page.getByRole("group", { name: "Do you send more than Rs. 25,000 a month by IBFT (sending money to an account at another bank)?" }).getByText("Yes", { exact: true }).click();
  await page.getByLabel("Total amount in a month").fill("90,000");
  await page.getByLabel("Number of transfers in a month").fill("3");
  await page.getByRole("group", { name: "Your average balance" }).getByText("PKR 50,000 or more").click();
  const body = await sent(page);
  expect(body.choices.map((one: { account: string }) => one.account)).toEqual(["ubl-mukammal", "hbl-current"]);
  expect([body.transfers, body.transfer_amount, body.balance]).toEqual(["3", "90000", "50000"]);
  await expect(summary(page).nth(0)).toContainText("Lowest total of these accounts"); // the rule of the API, also in the summary
  await expect(summary(page).nth(1)).not.toContainText("Lowest");
});

test("Saving accounts: an unknown service charge is not counted, never zero, and no total is the lowest", async ({ page }) => {
  await type(page, "Saving");
  await account(page, 1).selectOption("ubl-saving");
  await account(page, 2).selectOption("hbl-saving");
  await expect(page.getByRole("group", { name: "Your average balance" })).toHaveCount(0);
  await compare(page);
  const charge = page.getByRole("article").nth(0).locator("dl > div").filter({ has: page.getByText("Service charge", { exact: true }) });
  await expect(charge).toHaveText("Service chargeNot countedAccount service charge");
  await expect(summary(page).nth(0)).toContainText("At least PKR 3,000 a year");
  await expect(summary(page).nth(0)).toContainText("Not counted: costs without an amount in the PDF");
  await expect(page.getByText("No total is marked as the lowest, because some costs are not known.")).toBeVisible();
  await expect(page.getByText("Lowest total of these accounts")).toHaveCount(0);
});

test('"Working and condition" opens the working, the condition and the notes of its own cost', async ({ page }) => {
  await account(page, 1).selectOption("ubl-asaan");
  await account(page, 2).selectOption("abl-asaan-current");
  await compare(page);
  const allied = page.getByRole("article").nth(1);
  const links = allied.getByText("Working and condition");
  await expect(links).toHaveCount(2);
  const [condition, note] = [allied.getByText("One fee for issuance, annual and renewal."), allied.getByText("The real charge can be higher if the bank")];
  await expect(condition).toBeHidden();
  await links.nth(0).click();
  await expect(condition).toBeVisible();
  await expect(allied.getByText("PKR 2,200, once a year")).toBeVisible();
  await expect(note).toBeHidden(); // only its own cost
  await links.nth(1).focus();
  await page.keyboard.press("Enter");
  await expect(note).toBeVisible();
  await links.nth(0).click();
  await expect(condition).toBeHidden();
});

test("one account is not enough, and the answers stay when the tab is changed", async ({ page }) => {
  await account(page, 1).selectOption("ubl-asaan");
  await page.getByRole("group", { name: /ATMs of other banks/ }).getByText("10", { exact: true }).click();
  await compare(page);
  await expect(page.getByRole("main").getByRole("alert")).toHaveText("Please choose 2 or 3 accounts.");
  await page.getByRole("tab", { name: "One account" }).click();
  await page.getByLabel("Bank", { exact: true }).selectOption("UBL");
  await expect(page.getByRole("group", { name: /ATMs of other banks/ }).getByRole("radio", { name: "10" })).toBeChecked();
  await page.getByRole("tab", { name: "Compare" }).click();
  await expect(account(page, 1)).toHaveValue("ubl-asaan");
});

for (const [device, width, height] of [["phone", 360, 740], ["desktop", 1280, 800]] as const) {
  test(`${device}, Roman Urdu, dark: stacked or side by side, and nothing is wider than the window`, async ({ page }) => {
    await page.setViewportSize({ width, height });
    await page.emulateMedia({ colorScheme: "dark" });
    await account(page, 1).selectOption("ubl-asaan");
    await account(page, 2).selectOption("abl-asaan-current");
    await page.getByRole("button", { name: "Roman Urdu" }).click();
    await page.getByRole("button", { name: "Muqabla karein" }).click();
    const [first, second] = [page.getByRole("article").nth(0), page.getByRole("article").nth(1)];
    await expect(second).toContainText("Kam se kam PKR 9,999 saalana");
    // The names of the fees in Roman Urdu, with the card as the bank writes it
    await expect(second).toContainText("Debit card ki saalana fee, UPI PayPak Basic");
    await expect(second).toContainText("Doosre bank ke account mein paise bhejna (IBFT)");
    await expect(second).toContainText("Account ka service charge");
    const list = page.getByRole("list", { name: "Mukhtasar" });
    await expect(list.getByRole("listitem")).toHaveCount(2);
    if (device === "phone") await expect(list).toBeInViewport({ ratio: 1 }); // the whole summary at once
    const [one, two] = [await first.boundingBox(), await second.boundingBox()];
    if (device === "phone") expect(two!.y).toBeGreaterThanOrEqual(one!.y + one!.height);
    else expect(two!.x).toBeGreaterThanOrEqual(one!.x + one!.width);
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
  });
}
