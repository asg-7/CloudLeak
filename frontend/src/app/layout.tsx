import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "CloudLeak — Read-Only Cloud Cost & Infrastructure Intelligence",
  description:
    "Evidence-backed resource inventory, cost attribution, review candidates, and scenario estimation.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
