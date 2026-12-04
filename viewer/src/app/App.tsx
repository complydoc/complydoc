import { lazy, Suspense, useCallback, useMemo, useState } from "react";
import type { Selection } from "@/components/CollectionSwitcher";
import { TooltipProvider } from "@/components/ui/tooltip";
import { OpenReport } from "@/features/open/OpenReport";
import { Toaster } from "@/components/Toaster";
import { LocalLoading } from "@/features/open/LocalLoading";
import { SAMPLES } from "@/features/open/samples";
import { useLocalReports } from "@/hooks/useLocalReports";
import { takesUploads, useUpload } from "@/hooks/useUpload";
import { toast } from "@/lib/toast";
import { embeddedReports, useReports } from "@/hooks/useReports";
import { useTheme } from "@/hooks/useTheme";
import { collectionsOf, leadRun } from "@/report/collections";
import { fileName } from "@/report/format";
// The report screens are fetched once a report is open: the screen for opening one does not wait for them.
const ReportView = lazy(() => import("./ReportView").then((m) => ({ default: m.ReportView })));

/** Shows the open reports, or the way to open some. */
export function App() {
  const { dark, toggle } = useTheme();
  const { state, addTexts, addFiles, closeAll } = useReports(embeddedReports);
  const local = useLocalReports(addTexts);
  const collections = useMemo(() => collectionsOf(state.loaded), [state.loaded]);
  const [chosen, setChosen] = useState<Selection | null>(null);
  // The report an upload wrote, opened once it is read.
  const [uploaded, setUploaded] = useState<string | null>(null);
  const upload = useUpload(
    useCallback(
      (report: { name: string; text: string; source: string }) => {
        addTexts([report]);
        setUploaded(report.name);
        setChosen(null);
        toast(`Audited ${fileName(report.name).replace(/\.json$/, "")}`);
      },
      [addTexts],
    ),
  );
  const uploader = takesUploads() ? upload : undefined;

  // `?run=` in the address names a report file to open on, as a link to one run does.
  const asked = (() => {
    const name = uploaded ?? new URLSearchParams(window.location.search).get("run");
    if (!name) return null;
    for (const collection of collections) {
      const run = collection.runs.find((r) => r.name === name || r.name.endsWith(`/${name}`));
      if (run) return { collection: collection.id, run: run.id };
    }
    return null;
  })();

  // One folder open goes straight to it; several open on the overview, until one is chosen.
  const selection: Selection =
    chosen && (chosen.collection === null || collections.some((c) => c.id === chosen.collection))
      ? chosen
      : asked
        ? asked
        : collections.length === 1
          ? {
              collection: collections[0]?.id ?? null,
              run: collections[0] ? (leadRun(collections[0])?.id ?? null) : null,
            }
          : { collection: null, run: null };

  const openSamples = useCallback(
    async (ids: string[]) => {
      const samples = SAMPLES.filter((s) => ids.includes(s.id));
      addTexts(await Promise.all(samples.map(async (s) => ({ name: `sample: ${s.label}`, text: await s.load() }))));
    },
    [addTexts],
  );

  const close = useCallback(() => {
    setChosen(null);
    closeAll();
  }, [closeAll]);

  return (
    <TooltipProvider>
      {local.status === "loading" && state.loaded.length === 0 ? (
        <LocalLoading sources={local.sources} />
      ) : state.loaded.length > 0 ? (
        <Suspense fallback={null}>
          <ReportView
            collections={collections}
            selection={selection}
            onSelect={setChosen}
            onAdd={(files) => void addFiles(files)}
            onCloseAll={close}
            upload={uploader}
            dark={dark}
            onToggleTheme={toggle}
          />
        </Suspense>
      ) : (
        <OpenReport
          dark={dark}
          onToggleTheme={toggle}
          onFiles={(files) => void addFiles(files)}
          onSamples={(ids) => void openSamples(ids)}
          error={[local.error, ...state.errors].filter(Boolean).join(" ") || undefined}
          local={local}
          upload={uploader}
        />
      )}
      <Toaster />
    </TooltipProvider>
  );
}
