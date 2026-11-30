import {
  BookOpenTextIcon,
  FolderIcon,
  CodeIcon,
  DatabaseIcon,
  EyeIcon,
  FileArrowDownIcon,
  FileTextIcon,
  GaugeIcon,
  ScanIcon,
  ScissorsIcon,
  PaperPlaneTiltIcon,
  ShieldWarningIcon,
  MagicWandIcon,
  TreeStructureIcon,
  type Icon,
} from "@phosphor-icons/react";
import type { StepKind } from "@/report/traceView";

/**
 * How each kind of step is named and drawn: one colour each, on its icon and on its bar in
 * the waterfall, and nowhere else, so colour always means the kind of work.
 */
export const KIND: Record<StepKind, { label: string; icon: Icon; tone: string; bar: string }> = {
  load: { label: "Load", icon: FileArrowDownIcon, tone: "text-viz-blue", bar: "bg-viz-blue" },
  transform: { label: "Transform", icon: MagicWandIcon, tone: "text-viz-violet", bar: "bg-viz-violet" },
  split: { label: "Split", icon: ScissorsIcon, tone: "text-viz-amber", bar: "bg-viz-amber" },
  embed: { label: "Embed", icon: PaperPlaneTiltIcon, tone: "text-viz-mint", bar: "bg-viz-mint" },
  store: { label: "Store", icon: DatabaseIcon, tone: "text-viz-mint", bar: "bg-viz-mint" },
  custom: { label: "Your step", icon: CodeIcon, tone: "text-muted-foreground", bar: "bg-muted-foreground/60" },
  folder: { label: "Folder", icon: FolderIcon, tone: "text-muted-foreground", bar: "bg-muted-foreground/50" },
  document: { label: "Document", icon: FileTextIcon, tone: "text-viz-blue", bar: "bg-viz-blue" },
  read: { label: "Read", icon: BookOpenTextIcon, tone: "text-viz-indigo", bar: "bg-viz-indigo" },
  ocr: { label: "OCR", icon: ScanIcon, tone: "text-viz-violet", bar: "bg-viz-violet" },
  analyse: { label: "Analyse", icon: GaugeIcon, tone: "text-viz-amber", bar: "bg-viz-amber" },
  scan: { label: "Scan", icon: ShieldWarningIcon, tone: "text-viz-coral", bar: "bg-viz-coral" },
  verify: { label: "Vision", icon: EyeIcon, tone: "text-viz-mint", bar: "bg-viz-mint" },
  run: { label: "Run", icon: TreeStructureIcon, tone: "text-foreground", bar: "bg-muted-foreground/45" },
};
