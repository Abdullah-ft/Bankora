import { IBM_Plex_Sans, Martian_Mono } from "next/font/google";

// The fonts of the whole site. To change one, import another font and keep the names of the variables.
const body = IBM_Plex_Sans({ variable: "--font-body", subsets: ["latin"] });
// Titles and all amounts: letters of equal width, like a printed receipt. "wdth": the narrow form (app/globals.css)
const title = Martian_Mono({ variable: "--font-title", subsets: ["latin"], axes: ["wdth"] });

export const fonts = `${body.variable} ${title.variable}`;
