import { passOn } from "@/lib/backend";

export const GET = (request: Request) => passOn(request, "/calculator/abroad/rate");
