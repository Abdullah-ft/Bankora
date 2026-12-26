import { passOn } from "@/lib/backend";

export const POST = (request: Request) => passOn(request, "/calculator/compare");
