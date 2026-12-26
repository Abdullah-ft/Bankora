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
    await expect(page.getByRole("listitem").getByText(bank, { exact: true })).toBeVisible();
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

for (const [device, width, height] of [["phone", 360, 740], ["desktop", 1280, 800], ["tablet", 768, 1024], ["small desktop", 1024, 768]] as const) {
  test(`${device}: the notes stay in view on every page, nothing is wider than the window`, async ({ page }) => {
    await page.setViewportSize({ width, height });
    for (const language of ["English", "Roman Urdu"]) {
      for (const path of ["/", "/chat", "/calculator", "/international", "/about"]) {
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

const scene = (page: Page) => page.locator("canvas[data-scene]");
const picture = (page: Page) => scene(page).evaluate((canvas: HTMLCanvasElement) => canvas.toDataURL());
const PATHS = ["/", "/chat", "/calculator", "/international", "/about"];

test("the moving background: one on every page, never stretched, each page its own", async ({ page }) => {
  const names = new Set<string>();
  for (const width of [360, 1280]) {
    await page.setViewportSize({ width, height: 800 });
    for (const path of PATHS) {
      await page.goto(path);
      await expect(scene(page)).toHaveCount(1);
      await expect(scene(page)).toHaveAttribute("data-scene", "moving");
      names.add((await scene(page).getAttribute("data-name"))!);
      const ratio = () => scene(page).evaluate((canvas: HTMLCanvasElement) => canvas.width / canvas.clientWidth / (canvas.height / canvas.clientHeight));
      await expect.poll(ratio).toBeCloseTo(1, 1);
      const before = await picture(page);
      await expect.poll(async () => (await picture(page)) !== before).toBe(true);
    }
  }
  expect(names.size).toBe(PATHS.length);
});

test("the moving background stops in a hidden tab and out of view", async ({ page }) => {
  for (const path of PATHS) {
    await page.goto(path);
    await expect(scene(page)).toHaveAttribute("data-scene", "moving");
    const hide = (hidden: boolean) =>
      page.evaluate((value) => {
        Object.defineProperty(document, "hidden", { configurable: true, get: () => value });
        document.dispatchEvent(new Event("visibilitychange"));
      }, hidden);
    await hide(true);
    await expect(scene(page)).toHaveAttribute("data-scene", "stopped");
    const before = await picture(page);
    await page.waitForTimeout(200);
    expect(await picture(page)).toBe(before);
    await hide(false);
    await expect(scene(page)).toHaveAttribute("data-scene", "moving");
  }
  await page.goto("/");
  await page.mouse.wheel(0, 5000);
  await expect(scene(page)).toHaveAttribute("data-scene", "stopped");
});

test("with reduced motion every background stands still, and is there", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  for (const path of PATHS) {
    await page.goto(path);
    await expect(scene(page)).toHaveAttribute("data-scene", "still");
    const drawn = () => scene(page).evaluate((canvas: HTMLCanvasElement) => canvas.getContext("2d")!.getImageData(0, 0, canvas.width, canvas.height).data.some((value) => value > 0));
    await expect.poll(drawn).toBe(true);
    const before = await picture(page);
    await page.mouse.move(700, 300);
    await page.waitForTimeout(150);
    expect(await picture(page)).toBe(before);
  }
});

test("the menu: five pages with an icon each, at the top on a desktop and at the bottom on a phone", async ({ page }) => {
  const names = ["Home", "Chat", "Calculator", "International", "About"];
  for (const [width, height] of [[1280, 800], [800, 1000], [390, 844], [360, 640]]) {
    await page.setViewportSize({ width, height });
    await page.goto("/about");
    const menu = page.getByRole("navigation", { name: "Pages", exact: true });
    await expect(menu).toHaveCount(1); // only one of the two is there for a screen reader
    const links = menu.getByRole("link");
    await expect(links).toHaveText(names);
    await expect(menu.locator("a svg")).toHaveCount(5);
    await expect(links.last()).toHaveAttribute("aria-current", "page");
    for (const link of await links.all()) {
      await expect(link).toBeInViewport({ ratio: 1 });
      const box = (await link.boundingBox())!;
      expect(box.height).toBeGreaterThanOrEqual(44);
      expect(await link.evaluate((a) => a.scrollWidth - a.clientWidth)).toBeLessThanOrEqual(0); // the label is not cut
    }
    const y = (await menu.boundingBox())!.y;
    if (width < 768) expect(y).toBeGreaterThan(height * 0.8);
    else expect(y).toBeLessThan(100);
    await links.nth(3).click();
    await expect(page).toHaveURL("/international");
  }
});

test("logos: SVG without a background, whole, equally large; the bank logos stand on white in the dark", async ({ page, request }) => {
  for (const name of ["hbl", "ubl", "mcb", "abl", "meezan", "sbp"]) {
    const file = await request.get(`/banks/${name}.svg`);
    expect(file.status()).toBe(200);
    expect(await file.text()).not.toContain("<image");
  }
  for (const [colorScheme, plate] of [["light", "rgba(0, 0, 0, 0)"], ["dark", "rgb(255, 255, 255)"]] as const) {
    await page.emulateMedia({ colorScheme });
    for (const path of ["/", "/international", "/about"]) {
      await page.goto(path);
      const images = page.getByRole("main").getByRole("listitem").or(page.getByRole("row")).locator('img[src^="/banks/"]:not([src*="sbp"])');
      await expect(images).toHaveCount(5);
      const areas: number[] = [];
      for (const image of await images.all()) {
        await image.scrollIntoViewIfNeeded();
        await expect.poll(() => image.evaluate((img: HTMLImageElement) => img.naturalWidth)).toBeGreaterThan(0);
        const got = await image.evaluate((img: HTMLImageElement) => {
          const [own, outer] = [img.getBoundingClientRect(), img.parentElement!.getBoundingClientRect()];
          return { shown: own.width / own.height, real: img.naturalWidth / img.naturalHeight, area: own.width * own.height, above: own.top - outer.top, plate: getComputedStyle(img.parentElement!).backgroundColor };
        });
        expect(Math.abs(got.shown / got.real - 1)).toBeLessThan(0.02); // not stretched
        expect(got.above).toBeGreaterThanOrEqual(5);
        expect(got.plate).toBe(plate);
        areas.push(got.area);
      }
      expect(Math.min(...areas)).toBeGreaterThan(3600); // 1250 before
      expect(Math.max(...areas) / Math.min(...areas)).toBeLessThan(1.05);
    }
  }
});

test("the SBP logo stands with the rules for opening an account", async ({ page }) => {
  const sbp = page.getByRole("main").locator('img[src="/banks/sbp.svg"]');
  for (const path of ["/", "/about"]) {
    await page.goto(path);
    await expect(sbp).toHaveCount(1);
  }
  await page.goto("/chat");
  await page.getByRole("textbox").fill("rule");
  await page.keyboard.press("Enter");
  await expect(page.getByRole("blockquote")).toBeVisible();
  await expect(sbp).toHaveCount(1);
  const box = (await sbp.boundingBox())!;
  expect(box.width).toBeGreaterThanOrEqual(56);
  expect(box.width / box.height).toBeCloseTo(1, 1);
});

test("home: the receipt shows what each bank adds, with the amounts of the API", async ({ page }) => {
  await page.goto("/");
  const part = page.getByRole("region", { name: "One purchase, five receipts" });
  await expect(part.getByRole("listitem")).toHaveCount(5);
  const receipt = part.getByRole("group", { name: "Receipt" });
  await expect(receipt).toContainText("Habib Bank Limited");
  await expect(receipt.getByText("PKR 30,000", { exact: true })).toBeVisible();
  await expect(receipt.getByText("PKR 7,000", { exact: true })).toBeVisible();
  await expect(receipt).toContainText("Bank fee (4%)");
  await expect(receipt).toContainText("PDF page 21");
  await expect(receipt.getByText("Lowest fee")).toBeVisible();
  await part.getByRole("button", { name: /United Bank Limited/ }).click();
  await expect(part.getByRole("button", { name: /United Bank Limited/ })).toHaveAttribute("aria-pressed", "true");
  await expect(receipt).toContainText("United Bank Limited");
  await expect(receipt).toContainText("4.5%, minimum PKR 175");
  await expect(receipt.getByText("PKR 7,020", { exact: true })).toBeVisible();
  await expect(receipt.getByText("Lowest fee")).toHaveCount(0);
  await expect(part.getByText(/exchange rate difference is not included/)).toBeVisible();
});

test("home: without the API there are no amounts, and the banks are still there", async ({ page }) => {
  await page.route("**/api/calculator/abroad", (route) => route.fulfill({ status: 200, json: { error: "offline", message: { en: "The server can not be reached.", ur: "x" } } }));
  await page.goto("/");
  const part = page.getByRole("region", { name: "One purchase, five receipts" });
  await expect(part.getByText("The server can not be reached.")).toBeVisible();
  await expect(part.getByRole("listitem")).toHaveCount(5);
  const amounts = (await part.innerText()).match(/PKR [\d,.]+/g)!;
  expect(new Set(amounts.map((amount) => amount.replace(/\D/g, "")))).toEqual(new Set(["30000"])); // only the price of the example
});

test("home, phone: the receipt of a bank comes into view when the bank is chosen", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  await page.getByRole("button", { name: /MCB Bank/ }).click();
  await expect(page.getByRole("group", { name: "Receipt" }).getByText("Total extra")).toBeInViewport({ ratio: 1 });
});

test("the footer: on every page except the chat, which has the line about the banks below its input", async ({ page }) => {
  for (const path of ["/", "/calculator", "/international", "/about"]) {
    await page.goto(path);
    const footer = page.getByRole("contentinfo");
    await expect(footer.getByText("Bankora is not affiliated with these banks or SBP.")).toBeVisible();
    await expect(footer.getByRole("link")).toHaveCount(6);
  }
  await page.goto("/chat");
  await expect(page.getByRole("contentinfo")).toHaveCount(0);
  await expect(page.getByText("Bankora is not affiliated with these banks or SBP.")).toBeInViewport({ ratio: 1 });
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

test("the dots of the home page show the logo in its own three colours", async ({ page }) => {
  for (const [width, height] of [[390, 844], [1366, 900]]) {
    await page.setViewportSize({ width, height });
    for (const colorScheme of ["light", "dark"] as const) {
      await page.emulateMedia({ colorScheme, reducedMotion: "reduce" }); // the dots stand at their places at once
      await page.goto("/");
      await expect(scene(page)).toHaveAttribute("data-scene", "still");
      const seen = await scene(page).evaluate((canvas: HTMLCanvasElement) => {
        const { data } = canvas.getContext("2d")!.getImageData(0, 0, canvas.width, canvas.height);
        const near = ([r, g, b]: number[]) => {
          let count = 0;
          for (let i = 0; i < data.length; i += 4) if (data[i + 3] > 200 && Math.abs(data[i] - r) + Math.abs(data[i + 1] - g) + Math.abs(data[i + 2] - b) < 24) count++;
          return count;
        };
        return { edge: near([45, 212, 191]), line: near([167, 243, 230]), orange: near([255, 152, 0]) };
      });
      expect(seen.edge).toBeGreaterThan(seen.line);
      expect(seen.line).toBeGreaterThan(60);
      expect(seen.orange).toBeGreaterThan(40);
      expect(seen.orange).toBeLessThan(seen.edge); // before, every dot was orange
    }
  }
});
