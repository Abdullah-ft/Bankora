import { Geist } from "next/font/google";

// The fonts of the whole site. To change one, import another font and keep the names of the variables.
const body = Geist({ variable: "--font-body", subsets: ["latin"] });
const title = Geist({ variable: "--font-title", subsets: ["latin"] });

export const fonts = `${body.variable} ${title.variable}`;
