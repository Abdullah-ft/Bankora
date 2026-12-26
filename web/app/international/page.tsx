import type { Metadata } from "next";
import { CardAbroad } from "@/components/calculator/abroad";

export const metadata: Metadata = { title: "International" };

export default function InternationalPage() {
  return <CardAbroad />;
}
