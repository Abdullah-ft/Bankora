import { Calculator, Globe, House, Info, MessagesSquare } from "lucide-react";

/** The pages of the site, in the order of the menu, each with its icon */
export const PAGES = [
  { path: "/", name: "home", icon: House },
  { path: "/chat", name: "chat", icon: MessagesSquare },
  { path: "/calculator", name: "calculator", icon: Calculator },
  { path: "/international", name: "international", icon: Globe },
  { path: "/about", name: "about", icon: Info },
] as const;
