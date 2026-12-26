import type { Metadata } from "next";
import { Calculator } from "@/components/calculator/calculator";

export const metadata: Metadata = { title: "Calculator" };

export default function CalculatorPage() {
  return <Calculator />;
}
