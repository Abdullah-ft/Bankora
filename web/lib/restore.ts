/** Sets on <html> what the visitor chose before. It runs in the browser before the first paint, as text inside the
    page (app/layout.tsx), so it must not use anything from outside of itself. */
export function restore() {
  const root = document.documentElement;
  const saved = (key: string) => {
    try {
      return localStorage.getItem(key);
    } catch {
      return null; // storage is switched off
    }
  };
  const theme = saved("bankora-theme");
  root.classList.toggle("dark", theme ? theme === "dark" : matchMedia("(prefers-color-scheme: dark)").matches);
  root.lang = saved("bankora-language") === "ur" ? "ur-Latn" : "en";
  // Before 1 January 2027 in Pakistan the fee lists are not in force
  root.toggleAttribute("data-early", Date.now() < Date.UTC(2026, 11, 31, 19));
}

/** The server writes the page in English. In Roman Urdu the page waits for its texts instead of showing English first. */
export const START = `(${restore.toString()})();if(document.documentElement.lang!=="en")document.documentElement.setAttribute("data-wait","")`;
