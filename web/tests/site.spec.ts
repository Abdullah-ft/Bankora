import { expect, test, type Page } from "@playwright/test";

const errors: string[] = [];
test.beforeEach(({ page }) => {
  errors.length = 0;
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => message.type() === "error" && errors.push(message.text()));
});
test.afterEach(() => expect(errors).toEqual([]));

/** A page of the menu. The footer and the cards of the home page lead to the same pages. */
const menu = (page: Page, name: string) => page.getByRole("banner").getByRole("link", { name });
const isDark = (page: Page) => page.evaluate(() => document.documentElement.classList.contains("dark"));

test("home: five banks, and an example of each language starts a chat", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Know the bank fee before you pay it.");
  for (const bank of ["Habib Bank Limited", "United Bank Limited", "MCB Bank", "Allied Bank", "Meezan Bank"]) {
    await expect(page.getByText(bank, { exact: true })).toBeVisible();
  }
  for (const question of ["Can a bank refuse my account?", "Kya bank mujhe account kholne se inkaar kar sakta hai? Wajah batani hogi?"]) {
    await menu(page, "Home").click();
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
  await menu(page, "Home").click();
  await page.getByRole("button", { name: "Can a bank refuse my account?" }).click();
  await expect(page.getByRole("blockquote")).toHaveCount(2);
  await expect(page.getByRole("log").getByText("Can a bank refuse my account?")).toHaveCount(1);
});

test("the language is kept, and the page never shows English first", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Roman Urdu" }).click();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Bank ki fee jaanein, dene se pehle.");
  await menu(page, "About").click();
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
  await menu(page, "Chat").click();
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
      for (const path of ["/", "/chat", "/calculator", "/calculator/abroad", "/about"]) {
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
  await expect(page.getByRole("banner").getByRole("link", { name: "Bankora" })).toBeVisible();
  await expect(page).toHaveTitle("About - Bankora");
});

test("home: the two buttons lead to the chat and the calculator", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("main").getByRole("link", { name: "Ask a question" }).click();
  await expect(page).toHaveURL("/chat");
  await page.goto("/");
  await page.getByRole("main").getByRole("link", { name: "Open the calculator" }).click();
  await expect(page).toHaveURL("/calculator");
});

const dots = (page: Page) => page.locator("canvas[data-dots]");
test("the picture of the dots is not stretched", async ({ page }) => {
  for (const width of [360, 1280, 1700]) {
    await page.setViewportSize({ width, height: 800 });
    await page.goto("/");
    await expect(dots(page)).toHaveAttribute("data-dots", "moving");
    const ratio = () => dots(page).evaluate((canvas: HTMLCanvasElement) => canvas.width / canvas.clientWidth / (canvas.height / canvas.clientHeight));
    await expect.poll(ratio).toBeCloseTo(1, 2);
  }
});

test("the moving dots: only on the home page, and they stop in a hidden tab and out of view", async ({ page }) => {
  await page.goto("/");
  await expect(dots(page)).toHaveAttribute("data-dots", "moving");
  const hide = (hidden: boolean) =>
    page.evaluate((value) => {
      Object.defineProperty(document, "hidden", { configurable: true, get: () => value });
      document.dispatchEvent(new Event("visibilitychange"));
    }, hidden);
  await hide(true);
  await expect(dots(page)).toHaveAttribute("data-dots", "stopped");
  const picture = () => dots(page).evaluate((canvas: HTMLCanvasElement) => canvas.toDataURL());
  const before = await picture();
  await page.waitForTimeout(200);
  expect(await picture()).toBe(before);
  await hide(false);
  await expect(dots(page)).toHaveAttribute("data-dots", "moving");
  await expect.poll(async () => (await picture()) !== before).toBe(true);
  await page.mouse.wheel(0, 5000);
  await expect(dots(page)).toHaveAttribute("data-dots", "stopped");
  for (const path of ["/chat", "/calculator", "/calculator/abroad", "/about"]) {
    await page.goto(path);
    await expect(page.locator("canvas")).toHaveCount(0);
  }
});

test("with reduced motion the dots stand still, and are there", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto("/");
  await expect(dots(page)).toHaveAttribute("data-dots", "still");
  const drawn = () => dots(page).evaluate((canvas: HTMLCanvasElement) => canvas.getContext("2d")!.getImageData(0, 0, canvas.width, canvas.height).data.some((value) => value > 0));
  await expect.poll(drawn).toBe(true);
});

test("bank logos: the official files are shown, and a bank without one has its name", async ({ page }) => {
  await page.goto("/");
  const banks = page.getByRole("region", { name: "Five banks" }).getByRole("listitem");
  await expect(banks).toHaveCount(5);
  const images = page.getByRole("main").locator('img[src*="/banks/"]');
  await expect(images).toHaveCount(2);
  for (const image of await images.all()) {
    await image.scrollIntoViewIfNeeded();
    await expect.poll(() => image.evaluate((img: HTMLImageElement) => img.naturalWidth)).toBeGreaterThan(0);
    const [shown, real] = await image.evaluate((img: HTMLImageElement) => [img.clientWidth / img.clientHeight, img.naturalWidth / img.naturalHeight]);
    expect(shown).toBeCloseTo(real, 1);
  }
  await expect(page.getByRole("main").getByText("Bankora is not affiliated with these banks.")).toBeVisible();
});

test("the footer: on every page except the chat, which has the line about the banks below its input", async ({ page }) => {
  for (const path of ["/", "/calculator", "/calculator/abroad", "/about"]) {
    await page.goto(path);
    const footer = page.getByRole("contentinfo");
    await expect(footer.getByText("Bankora is not affiliated with these banks.")).toBeVisible();
    await expect(footer.getByRole("link")).toHaveCount(6);
  }
  await page.goto("/chat");
  await expect(page.getByRole("contentinfo")).toHaveCount(0);
  await expect(page.getByText("Bankora is not affiliated with these banks.")).toBeInViewport({ ratio: 1 });
});

test("the logo is large and complete, also on a phone", async ({ page }) => {
  for (const [width, least] of [[360, 32], [1280, 38]]) {
    await page.setViewportSize({ width, height: 740 });
    await page.goto("/");
    const box = (await page.getByRole("banner").getByRole("img", { name: "Bankora" }).boundingBox())!;
    expect(box.height).toBeGreaterThanOrEqual(least);
    expect(box.width / box.height).toBeGreaterThan(5); // the mark and the name
  }
});
