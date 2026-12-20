import type { Metadata } from "next";
import Link from "next/link";
import type { ReactNode } from "react";
import { QueryProvider } from "@/lib/query-provider";
import "./globals.css";

export const metadata: Metadata = {
  title: "PulseSeat · High-Concurrency Ticketing Platform",
  description:
    "Flash-sale event ticketing and real-time seat reservation platform engineered with Clean Architecture.",
};

interface RootLayoutProps {
  readonly children: ReactNode;
}

export default function RootLayout({ children }: RootLayoutProps) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-slate-950 text-slate-100 antialiased">
        <QueryProvider>
          <header className="border-b border-slate-800 bg-slate-950/90">
            <nav className="mx-auto flex max-w-5xl items-center justify-between px-6 py-4">
              <Link href="/" className="text-lg font-bold tracking-tight text-white">
                PulseSeat
              </Link>
              <div className="flex items-center gap-5 text-sm text-slate-300">
                <Link href="/events" className="transition hover:text-white">
                  Events
                </Link>
                <Link href="/orders" className="transition hover:text-white">
                  Orders
                </Link>
                <Link href="/admin" className="transition hover:text-white">
                  Admin
                </Link>
                <Link
                  href="/auth/login"
                  className="rounded-md border border-slate-700 px-3 py-1.5 text-xs font-medium transition hover:border-slate-500"
                >
                  Sign In
                </Link>
              </div>
            </nav>
          </header>
          <main className="mx-auto max-w-5xl px-6 py-10">{children}</main>
        </QueryProvider>
      </body>
    </html>
  );
}
