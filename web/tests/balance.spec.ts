import { expect, test, type Page } from "@playwright/test";

// The check of the balance decides if the page must ask for it. Without its answer no total may be calculated.
const CHECK = "**/api/calculator/balance";
const errors: string[] = [];
let sums: string[] = [];
test.beforeEach(async ({ page }) => {
  errors.length = 0;
  sums = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("request", (request) => /\/api\/calculator(\/compare)?$/.test(request.url()) && sums.push(request.postData() ?? ""));
});
test.afterEach(() => expect(errors).toEqual([]));

async function one(page: Page) {
  await page.getByLabel("Bank", { exact: true }).selectOption("UBL");
  await page.getByLabel("Account", { exact: true }).selectOption("UBL Mukammal Current Account");
  await page.getByLabel("Debit card", { exact: true }).selectOption("UBL PayPak Debit Card");
}
async function two(page: Page) {
  await page.getByRole("tab", { name: "Compare" }).click();
  await page.getByLabel(/^Account 1/).selectOption("ubl-mukammal");
  await page.getByLabel(/^Account 2/).selectOption("hbl-current");
}
const question = (page: Page) => page.getByRole("group", { name: "Your average balance" });
const checking = (page: Page) => page.getByText("Checking if your average balance changes the fees...");
const FAILED = "Your average balance can change the fees, and this could not be checked. No total is shown until the check works.";

for (const [tab, fill, name] of [["one account", one, "Calculate"], ["compare", two, "Compare"]] as const) {
  test(`${tab}, slow check: the button waits, then the question is there`, async ({ page }) => {
    let answer = () => {};
    const wait = new Promise<void>((done) => (answer = done));
    await page.route(CHECK, async (route) => {
      await wait;
      await route.continue();
    });
    await page.goto("/calculator");
    await fill(page);
    const button = page.getByRole("button", { name });
    await expect(checking(page)).toBeVisible();
    await expect(button).toBeDisabled();
    await page.locator("form").evaluate((form: HTMLFormElement) => form.requestSubmit()); // as with the Enter key
    await page.waitForTimeout(300);
    expect(sums).toEqual([]);
    answer();
    await expect(question(page).getByRole("radio")).toHaveCount(2);
    await expect(checking(page)).toHaveCount(0);
    await question(page).getByText("PKR 50,000 or more").click();
    await button.click();
    await expect.poll(() => sums.length).toBe(1);
    expect(JSON.parse(sums[0]).balance).toBe("50000");
  });

  test(`${tab}, failed check: a clear message in both languages, no total, and a new try`, async ({ page }) => {
    await page.route(CHECK, (route) => route.fulfill({ status: 503, json: { error: "database", message: { en: "The fee data can not be reached.", ur: "Fees ka data nahi mil raha." } } }));
    await page.goto("/calculator");
    await fill(page);
    const button = page.getByRole("button", { name });
    const alert = page.getByRole("main").getByRole("alert");
    await expect(alert).toHaveText(`${FAILED} The fee data can not be reached.`);
    await expect(button).toBeDisabled();
    await expect(page.locator("form").getByText(/^Counted:/)).toHaveCount(0); // nothing is counted yet
    await page.locator("form").evaluate((form: HTMLFormElement) => form.requestSubmit());
    await page.getByRole("button", { name: "Roman Urdu" }).click();
    await expect(alert).toHaveText("Average balance se fees badal sakti hain, aur yeh check nahi ho saka. Jab tak check na ho, total nahi dikhaya jata. Fees ka data nahi mil raha.");
    await page.getByRole("button", { name: "Dobara koshish karein" }).click();
    await expect(alert).toBeVisible(); // it failed again
    await page.getByRole("button", { name: "English" }).click();
    expect(sums).toEqual([]);
    await page.unroute(CHECK);
    await page.getByRole("button", { name: "Try again" }).click();
    await expect(question(page).getByRole("radio")).toHaveCount(2);
    await expect(alert).toHaveCount(0);
    await button.click();
    await expect.poll(() => sums.length).toBe(1);
  });
}

test("a check that never answers fails after 20 seconds", async ({ page }) => {
  await page.clock.install();
  await page.route(CHECK, () => {});
  await page.goto("/calculator");
  await one(page);
  await expect(checking(page)).toBeVisible();
  await page.clock.fastForward(21_000);
  await expect(page.getByRole("main").getByRole("alert")).toContainText(FAILED);
  await expect(page.getByRole("button", { name: "Calculate" })).toBeDisabled();
});

test("a late answer for the account before does not count for the new one", async ({ page }) => {
  let answer = () => {};
  const wait = new Promise<void>((done) => (answer = done));
  await page.route(CHECK, async (route) => {
    if (route.request().postData()?.includes("ubl-mukammal")) await wait;
    await route.continue().catch(() => {}); // the page has given up this request
  });
  await page.goto("/calculator");
  await one(page);
  await page.getByLabel("Account", { exact: true }).selectOption("UBL Asaan Account");
  await expect(page.getByRole("button", { name: "Calculate" })).toBeEnabled();
  answer();
  await page.waitForTimeout(300);
  await expect(question(page)).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Calculate" })).toBeEnabled();
});
