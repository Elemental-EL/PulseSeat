interface PortalZoneShellProps {
  readonly title: string;
  readonly description: string;
}

export function PortalZoneShell({ title, description }: PortalZoneShellProps) {
  return (
    <section className="rounded-xl border border-slate-800 bg-slate-900/60 p-6">
      <p className="text-xs font-semibold uppercase tracking-wider text-indigo-400">
        Auth, Wallet &amp; Admin Portal Zone (@andia)
      </p>
      <h1 className="mt-2 text-2xl font-bold text-slate-100">{title}</h1>
      <p className="mt-2 text-sm text-slate-400">{description}</p>
    </section>
  );
}
