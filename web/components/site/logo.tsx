import Image from "next/image";

/** The logo for the theme that is on. On a phone the mark alone. The files are in public/. */
export function Logo() {
  return (
    <>
      <Image src="/logo-mark.svg" alt="Bankora" width={202} height={213} loading="eager" className="h-8 w-auto sm:hidden" />
      <Image src="/logo-light.svg" alt="Bankora" width={1112} height={213} loading="eager" className="h-7 w-auto max-sm:hidden dark:hidden" />
      <Image src="/logo-dark.svg" alt="Bankora" width={1112} height={213} loading="eager" className="hidden h-7 w-auto sm:dark:block" />
    </>
  );
}
