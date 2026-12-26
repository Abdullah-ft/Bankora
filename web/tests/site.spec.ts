import { expect, test, type Page } from "@playwright/test";

const errors: string[] = [];
test.beforeEach(({ page }) => {
  errors.length = 0;
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => message.type() === "error" && errors.push(message.text()));
});
test.afterEach(() => expect(errors).toEqual([]));

const isDark = (page: Page) => page.evaluate(() => document.documentElement.classList.contains("dark"));

test("home: five banks, and an example of each language starts a chat", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Know the bank fee before you pay it.");
  for (const bank of ["Habib Bank Limited", "United Bank Limited", "MCB Bank", "Allied Bank", "Meezan Bank"]) {
    await expect(page.getByText(bank, { exact: true })).toBeVisible();
  }
  for (const question of ["Can a bank refuse my account?", "Kya bank mujhe account kholne se inkaar kar sakta hai? Wajah batani hogi?"]) {
    await page.getByRole("link", { name: "Home" }).click();
    await page.getByRole("button", { name: question }).click();
    await expect(page).toHaveURL("/chat");
    await expect(page.getByRole("log").getByText(question)).toBeVisible();
  }
  await expect(page.getByRole("blockquote")).toHaveCount(2);
  await page.reload();
  await expect(page.getByRole("blockquote")).toHaveCount(2); // the example is not asked again
});

test("home: an example that is clicked while an answer is on its way waits for it", async ({ page }) => {
  await page.goto("/chat");
  await page.getByRole("textbox").fill("slow");
  await page.keyboard.press("Enter");
  await expect(page.getByText("Looking it up...")).toBeVisible();
  await page.getByRole("link", { name: "Home" }).click();
  await page.getByRole("button", { name: "Can a bank refuse my account?" }).click();
  await expect(page.getByRole("blockquote")).toHaveCount(2);
  await expect(page.getByRole("log").getByText("Can a bank refuse my account?")).toHaveCount(1);
});

test("the language is kept, and the page never shows English first", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Roman Urdu" }).click();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Bank ki fee jaanein, dene se pehle.");
  await page.getByRole("link", { name: "About" }).click();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Bankora ke bare mein");
  // Note every heading that is visible while the page loads
  await page.addInitScript(() => {
    const seen: string[] = ((window as unknown as { seen: string[] }).seen = []);
    const look = () => {
      const heading = document.querySelector("h1");
      if (heading && getComputedStyle(heading).visibility === "visible") seen.push(heading.textContent ?? "");
      requestAnimationFrame(look);
    };
    requestAnimationFrame(look);
  });
  await page.reload();
  await expect(page.locator("html")).toHaveAttribute("lang", "ur-Latn");
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  await expect.poll(() => page.evaluate(() => (window as unknown as { seen: string[] }).seen.length)).toBeGreaterThan(0);
  expect(new Set(await page.evaluate(() => (window as unknown as { seen: string[] }).seen))).toEqual(new Set(["Bankora ke bare mein"]));
  await page.getByRole("button", { name: "English" }).click();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("About Bankora");
});

test("dark mode follows the computer until the visitor chooses", async ({ page }) => {
  await page.emulateMedia({ colorScheme: "dark" });
  await page.goto("/");
  expect(await isDark(page)).toBe(true);
  await expect(page.locator("body")).toHaveCSS("background-color", "rgb(12, 18, 32)");
  await page.getByRole("button", { name: "Switch between light and dark" }).click();
  await expect(page.locator("body")).toHaveCSS("background-color", "rgb(255, 255, 255)");
  await page.reload();
  expect(await isDark(page)).toBe(false);
});

test("without storage both switches still work", async ({ page }) => {
  await page.addInitScript(() => {
    for (const name of ["localStorage", "sessionStorage"]) {
      Object.defineProperty(window, name, { get: () => { throw new Error("blocked"); } });
    }
  });
  await page.goto("/");
  await page.getByRole("button", { name: "Roman Urdu" }).click();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Bank ki fee jaanein, dene se pehle.");
  await page.getByRole("button", { name: "Light ya dark karein" }).click();
  expect(await isDark(page)).toBe(true);
  await page.getByRole("link", { name: "Chat" }).click();
  await expect(page).toHaveURL("/chat"); // the home page has a button with the same text
  await page.getByRole("button", { name: "Can a bank refuse my account?" }).click();
  await expect(page.getByRole("blockquote")).toBeVisible();
});

for (const { time, early } of [{ time: "2026-12-31T23:59:00+05:00", early: true }, { time: "2027-01-01T00:00:00+05:00", early: false }]) {
  test(`"not in force yet" at ${time}: ${early}`, async ({ page }) => {
    await page.clock.setFixedTime(new Date(time));
    await page.goto("/");
    await expect(page.getByText("Not in force yet")).toBeVisible({ visible: early });
    await expect(page.getByText("Fees valid 1 Jan - 30 Jun 2027")).toBeVisible();
  });
}

for (const [device, width, height] of [["phone", 360, 740], ["desktop", 1280, 800]] as const) {
  test(`${device}: the notes stay in view on every page, nothing is wider than the window`, async ({ page }) => {
    await page.setViewportSize({ width, height });
    for (const language of ["English", "Roman Urdu"]) {
      for (const path of ["/", "/chat", "/calculator", "/about"]) {
        await page.goto(path);
        await page.getByRole("button", { name: language }).click();
        await page.mouse.wheel(0, 5000);
        await expect(page.getByText(/^Fees valid:? 1 Jan - 30 Jun 2027$/)).toBeInViewport({ ratio: 1 });
        await expect(page.getByText(/^(Confirm with your branch|Apni branch se confirm karein)$/)).toBeInViewport({ ratio: 1 });
        expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
      }
    }
  });
}

test("the icons and the logo are there", async ({ page, request }) => {
  await page.goto("/about");
  const icons = await page.locator('link[rel*="icon"]').evaluateAll((links) => links.map((link) => link.getAttribute("href")!));
  expect(icons).toHaveLength(3);
  for (const path of [...icons, "/logo-light.svg", "/logo-dark.svg", "/logo-mark.svg"]) expect((await request.get(path)).status()).toBe(200);
  await expect(page.getByRole("link", { name: "Bankora" })).toBeVisible();
  await expect(page).toHaveTitle("About - Bankora");
});
