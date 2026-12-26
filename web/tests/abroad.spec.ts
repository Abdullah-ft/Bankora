import { expect, test, type Page } from "@playwright/test";

const errors: string[] = [];
test.beforeEach(async ({ page }) => {
  errors.length = 0;
  page.on("pageerror", (error) => errors.push(error.message));
  await page.goto("/calculator/abroad");
});
test.afterEach(() => expect(errors).toEqual([]));

const calculators = (page: Page) => page.getByRole("navigation", { name: "Calculators" });
const fees = (page: Page) => page.getByRole("table", { name: /The normal fee of each bank/ });
const result = (page: Page) => page.getByRole("table", { name: /Extra cost at each bank/ });
const filer = (page: Page, answer: "Yes" | "No") => page.getByRole("group", { name: "Are you a tax filer?" }).getByText(answer, { exact: true }).click();
const amount = (page: Page, value: string) => page.getByLabel("Amount in rupees").fill(value);
const calculate = (page: Page) => page.getByRole("button", { name: "Calculate" }).click();

test("the calculator page leads to it and back", async ({ page }) => {
  await page.goto("/calculator");
  await calculators(page).getByRole("link", { name: "Card payment abroad" }).click();
  await expect(page).toHaveURL("/calculator/abroad");
  await expect(page).toHaveTitle("Card payment abroad - Bankora");
  await expect(calculators(page).getByRole("link", { name: "Card payment abroad" })).toHaveAttribute("aria-current", "page");
  await expect(page.getByRole("banner").getByRole("link", { name: "Calculator" })).toHaveAttribute("aria-current", "true");
  await calculators(page).getByRole("link", { name: "Yearly account cost" }).click();
  await expect(page).toHaveURL("/calculator");
});

test("before any input: the fee, minimum and page of each bank, and every lowest fee is marked", async ({ page }) => {
  await expect(fees(page).getByRole("row")).toHaveCount(6);
  await expect(fees(page).getByRole("row", { name: /^HBL/ })).toContainText("4%");
  await expect(fees(page).getByRole("row", { name: /^HBL/ })).toContainText("no minimum");
  await expect(fees(page).getByRole("row", { name: /^UBL/ })).toContainText("4.5%");
  await expect(fees(page).getByRole("row", { name: /^UBL/ })).toContainText("PKR 175");
  await expect(fees(page).getByRole("row", { name: /^UBL/ })).toContainText("40");
  await expect(fees(page).getByText("Lowest fee")).toHaveCount(2);
  for (const bank of [/^HBL/, /^Meezan/]) await expect(fees(page).getByRole("row", { name: bank })).toContainText("Lowest fee");
});

test("the page says what it is for, which card is used, and what is not included", async ({ page }) => {
  await expect(page.getByText(/purchases on foreign websites or in foreign shops, paid by debit card/)).toBeVisible();
  await expect(page.getByText(/an ordinary rupee debit card/)).toBeVisible();
  await expect(page.getByText(/exchange rate difference is not included/)).toBeVisible();
  await expect(page.getByText("The fees are valid from 1 January to 30 June 2027.")).toBeVisible();
  await expect(page.getByText(/PayPak Chip/)).toContainText("may not work abroad");
  await expect(page.getByText(/UBL Ameen has its own list/)).toContainText("4.5%, minimum PKR 175 (PDF page 81)");
  await expect(page.getByText(/If settled at open market rate/)).toBeVisible();
});

test("the amounts of the API for all five banks, with rates and pages", async ({ page }) => {
  await amount(page, "30,000");
  await filer(page, "Yes");
  const sent = page.waitForRequest((request) => request.url().endsWith("/api/calculator/abroad") && request.method() === "POST");
  await calculate(page);
  expect((await sent).postDataJSON()).toMatchObject({ amount: "30000", filer: true, region: "Punjab" });
  await expect(result(page).getByRole("row")).toHaveCount(6);
  await expect(result(page).getByRole("row").nth(1)).toHaveText("HBLLowest feePKR 7,000PKR 1,2004%PKR 180.50PKR 15021");
  await expect(result(page).getByRole("row").nth(5)).toContainText("4.5%, minimum PKR 175");
  await expect(result(page).getByRole("columnheader")).toHaveText(["Bank", "Total extra", "Bank fee", "Sales tax on the fee (16%)", "Advance tax (0.5%)", "PDF page"]);
  await expect(result(page).getByText("Lowest fee")).toHaveCount(2);
  await expect(page.getByText(/^PKR 30,000, tax filer, Punjab$/)).toBeVisible();
  await expect(fees(page)).toHaveCount(0);
  await amount(page, "31000"); // the amounts on the page are no longer those of the form
  await expect(result(page)).toHaveCount(0);
  await expect(fees(page)).toBeVisible();
});

test("the province: the default is said, and another one can be chosen", async ({ page }) => {
  await expect(page.getByText("Province used: Punjab (default). Change it under More options.")).toBeVisible();
  await expect(page.getByLabel("Province")).toBeHidden();
  await page.getByText("More options", { exact: true }).click();
  await page.getByLabel("Province").selectOption("Islamabad");
  await expect(page.getByText("Province used: Islamabad.")).toBeVisible();
  await amount(page, "500");
  await filer(page, "No");
  await calculate(page);
  await expect(result(page).getByRole("columnheader", { name: "Federal excise duty on the fee (16%)" })).toBeVisible();
  await expect(result(page).getByRole("columnheader", { name: "Advance tax (1%)" })).toBeVisible();
});

test("a bank without a clear fee is not zero, and no bank is marked", async ({ page }) => {
  await amount(page, "404");
  await filer(page, "Yes");
  await calculate(page);
  await expect(result(page).getByRole("row", { name: /^UBL/ })).toContainText("not clear in the PDF");
  await expect(result(page).getByText("Lowest fee")).toHaveCount(0);
  await expect(page.getByText("No bank is marked as the lowest, because a fee is not known.")).toBeVisible();
});

test("what is missing is said in the language of the page", async ({ page }) => {
  const alert = page.getByRole("main").getByRole("alert");
  await expect(fees(page)).toBeVisible();
  await calculate(page);
  await expect(alert).toHaveText("Please type an amount in rupees that is above zero and not too large.");
  await amount(page, "100");
  await calculate(page); // nobody is taken for a filer
  await expect(alert).toHaveText("Please choose if you are a tax filer.");
  await page.getByRole("button", { name: "Roman Urdu" }).click();
  await expect(alert).toHaveText("Chunein ke aap tax filer hain ya nahi.");
});

test("in Roman Urdu", async ({ page }) => {
  await page.getByRole("button", { name: "Roman Urdu" }).click();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Bahar card se payment par kitna extra lagta hai?");
  await expect(page.getByRole("table").getByText("Sab se kam fee")).toHaveCount(2);
  await page.getByLabel("Rupees mein amount").fill("30000");
  await page.getByRole("group", { name: "Kya aap tax filer hain?" }).getByText("Nahi", { exact: true }).click();
  await page.getByRole("button", { name: "Hisab lagayein" }).click();
  await expect(page.getByRole("table").getByRole("columnheader", { name: "Kul extra" })).toBeVisible();
  await expect(page.getByText(/Exchange rate ka farq shamil nahi/)).toBeVisible();
});

test("without the API the page says so and can try again", async ({ page }) => {
  await page.route("**/api/calculator/abroad", (route) => route.fulfill({ status: 502, json: { error: "offline", message: { en: "The server can not be reached.", ur: "Server se rabta nahi." } } }));
  await page.reload();
  await expect(page.getByRole("main").getByRole("alert")).toHaveText("The server can not be reached.");
  await page.unroute("**/api/calculator/abroad");
  await page.getByRole("button", { name: "Try again" }).click();
  await expect(fees(page)).toBeVisible();
});

for (const [device, width, height] of [["phone", 360, 740], ["desktop", 1280, 800]] as const) {
  test(`${device}: the result is in view and nothing is wider than the window`, async ({ page }) => {
    await page.setViewportSize({ width, height });
    for (const language of ["English", "Roman Urdu"]) {
      await page.getByRole("button", { name: language }).click();
      await page.getByLabel(/Amount in rupees|Rupees mein amount/).fill("30000");
      await page.getByRole("group", { name: /tax filer/ }).getByText(/^(Yes|Haan)$/).click();
      await page.getByRole("button", { name: /^(Calculate|Hisab lagayein)$/ }).click();
      await expect(page.getByRole("table").getByText("PKR 7,000").first()).toBeInViewport({ ratio: 1 });
      expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
    }
  });
}
