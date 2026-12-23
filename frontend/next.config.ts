import type { NextConfig } from "next";

const isExport = process.env.NEXT_OUTPUT_EXPORT === "1";
const nextConfig: NextConfig = {
  ...(isExport ? { output: "export" } : {}),
  allowedDevOrigins: ["127.0.0.1", "localhost"],
  /* config options here */
  ...(isExport ? {} : {
    cacheComponents: true,
    partialPrefetching: true,
    // The (app) layout is a client-side session gate that does not render
    // {children} until sign-in resolves. Skip implicit instant-navigation
    // validation so the dev overlay does not report every page as dropped.
    experimental: { instantInsights: { validationLevel: "manual-warning" as const } },
  }),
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
