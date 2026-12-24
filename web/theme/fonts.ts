import { IBM_Plex_Sans } from "next/font/google";

// The fonts of the whole site. To change one, import another font and keep the names of the variables.
const body = IBM_Plex_Sans({ variable: "--font-body", subsets: ["latin"] });
const title = IBM_Plex_Sans({ variable: "--font-title", subsets: ["latin"] });

export const fonts = `${body.variable} ${title.variable}`;
