import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Until the home page is there (step 3), the site opens with the chat
  redirects: async () => [{ source: "/", destination: "/chat", permanent: false }],
  cacheComponents: true,
  partialPrefetching: true,
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
