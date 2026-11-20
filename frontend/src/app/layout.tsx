import type { Metadata } from "next";
import "./globals.css";
import { AuthProvider } from "@/lib/auth-context";

export const metadata: Metadata = {
  title: "CyberRisk Terminal — Decision Support System",
  description:
    "Enterprise decision-support platform for cyber risk financial quantification, Monte Carlo loss simulation, and budget-constrained portfolio optimization.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className="dark h-full antialiased">
      <body className="min-h-screen flex flex-col bg-surface text-on-surface font-body antialiased selection:bg-primary selection:text-on-primary">
        <a
          href="#main-content"
          className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-50 focus:px-4 focus:py-2 focus:bg-primary focus:text-on-primary font-label text-label-sm rounded-xs"
        >
          Skip to content
        </a>
        <div className="scanline-overlay fixed inset-0 z-50 pointer-events-none" aria-hidden="true" />
        <AuthProvider>{children}</AuthProvider>
      </body>
    </html>
  );
}
