import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "GST Invoice Verifier",
  description: "Purchase invoice intake and GST credit verification MVP",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-slate-50 text-slate-900 antialiased">
        {children}
      </body>
    </html>
  );
}
