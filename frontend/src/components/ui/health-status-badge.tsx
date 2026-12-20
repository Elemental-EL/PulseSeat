"use client";

import { useQuery } from "@tanstack/react-query";
import { fetchHealthStatus } from "@/lib/api/client";

export function HealthStatusBadge() {
  const { data, isPending, isError, refetch, isFetching } = useQuery({
    queryKey: ["system", "health"],
    queryFn: ({ signal }) => fetchHealthStatus(signal),
  });

  return (
    <div className="rounded-lg border border-slate-800 bg-slate-900/80 p-4 text-sm">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2.5">
          <span
            className={`inline-block h-2.5 w-2.5 rounded-full ${
              isPending
                ? "bg-amber-400"
                : isError
                  ? "bg-rose-500"
                  : "bg-emerald-400"
            }`}
          />
          <span className="font-medium text-slate-200">
            API Gateway:{" "}
            {isPending
              ? "Probing..."
              : isError
                ? "Offline (start Docker stack to probe LB)"
                : `${data.status.toUpperCase()} · ${data.service}`}
          </span>
        </div>

        <button
          type="button"
          onClick={() => {
            void refetch();
          }}
          disabled={isFetching}
          className="rounded border border-slate-700 bg-slate-800 px-3 py-1 text-xs font-medium text-slate-200 transition hover:border-slate-500 disabled:opacity-50"
        >
          {isFetching ? "Refreshing..." : "Probe Replica"}
        </button>
      </div>

      {data ? (
        <p className="mt-2 font-mono text-xs text-slate-400">
          Served by replica instance: <strong className="text-emerald-300">{data.instance}</strong>{" "}
          at {data.timestamp}
        </p>
      ) : null}
    </div>
  );
}
