import { Landmark } from "lucide-react";
import Image from "next/image";
import { logoOf } from "@/lib/banks";
import { cn } from "@/lib/utils";

/** The logo of a bank on a white plate, so that its colours are the same in light and dark. The name of the bank always
    stands beside it as text, so the logo itself is not read out. Without a logo: "name" in its place, or a plain icon. */
export function BankMark({ bank, name, large = false, className }: { bank: string; name?: string; large?: boolean; className?: string }) {
  const logo = logoOf(bank)?.[large ? "large" : "small"];
  return (
    <span
      aria-hidden
      className={cn(
        "flex shrink-0 items-center justify-center rounded-md border",
        large ? "h-24 w-full px-5 py-4" : "h-9 w-20 px-1.5 py-1",
        logo ? "border-plate-line bg-plate" : "bg-muted text-muted-foreground",
        className,
      )}
    >
      {logo ? (
        <Image src={logo.file} alt="" width={logo.width} height={logo.height} unoptimized className="h-auto max-h-full w-auto max-w-full" />
      ) : name ? (
        <span className="font-heading text-2xl font-semibold text-foreground">{name}</span>
      ) : (
        <Landmark className={large ? "size-8" : "size-4"} strokeWidth={1.5} />
      )}
    </span>
  );
}
