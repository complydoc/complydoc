import { cn } from "@/lib/utils";

export interface Share {
  label: string;
  /** Percent of the pages, as measured. */
  value: number;
  className: string;
}

/** A hundred cells, one for each percent of the pages, coloured by where they go. */
export function PageGrid({ shares }: { shares: Share[] }) {
  const cells = shares.flatMap((share) => Array.from({ length: Math.round(share.value) }, () => share.className));
  return (
    <div className="flex flex-col gap-8">
      <div aria-hidden="true" className="grid grid-cols-10 gap-1.5 sm:grid-cols-[repeat(20,minmax(0,1fr))]">
        {cells.map((fill, index) => (
          <span key={`${index}-${fill}`} className={cn("aspect-[3/4] rounded-[3px]", fill)} />
        ))}
      </div>
      <dl className="flex flex-col text-sm">
        {shares.map((share) => (
          <div key={share.label} className="flex items-center gap-3 border-t border-white/10 py-2">
            <dt className="flex flex-1 items-center gap-3">
              <span aria-hidden="true" className={cn("size-3 shrink-0 rounded-[2px]", share.className)} />
              {share.label}
            </dt>
            <dd className="tabular-nums">{share.value.toFixed(1)}%</dd>
          </div>
        ))}
      </dl>
    </div>
  );
}
