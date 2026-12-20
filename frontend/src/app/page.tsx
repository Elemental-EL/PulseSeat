import Link from "next/link";
import { HealthStatusBadge } from "@/components/ui/health-status-badge";

export default function HomePage() {
  return (
    <div className="space-y-8">
      <section className="space-y-3">
        <span className="inline-block rounded-full border border-cyan-500/30 bg-cyan-500/10 px-3 py-1 text-xs font-medium text-cyan-300">
          Monorepo Architecture Scaffold
        </span>
        <h1 className="text-3xl font-bold tracking-tight text-white sm:text-4xl">
          PulseSeat Flash-Sale Ticketing &amp; Seat Reservation
        </h1>
        <p className="max-w-2xl text-sm leading-relaxed text-slate-400">
          Clean Architecture monorepo shell backed by Nginx least-connections load balancing,
          Django 5.1 REST replicas, PostgreSQL 16 declarative partitioning, Redis 7 distributed
          locks, and Celery workers.
        </p>
      </section>

      <HealthStatusBadge />

      <section className="grid gap-4 sm:grid-cols-2">
        <Link
          href="/events"
          className="rounded-xl border border-slate-800 bg-slate-900/50 p-5 transition hover:border-cyan-500/50"
        >
          <p className="text-xs font-semibold uppercase tracking-wider text-cyan-400">
            (public) Route Group
          </p>
          <h2 className="mt-1 text-lg font-semibold text-white">Events &amp; Seat Maps</h2>
          <p className="mt-1 text-xs text-slate-400">
            Event catalog, interactive venue seat map, and reservation checkout shell.
          </p>
        </Link>

        <Link
          href="/orders"
          className="rounded-xl border border-slate-800 bg-slate-900/50 p-5 transition hover:border-indigo-500/50"
        >
          <p className="text-xs font-semibold uppercase tracking-wider text-indigo-400">
            (portal) Route Group
          </p>
          <h2 className="mt-1 text-lg font-semibold text-white">Wallet, Orders &amp; Admin</h2>
          <p className="mt-1 text-xs text-slate-400">
            Authentication, attendee ticket wallet/orders, and organizer administration portal.
          </p>
        </Link>
      </section>
    </div>
  );
}
