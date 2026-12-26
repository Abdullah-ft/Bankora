import Image from "next/image";

/** The logo for the theme that is on, always with the name. The files are in public/. */
export function Logo() {
  return (
    <>
      <Image src="/logo-light.svg" alt="Bankora" width={1112} height={213} loading="eager" className="h-8 w-auto sm:h-10 dark:hidden" />
      <Image src="/logo-dark.svg" alt="Bankora" width={1112} height={213} loading="eager" className="hidden h-8 w-auto sm:h-10 dark:block" />
    </>
  );
}
