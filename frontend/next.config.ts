import type { NextConfig } from "next";

const isExport = process.env.NEXT_OUTPUT_EXPORT === "1";
const nextConfig: NextConfig = {
  ...(isExport ? { output: "export" } : {}),
  allowedDevOrigins: ["127.0.0.1", "localhost"],
  /* config options here */
  ...(isExport ? {} : { cacheComponents: true, partialPrefetching: true }),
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
