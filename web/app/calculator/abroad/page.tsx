import type { Metadata } from "next";
import { CardAbroad } from "@/components/calculator/abroad";

export const metadata: Metadata = { title: "Card payment abroad" };

export default function CardAbroadPage() {
  return <CardAbroad />;
}
