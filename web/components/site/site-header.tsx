import Link from "next/link";
import { LanguageSwitch } from "./language-switch";
import { Logo } from "./logo";
import { TopMenu } from "./menu";
import { NoticeBar } from "./notice-bar";
import { ThemeSwitch } from "./theme-switch";

export function SiteHeader({ path }: { path: string }) {
  return (
    <header className="sticky top-0 z-20 bg-background" style={{ viewTransitionName: "site-header" }}>
      <div className="mx-auto flex h-15 max-w-6xl items-center gap-5 px-4 sm:px-6 md:h-18 lg:gap-6 xl:gap-10">
        <Link href="/" className="focus-line shrink-0 rounded-md">
          <Logo />
        </Link>
        <TopMenu path={path} />
        <div className="ml-auto flex items-center gap-2">
          <LanguageSwitch />
          <ThemeSwitch />
        </div>
      </div>
      <NoticeBar />
    </header>
  );
}
