import type { Metadata } from "next";
import { fonts } from "@/theme/fonts";
import "./globals.css";

export const metadata: Metadata = {
  title: "Bankora",
  description: "Fees of HBL, UBL, MCB, Allied and Meezan, card costs abroad, and banking rules.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className={`${fonts} h-full antialiased`}>
      <body className="flex h-dvh flex-col">{children}</body>
    </html>
  );
}
