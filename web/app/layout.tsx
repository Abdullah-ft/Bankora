import type { Metadata } from "next";
import { SiteFrame } from "@/components/site/site-frame";
import { START } from "@/lib/restore";
import { fonts } from "@/theme/fonts";
import "./globals.css";

export const metadata: Metadata = {
  title: { default: "Bankora", template: "%s - Bankora" },
  description: "Fees of HBL, UBL, MCB, Allied and Meezan, card costs abroad, and banking rules.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    // The script sets the language and the theme on <html> before React starts, so they differ from what the server wrote
    <html lang="en" className={`${fonts} antialiased`} suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: START }} />
      </head>
      <body>
        <SiteFrame>{children}</SiteFrame>
      </body>
    </html>
  );
}
