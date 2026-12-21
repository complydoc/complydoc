import { createColumnHelper } from "@tanstack/react-table";
import { CheckCircleIcon, XCircleIcon, WarningIcon } from "@phosphor-icons/react";
import { DataTable, type Columns } from "@/components/DataTable";
import { cn } from "@/lib/utils";
import { runKind, type Loaded } from "@/report/collections";
import { formatCount, formatSeconds, formatUsd, plural } from "@/report/format";
import { contextDetail, contextLabel, contextUrl } from "@/report/runContext";
import { traceTotals } from "@/report/traceTree";
import type { Trace } from "@/report/traceTypes";
import { stepsOf } from "@/report/traceView";
import type { Report } from "@/report/types";
import { formatStarted } from "./started";

/** A run of the folder or pipeline, with its trace where it has one. */
export interface TracedRun {
  run: Loaded;
  trace: Trace | null;
}

interface Row {
  id: string;
  error: string | null;
  started: string;
  kind: string;
  steps: string;
  seconds: number | null;
  warnings: number;
  tokens: number | null;
  usd: number | null;
  hosts: string;
  sent: number | null;
  /** The branch and commit the run came from, with the rest for a tooltip and the CI run's page. */
  from: string;
  fromDetail: string;
  fromUrl: string | null;
}

/** What a run without a pipeline's trace holds, in a few words. */
function holdings(report: Report): string {
  if (report.chunks?.length && report.documents.length === 0) return plural(report.chunks.length, "splitter");
  if (report.loader_comparison) return plural(report.loader_comparison.loaders.length, "loader");
  return plural(report.documents.length, "document");
}

function rowOf({ run, trace }: TracedRun): Row {
  const { report } = run;
  const pipeline = trace !== null && trace.kind !== "audit";
  const totals = trace ? traceTotals(trace) : null;
  return {
    id: run.id,
    error: trace?.error ?? null,
    started: report.run.started_at,
    kind: runKind(report),
    steps: pipeline ? plural(stepsOf(trace).length, "step") : holdings(report),
    seconds: totals?.seconds ?? report.run.duration_seconds ?? null,
    warnings: trace?.stages.reduce((sum, s) => sum + (s.warnings?.length ?? 0), 0) ?? 0,
    tokens: totals?.tokensEmbedded ?? null,
    usd: totals?.usd ?? null,
    hosts: totals?.hosts.join(", ") ?? "",
    sent: totals && totals.hosts.length > 0 ? totals.identifiersSent : null,
    from: contextLabel(report.run.context),
    fromDetail: contextDetail(report.run.context),
    fromUrl: contextUrl(report.run.context),
  };
}

const column = createColumnHelper<Row>();

/** The columns worth a place: a figure no run has is left out. */
function columnsFor(rows: Row[]): Columns<Row> {
  const any = (has: (row: Row) => boolean) => rows.some(has);
  return [
    column.accessor("error", {
      header: () => <span className="sr-only">Status</span>,
      cell: (c) =>
        c.getValue() ? (
          <XCircleIcon className="size-4 text-destructive" aria-label={`Raised ${c.getValue()}`} />
        ) : (
          <CheckCircleIcon className="size-4 text-success" aria-label="Finished" />
        ),
      meta: { narrow: true },
    }),
    column.accessor("started", {
      header: "Started",
      cell: (c) => <span className="tabular-nums">{formatStarted(c.getValue())}</span>,
    }),
    ...(new Set(rows.map((r) => r.kind)).size > 1
      ? [column.accessor("kind", { header: "Run", cell: (c) => <span className="font-medium">{c.getValue()}</span> })]
      : []),
    ...(any((r) => r.from !== "")
      ? [
          column.accessor("from", {
            header: "Commit",
            cell: (c) => {
              const { from, fromDetail, fromUrl } = c.row.original;
              if (!from) return <span className="text-muted-foreground">—</span>;
              return fromUrl ? (
                <a
                  href={fromUrl}
                  target="_blank"
                  rel="noreferrer"
                  title={fromDetail || undefined}
                  className="font-mono text-xs underline-offset-4 hover:underline"
                  onClick={(event) => event.stopPropagation()}
                >
                  {from}
                </a>
              ) : (
                <span className="font-mono text-xs" title={fromDetail || undefined}>
                  {from}
                </span>
              );
            },
          }),
        ]
      : []),
    column.accessor("steps", {
      header: "Steps",
      cell: (c) => <span className="text-muted-foreground">{c.getValue()}</span>,
    }),
    column.accessor("seconds", {
      header: "Duration",
      cell: (c) => (c.getValue() === null ? "—" : formatSeconds(c.getValue() as number)),
      meta: { numeric: true },
    }),
    ...(any((r) => r.warnings > 0)
      ? [
          column.accessor("warnings", {
            header: "Warnings",
            cell: (c) =>
              c.getValue() > 0 ? (
                <span className="inline-flex items-center gap-1">
                  <WarningIcon className="size-3.5 text-muted-foreground" />
                  {formatCount(c.getValue())}
                </span>
              ) : (
                <span className="text-muted-foreground">0</span>
              ),
            meta: { numeric: true },
          }),
        ]
      : []),
    ...(any((r) => r.tokens !== null)
      ? [
          column.accessor("tokens", {
            header: "Tokens",
            cell: (c) => (c.getValue() === null ? "—" : formatCount(c.getValue() as number)),
            meta: { numeric: true },
          }),
        ]
      : []),
    ...(any((r) => r.usd !== null)
      ? [
          column.accessor("usd", {
            header: "Cost",
            cell: (c) => (c.getValue() === null ? "—" : formatUsd(c.getValue() as number)),
            meta: { numeric: true },
          }),
        ]
      : []),
    ...(any((r) => r.hosts !== "")
      ? [
          column.accessor("hosts", {
            header: "Sent to",
            cell: (c) => <span className="font-mono text-xs">{c.getValue() || "—"}</span>,
          }),
          column.accessor("sent", {
            header: "Identifiers sent",
            cell: (c) => {
              const sent = c.getValue();
              if (sent === null) return "—";
              return <span className={cn(sent > 0 ? "text-destructive" : "text-success")}>{formatCount(sent)}</span>;
            },
            meta: { numeric: true },
          }),
        ]
      : []),
  ];
}

/** Every run of the folder or pipeline, newest first; a click opens one. */
export function TracesTable({
  runs,
  open,
  onOpen,
}: {
  runs: TracedRun[];
  /** The run whose trace is open, if one is. */
  open: string | null;
  onOpen: (id: string) => void;
}) {
  const rows = runs.map(rowOf);
  return (
    <DataTable
      caption="Runs"
      columns={columnsFor(rows)}
      rows={rows}
      rowKey={(row) => row.id}
      sortable={rows.length > 5}
      pageSize={50}
      onRowClick={(row) => onOpen(row.id)}
      selected={(row) => row.id === open}
      stateKey="runs"
    />
  );
}
