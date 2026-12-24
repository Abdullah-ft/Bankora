import { cn } from "@/lib/utils";

export function PlainText({ children, small = false }: { children: string; small?: boolean }) {
  return <p className={cn("break-words whitespace-pre-line", small && "text-sm text-muted-foreground")}>{children}</p>;
}
