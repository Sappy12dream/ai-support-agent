import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "EverCart — Support workspace",
  description: "Customer support and action agent",
};

export default function RootLayout({children}: Readonly<{children: React.ReactNode}>) {
  return <html lang="en"><body>{children}</body></html>;
}
