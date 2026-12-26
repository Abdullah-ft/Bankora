import { expect, test, type Page } from "@playwright/test";

async function send(page: Page, text: string) {
  await page.getByRole("textbox").fill(text);
  await page.getByRole("button", { name: /^(Send|Bhejein)$/ }).click();
}

test.beforeEach(async ({ page }) => {
  await page.goto("/chat");
});

test("a question, then a follow-up with a fee table", async ({ page, context }) => {
  await send(page, "What is the annual fee of a debit card?");
  await expect(page.getByText("Which bank: HBL, UBL, MCB, Allied or Meezan?")).toBeVisible();
  await send(page, "Meezan");
  const table = page.getByRole("table", { name: "Meezan Bank: card annual fee" });
  await expect(table.getByRole("row").nth(1)).toHaveText("Visa Classic Card (debit)PKR 3,500yearlytax is extraOnly on activated cards.14");
  await expect(table.getByRole("columnheader", { name: "PDF page" })).toBeVisible();
  await expect(page.getByText("Source: Meezan Schedule of Service Charges, Jan-Jun 2027.")).toBeVisible();
  const cookie = (await context.cookies()).find((c) => c.name === "bankora_chat");
  expect(cookie?.httpOnly).toBe(true);
});

test("all rows, the note and the other accounts of a fee", async ({ page }) => {
  await send(page, "locker");
  const table = page.getByRole("table");
  await expect(table.getByRole("row")).toHaveCount(3);
  await expect(table).toContainText("Normal locker (not digital)");
  await expect(table).toContainText("Or the actual cost if that is higher.");
  await expect(page.getByText("Note: the list does not say if you pay this in your case.")).toBeVisible();
  await expect(page.getByText("Allied Express Account")).toBeVisible();
});

test("a cost and its total", async ({ page }) => {
  await send(page, "cost");
  const table = page.getByRole("table");
  await expect(table).toContainText("PKR 1,200");
  await expect(table).toContainText("21, 30");
  await expect(table).toContainText("Total extra cost (maximum): PKR 1,530");
  await expect(page.getByText("The exchange rate gap is extra and not published.")).toBeVisible();
});

test("all cases as a table, and no line of the text is lost", async ({ page }) => {
  await send(page, "cases");
  const table = page.getByRole("table");
  await expect(table.getByRole("row")).toHaveCount(3);
  await expect(table).toContainText("PKR 572");
  await expect(table).toContainText("PKR 622");
  await expect(page.getByText("subject to the open market rate")).toBeVisible();
  await expect(page.getByText("= PKR 572")).toHaveCount(0);
});

test("all banks side by side, also on a phone", async ({ page }) => {
  await send(page, "SMS alert charges of all banks");
  const table = page.getByRole("table");
  await expect(table.getByRole("row")).toHaveCount(3);
  await expect(table.getByRole("row").nth(1)).toHaveText("HBLfreemonthlyPDF page 21PKR 325monthlyNothing with a balance of PKR 50,000 or abovePDF page 19");
  await expect(table.getByRole("row").nth(2)).toHaveText("Allied Banknot found in PDFCurrent account: PKR 250Saving account: PKR 425monthlyPDF page 16");
  await expect(page.getByRole("article").locator('img[src^="/banks/"]')).toHaveCount(2); // one in each row: the title is not about one bank
  await expect(page.getByText("Free: HBL; UBL.")).toBeVisible();
  await expect(page.getByText("does not mean free")).toBeVisible();
  await page.setViewportSize({ width: 360, height: 740 });
  await expect(table.getByText("PKR 425")).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
});

test("a rule with its source text and page", async ({ page }) => {
  await send(page, "rule");
  await expect(page.getByRole("blockquote")).toContainText("specific reason will be communicated in writing");
  await expect(page.getByText("SBP Consolidated Customer Onboarding Framework, PDF page 9")).toBeVisible();
});

test("waiting: a sign of life, and no second question", async ({ page }) => {
  await send(page, "slow");
  await expect(page.getByText("Looking it up...")).toBeVisible();
  await page.getByRole("textbox").fill("another");
  await expect(page.getByRole("button", { name: "Send" })).toBeDisabled();
  await expect(page.getByText("Looking it up...")).toBeHidden();
  await expect(page.getByRole("button", { name: "Send" })).toBeEnabled();
});

test("errors are clear, and the chat goes on", async ({ page }) => {
  await send(page, "limit");
  await expect(page.getByText("Too many messages. Please try again in 42 seconds.")).toBeVisible();
  await send(page, "broken");
  await expect(page.getByText("Something went wrong. Please try again.")).toBeVisible();
  await expect(page.getByText("Traceback")).toHaveCount(0);
  await send(page, "cut");
  await expect(page.getByText("The server can not be reached.")).toBeVisible();
  await page.getByRole("button", { name: "New chat" }).click();
  await expect(page.getByText("The server can not be reached.")).toHaveCount(0);
  await page.route("**/api/chat", (route) => route.abort());
  await send(page, "rule");
  await expect(page.getByText("The server can not be reached.")).toBeVisible();
  await page.unroute("**/api/chat");
  await send(page, "simple");
  await expect(page.getByText("The language models have reached their limit.")).toBeVisible();
  await expect(page.getByRole("table")).toContainText("PKR 3,500");
});

test("new chat forgets, loading the page again does not", async ({ page }) => {
  await send(page, "What is the annual fee of a debit card?");
  await expect(page.getByText("Which bank")).toBeVisible();
  await page.reload();
  await expect(page.getByText("Which bank")).toBeVisible();
  await page.getByRole("button", { name: "New chat" }).click();
  await expect(page.getByText("Which bank")).toHaveCount(0);
  await send(page, "Meezan");
  await expect(page.getByText("What do you want to know about Meezan?")).toBeVisible();
});

test("Enter sends, Shift+Enter begins a line, empty is not sent", async ({ page }) => {
  await expect(page.getByRole("button", { name: "Send" })).toBeDisabled();
  await page.getByRole("textbox").fill("one");
  await page.keyboard.press("Shift+Enter");
  await expect(page.getByRole("textbox")).toHaveValue("one\n");
  await page.keyboard.press("Enter");
  await expect(page.getByRole("textbox")).toHaveValue("");
  await expect(page.getByRole("blockquote")).toBeVisible();
});

test("the switch sets the language of the page, the question that of the answer", async ({ page }) => {
  await send(page, "urdu");
  await expect(page.locator("article")).toHaveAttribute("lang", "ur-Latn");
  await expect(page.getByRole("button", { name: "New chat" })).toBeVisible();
  await page.getByRole("button", { name: "Roman Urdu" }).click();
  await expect(page.getByRole("button", { name: "Nayi chat" })).toBeVisible();
  await expect(page.getByText("Apni branch se confirm karein")).toBeVisible();
  await send(page, "locker");
  await expect(page.getByRole("columnheader", { name: "Condition" })).toBeVisible();
});

test("an example in the empty chat is asked with one click", async ({ page }) => {
  await page.getByRole("button", { name: "Can a bank refuse my account?" }).click();
  await expect(page.getByText("You asked")).toBeVisible();
  await expect(page.getByRole("blockquote")).toBeVisible();
  await expect(page.getByRole("button", { name: "Can a bank refuse my account?" })).toHaveCount(0);
});

test("on a phone each fee is a card with all its values", async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 740 });
  await send(page, "locker");
  const rows = page.getByRole("table").getByRole("row");
  await expect(rows).toHaveCount(3);
  for (const value of ["Normal locker (not digital)", "PKR 6,000", "yearly", "tax is extra", "Or the actual cost if that is higher.", "5"]) {
    await expect(rows.nth(1).getByText(value, { exact: true })).toBeVisible();
  }
  const [first, second] = [(await rows.nth(1).boundingBox())!, (await rows.nth(2).boundingBox())!];
  expect(second.y).toBeGreaterThan(first.y + first.height);
  expect(first.width).toBeLessThanOrEqual(360);
  const label = rows.nth(1).getByRole("cell").filter({ hasText: "tax is extra" });
  expect(await label.evaluate((cell) => getComputedStyle(cell, "::before").content)).toContain("Tax");
});

test("the text of an answer is never read as HTML", async ({ page }) => {
  await send(page, "html");
  await expect(page.getByText("<b>bold</b>")).toBeVisible();
  await expect(page).toHaveTitle("Chat - Bankora");
});

test("only the cookie of the chat goes to the API, and only JSON is passed on", async ({ page, context, request, baseURL }) => {
  await context.addCookies([{ name: "other", value: "private", url: baseURL }]);
  await send(page, "headers");
  await expect(page.getByText(/cookies: none; visitor: [\d.:a-f]+; forwarded: none; key: yes/)).toBeVisible();
  expect((await request.post("/api/chat", { headers: { "content-type": "text/plain" }, data: '{"message":"rule"}' })).status()).toBe(415);
  expect((await request.post("/api/chat", { data: { message: "x".repeat(30_000) } })).status()).toBe(413);
});

test("on a phone the page does not scroll sideways, and the notes stay in view", async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 640 });
  for (const message of ["locker", "cost", "cases", "rule"]) {
    await send(page, message);
    await expect(page.getByText("Looking it up...")).toBeHidden();
  }
  await expect(page.getByRole("table")).toHaveCount(3);
  await send(page, "locker");
  await expect(page.getByRole("table")).toHaveCount(4);
  await expect(page.getByText("You asked").last()).toBeInViewport({ ratio: 1 }); // a long answer is read from its beginning
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(360);
  expect(await page.locator("main > .overflow-y-auto").evaluate((list) => list.scrollWidth - list.clientWidth)).toBeLessThanOrEqual(0);
  await expect(page.getByText("Fees valid 1 Jan - 30 Jun 2027", { exact: true })).toBeInViewport();
  await expect(page.getByText("Confirm with your branch", { exact: true })).toBeInViewport();
  await expect(page.getByRole("button", { name: "Send" })).toBeInViewport();
  await page.screenshot({ path: "test-results/phone.png" });
  await page.setViewportSize({ width: 1100, height: 900 });
  await page.screenshot({ path: "test-results/desktop.png" });
});
