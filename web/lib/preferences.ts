"use client";

import { useLayoutEffect, useSyncExternalStore } from "react";
import { restore } from "./restore";
import type { Language } from "./types";

// <html> holds the language and the theme. The browser's storage keeps them for the next visit (restore.ts reads it).
const listeners = new Set<() => void>();

function save(key: string, value: string) {
  try {
    localStorage.setItem(key, value);
  } catch {
    // storage is switched off: the choice lasts until the page is closed
  }
}

function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => void listeners.delete(listener);
}

const current = (): Language => (document.documentElement.lang === "en" ? "en" : "ur");

/** The language of the page. An answer has its own language: that of the question. */
export const useLanguage = () => useSyncExternalStore<Language>(subscribe, current, () => "en");

export function setLanguage(language: Language) {
  document.documentElement.lang = language === "ur" ? "ur-Latn" : "en";
  save("bankora-language", language);
  listeners.forEach((listener) => listener());
}

export function switchTheme() {
  const dark = document.documentElement.classList.toggle("dark");
  save("bankora-theme", dark ? "dark" : "light");
}

/** React in development mode removes from <html> what the first script has set. This sets it again. */
export function restoreAgain() {
  restore();
  listeners.forEach((listener) => listener());
}

/** useLanguage for the main part of a page. React first draws it in English like the server, then in the language of
    the visitor. That second time ends the waiting that lib/restore.ts began. */
export function usePageLanguage() {
  const language = useLanguage();
  useLayoutEffect(() => {
    if (language === current()) document.documentElement.removeAttribute("data-wait");
  }, [language]);
  return language;
}
