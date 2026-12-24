"use client";

import { Moon, Sun } from "lucide-react";
import { Button } from "@/components/ui/button";
import { switchTheme, useLanguage } from "@/lib/preferences";
import { text } from "@/lib/text";

export function ThemeSwitch() {
  const label = text("theme", useLanguage());
  return (
    <Button variant="ghost" className="-mr-2 size-9" aria-label={label} title={label} onClick={switchTheme}>
      <Moon aria-hidden className="dark:hidden" />
      <Sun aria-hidden className="hidden dark:block" />
    </Button>
  );
}
