import {
  CaretUpDownIcon,
  CheckIcon,
  ClockCounterClockwiseIcon,
  FileArrowUpIcon,
  FolderIcon,
  FolderPlusIcon,
  SquaresFourIcon,
  TreeStructureIcon,
  XIcon,
} from "@phosphor-icons/react";
import { useRef, useState } from "react";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuGroup,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { SidebarMenu, SidebarMenuButton, SidebarMenuItem } from "@/components/ui/sidebar";
import { UploadDialog } from "@/features/upload/AuditDocuments";
import type { Uploader } from "@/hooks/useUpload";
import { type Collection, isPipeline, leadRun, runKind, runLabel } from "@/report/collections";
import { plural } from "@/report/format";

export interface Selection {
  /** The folder on screen, or null for the overview of every folder. */
  collection: string | null;
  /** The run of that folder on screen. */
  run: string | null;
}

interface CollectionSwitcherProps {
  collections: Collection[];
  selection: Selection;
  onSelect: (selection: Selection) => void;
  onAdd: (files: File[]) => void;
  onCloseAll: () => void;
  /** Documents sent to `complydoc ui` to audit, when it takes them. */
  upload?: Uploader | undefined;
}

/** Which folder is on screen, which run of it, and the way to open more. */
export function CollectionSwitcher({
  collections,
  selection,
  onSelect,
  onAdd,
  onCloseAll,
  upload,
}: CollectionSwitcherProps) {
  const input = useRef<HTMLInputElement>(null);
  const [uploading, setUploading] = useState(false);
  const current = collections.find((c) => c.id === selection.collection) ?? null;
  const run = current?.runs.find((r) => r.id === selection.run) ?? (current && leadRun(current));
  const folders = collections.filter((c) => !isPipeline(c));
  const pipelines = collections.filter(isPipeline);
  // A pipeline reads documents a folder may also hold, so only folders are counted.
  const documents = folders.reduce((sum, c) => sum + (leadRun(c)?.report.documents.length ?? 0), 0);
  const summary = [
    folders.length > 0 && `${plural(folders.length, "folder")} · ${plural(documents, "document")}`,
    pipelines.length > 0 && plural(pipelines.length, "pipeline"),
  ].filter(Boolean);

  return (
    <SidebarMenu>
      <SidebarMenuItem>
        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <SidebarMenuButton size="lg" tooltip={current?.name ?? "All folders"} aria-label="Switch folder">
              {/* Tinted, so that folded to an icon it reads as which folder is open, not as a page that is. */}
              <span className="flex size-8 shrink-0 items-center justify-center rounded-md bg-primary-soft text-foreground ring-1 ring-viz-iris ring-inset">
                {!current ? (
                  <SquaresFourIcon weight="duotone" className="size-4" />
                ) : current.id.startsWith("pipeline:") ? (
                  <TreeStructureIcon weight="duotone" className="size-4" />
                ) : (
                  <FolderIcon weight="duotone" className="size-4" />
                )}
              </span>
              <span className="grid min-w-0 flex-1 text-left leading-tight">
                <span className="truncate font-medium">{current?.name ?? "All folders"}</span>
                <span className="truncate text-xs text-muted-foreground">
                  {current && run ? `${runKind(run.report)} · ${runLabel(run.report)}` : summary.join(" · ")}
                </span>
              </span>
              <CaretUpDownIcon className="ml-auto size-4 text-muted-foreground" />
            </SidebarMenuButton>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="start" className="w-72">
            {collections.length > 1 && (
              <DropdownMenuItem onSelect={() => onSelect({ collection: null, run: null })}>
                <SquaresFourIcon />
                All folders
                {!current && <CheckIcon className="ml-auto" />}
              </DropdownMenuItem>
            )}
            {[
              { label: "Folders", group: folders, Icon: FolderIcon },
              { label: "Pipelines", group: pipelines, Icon: TreeStructureIcon },
            ].map(({ label, group, Icon }) =>
              group.length === 0 ? null : (
                <DropdownMenuGroup key={label}>
                  <DropdownMenuLabel className="text-xs text-muted-foreground">{label}</DropdownMenuLabel>
                  {group.map((collection) => (
                    <DropdownMenuItem
                      key={collection.id}
                      onSelect={() =>
                        onSelect({
                          collection: collection.id,
                          run: leadRun(collection)?.id ?? null,
                        })
                      }
                      title={collection.id}
                    >
                      <Icon />
                      <span className="truncate">{collection.name}</span>
                      {collection.runs.length > 1 && (
                        <span className="text-xs text-muted-foreground">{plural(collection.runs.length, "run")}</span>
                      )}
                      {collection.id === current?.id && <CheckIcon className="ml-auto" />}
                    </DropdownMenuItem>
                  ))}
                </DropdownMenuGroup>
              ),
            )}
            {current && current.runs.length > 1 && (
              <>
                <DropdownMenuSeparator />
                <DropdownMenuLabel className="text-xs text-muted-foreground">Runs of {current.name}</DropdownMenuLabel>
                <DropdownMenuGroup>
                  {current.runs.map((item, index) => (
                    <DropdownMenuItem key={item.id} onSelect={() => onSelect({ collection: current.id, run: item.id })}>
                      <ClockCounterClockwiseIcon />
                      <span className="grid min-w-0 leading-tight">
                        <span className="truncate">{runKind(item.report)}</span>
                        <span className="truncate text-xs text-muted-foreground">
                          {runLabel(item.report)}
                          {item.report.documents.length > 0 && ` · ${plural(item.report.documents.length, "document")}`}
                          {index === 0 && " · latest"}
                        </span>
                      </span>
                      {item.id === run?.id && <CheckIcon className="ml-auto" />}
                    </DropdownMenuItem>
                  ))}
                </DropdownMenuGroup>
              </>
            )}
            <DropdownMenuSeparator />
            {upload && (
              <DropdownMenuItem
                onSelect={() => {
                  if (upload.state.phase === "done" || upload.state.phase === "failed") upload.reset();
                  setUploading(true);
                }}
              >
                <FileArrowUpIcon />
                Add documents…
              </DropdownMenuItem>
            )}
            <DropdownMenuItem onSelect={() => input.current?.click()}>
              <FolderPlusIcon />
              Add reports…
            </DropdownMenuItem>
            <DropdownMenuItem onSelect={onCloseAll}>
              <XIcon />
              Close all
            </DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
        <input
          ref={input}
          type="file"
          multiple
          accept="application/json,.json"
          aria-label="Add report files"
          className="sr-only"
          onChange={(event) => {
            const files = [...(event.target.files ?? [])];
            if (files.length) onAdd(files);
            event.target.value = "";
          }}
        />
      </SidebarMenuItem>
      {upload && <UploadDialog upload={upload} open={uploading} onOpenChange={setUploading} />}
    </SidebarMenu>
  );
}
