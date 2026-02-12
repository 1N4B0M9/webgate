import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "WebGate – AI Traffic Detection & Revenue Sharing",
  description:
    "Keep the web free for humans. AI agents pay per request. Website owners earn royalties automatically.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className="dark">
      <body className="min-h-screen antialiased">{children}</body>
    </html>
  );
}
