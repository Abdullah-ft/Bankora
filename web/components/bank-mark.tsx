/* eslint-disable @next/next/no-img-element -- small SVG files of our own: next/image has nothing to do here */
import { Landmark } from "lucide-react";
import { logoOf } from "@/lib/banks";
import { cn } from "@/lib/utils";

// The logo in a small place is 1.25 times wider from a tablet on
const SIZES = { small: { place: "h-14 w-34 sm:h-17 sm:w-42 sm:[--logo:1.25]", area: 2400 }, large: { place: "h-26 w-56", area: 7600 } };

/** The logo of a bank. All logos have the same area and clear space around them. In the dark they stand on white, because the letters of Allied and Meezan
    are dark and may not be recoloured. The name of the bank always stands beside it as text, so the logo itself is not read out. Without a logo: a plain icon. */
export function BankMark({ bank, large = false, className }: { bank: string; large?: boolean; className?: string }) {
  const { place, area } = SIZES[large ? "large" : "small"];
  const logo = logoOf(bank, area);
  return (
    <span aria-hidden className={cn("flex shrink-0 items-center dark:justify-center dark:rounded-sm", place, logo ? "dark:bg-plate" : "text-muted-foreground dark:bg-muted", className)}>
      {logo ? (
        <img src={logo.file} alt="" width={logo.width} height={logo.height} style={{ width: `calc(${logo.width}px * var(--logo, 1))`, height: `calc(${logo.height}px * var(--logo, 1))` }} decoding="async" />
      ) : (
        <Landmark className={large ? "size-10" : "size-6"} strokeWidth={1.5} />
      )}
    </span>
  );
}

/** The seal of the State Bank of Pakistan. White belongs to it, so it needs nothing behind it in the dark. */
export function SbpMark({ className }: { className?: string }) {
  return <img src="/banks/sbp.svg" alt="" width={533} height={533} decoding="async" className={cn("size-16 shrink-0", className)} />;
}
