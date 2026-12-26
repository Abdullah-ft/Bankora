"use client";

import { setLanguage, useLanguage } from "@/lib/preferences";
import { text } from "@/lib/text";
import type { Language } from "@/lib/types";

const LANGUAGES: { code: Language; short: string; name: string }[] = [
  { code: "en", short: "EN", name: "English" },
  { code: "ur", short: "UR", name: "Roman Urdu" },
];

export function LanguageSwitch() {
  const language = useLanguage();
  return (
    <div role="group" aria-label={text("pageLanguage", language)} className="flex rounded-lg border p-0.5">
      {LANGUAGES.map(({ code, short, name }) => (
        <button
          key={code}
          type="button"
          aria-label={name}
          aria-pressed={language === code}
          onClick={() => setLanguage(code)}
          className="focus-line h-8 rounded-md px-2 text-xs font-medium text-muted-foreground transition-colors hover:text-foreground aria-pressed:bg-secondary aria-pressed:text-secondary-foreground"
        >
          {short}
        </button>
      ))}
    </div>
  );
}
