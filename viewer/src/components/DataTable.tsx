import {
  flexRender,
  getCoreRowModel,
  getExpandedRowModel,
  getFilteredRowModel,
  getPaginationRowModel,
  getSortedRowModel,
  useReactTable,
  type ColumnDef,
  type ExpandedState,
  type RowData,
  type RowSelectionState,
} from "@tanstack/react-table";
import {
  ArrowDownIcon,
  ArrowsDownUpIcon,
  ArrowUpIcon,
  TrayIcon,
  FunnelSimpleIcon,
  MagnifyingGlassIcon,
  MagnifyingGlassMinusIcon,
  type Icon,
} from "@phosphor-icons/react";
import { EmptyState } from "@/components/EmptyState";
import { useMemo, useRef, useState, type ReactNode } from "react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Table, TableBody, TableCaption, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { ContextMenu, ContextMenuContent, ContextMenuTrigger } from "@/components/ui/context-menu";
import { Pager } from "@/components/table/Pager";
import { actionsColumn, selectColumn } from "@/components/table/columns";
import { SelectionBar } from "@/components/table/selection";
import { usePickKeys } from "@/hooks/usePickKeys";
import { useTableState } from "@/hooks/useTableState";
import { cn } from "@/lib/utils";

declare module "@tanstack/react-table" {
  // eslint-disable-next-line @typescript-eslint/no-unused-vars
  interface ColumnMeta<TData extends RowData, TValue> {
    /** Figures are right-aligned so their digits line up. */
    numeric?: boolean;
    /** A column no wider than its content, such as an icon, so the text columns take the room. */
    narrow?: boolean;
  }
}

// `any` is TanStack's own choice for a column's value type in a mixed list of columns.
// eslint-disable-next-line @typescript-eslint/no-explicit-any
export type Columns<T> = ColumnDef<T, any>[];

interface DataTableProps<T> {
  caption: string;
  columns: Columns<T>;
  rows: T[];
  rowKey: (row: T) => string;
  /** Let a reader sort by a column's header. Worth it on a long table; noise on a short one. */
  sortable?: boolean;
  /** A search box over the rows, with this placeholder. Matches any column's text. */
  search?: string;
  /** Rows per page. Without it every row shows. */
  pageSize?: number;
  /** A row's own rows, for a tree such as folders of documents. They open expanded. */
  subRows?: (row: T) => T[] | undefined;
  /** More controls on the search box's row, at its end, such as a filter. */
  toolbar?: ReactNode;
  /**
   * Where a click anywhere on the row goes, as a table of traces opens one. The row's own
   * links and buttons keep their clicks, and a keyboard reaches the row by its link.
   */
  rowHref?: (row: T) => string | undefined;
  /** Things to do with the table, such as exporting it, at the toolbar's end. */
  actions?: ReactNode;
  /** What a click anywhere on the row does, where it is not a place to go. */
  onRowClick?: (row: T) => void;
  /** The row open beside the table, marked as picked. */
  selected?: (row: T) => boolean;
  /** What a right-click on a row offers, as menu items; nothing for a row with none. */
  rowMenu?: (row: T) => ReactNode;
  /** Quick actions at a row's end, shown while the pointer is on the row. */
  rowActions?: (row: T) => ReactNode;
  /** Keep the sort and search in the address under this name, so they are there on coming back. */
  stateKey?: string;
  /**
   * Rows can be picked, by their box or with X over the row, and acted on together with
   * these actions, in a bar at the foot of the page. Escape lets them go.
   */
  bulkActions?: (rows: T[], clear: () => void) => ReactNode;
  /** What to say when there are no rows at all, rather than none that match. */
  empty?: { icon: Icon; title: string; description?: ReactNode };
}

const SORT_ICON = {
  asc: ArrowUpIcon,
  desc: ArrowDownIcon,
  none: ArrowsDownUpIcon,
};

/**
 * shadcn's data table: TanStack Table on the Table component, on a card.
 * When `sortable`, a column with an accessor sorts from its header. The caption is for screen
 * readers; the section heading shows it.
 */
export function DataTable<T>({
  caption,
  columns,
  rows,
  rowKey,
  sortable = false,
  search,
  pageSize,
  subRows,
  toolbar,
  rowHref,
  onRowClick,
  actions,
  selected,
  rowMenu,
  rowActions,
  stateKey,
  bulkActions,
  empty,
}: DataTableProps<T>) {
  const { sorting, setSorting, query, setQuery } = useTableState(stateKey);
  const [picked, setPicked] = useState<RowSelectionState>({});
  const hovered = useRef<string | null>(null);
  const selectable = bulkActions !== undefined;
  const shown = useMemo<Columns<T>>(() => {
    const all = selectable ? [selectColumn<T>(), ...columns] : columns;
    return rowActions ? [...all, actionsColumn(rowActions)] : all;
  }, [columns, selectable, rowActions]);
  const [pagination, setPagination] = useState({ pageIndex: 0, pageSize: pageSize ?? Number.MAX_SAFE_INTEGER });
  const [expanded, setExpanded] = useState<ExpandedState>(true);
  // eslint-disable-next-line react-hooks/incompatible-library
  const table = useReactTable({
    data: rows,
    columns: shown,
    getRowId: rowKey,
    getCoreRowModel: getCoreRowModel(),
    getSortedRowModel: getSortedRowModel(),
    getFilteredRowModel: getFilteredRowModel(),
    getPaginationRowModel: getPaginationRowModel(),
    getExpandedRowModel: getExpandedRowModel(),
    ...(subRows && { getSubRows: subRows }),
    onExpandedChange: setExpanded,
    // A search keeps the folders a match sits in, and shows it inside them.
    filterFromLeafRows: true,
    // Pages count the rows on screen, folders open or closed.
    paginateExpandedRows: true,
    onSortingChange: setSorting,
    onGlobalFilterChange: setQuery,
    onPaginationChange: setPagination,
    enableRowSelection: selectable,
    onRowSelectionChange: setPicked,
    globalFilterFn: "includesString",
    // A new search starts from the first page.
    autoResetPageIndex: true,
    enableSorting: sortable,
    state: { sorting, globalFilter: query, pagination, expanded: query ? true : expanded, rowSelection: picked },
  });
  const matching = table.getPrePaginationRowModel().rows.length;
  const first = pagination.pageIndex * pagination.pageSize;
  const paged = pageSize !== undefined && matching > pageSize;
  const chosen = table.getSelectedRowModel().flatRows.map((row) => row.original);
  const clear = () => setPicked({});

  usePickKeys(selectable, picked, setPicked, hovered);

  return (
    <div className="flex flex-col gap-3">
      {(search !== undefined || toolbar || actions) && (
        <div className="flex flex-wrap items-center justify-between gap-3">
          {search !== undefined && (
            <div className="relative w-full max-w-sm">
              <MagnifyingGlassIcon className="pointer-events-none absolute top-1/2 left-2.5 size-4 -translate-y-1/2 text-muted-foreground" />
              <Input
                type="search"
                value={query}
                onChange={(event) => setQuery(event.target.value)}
                placeholder={search}
                aria-label={search}
                className="pl-8"
              />
            </div>
          )}
          {toolbar}
          {actions && <div className="ml-auto flex items-center gap-2">{actions}</div>}
        </div>
      )}
      <Card
        className="group/table gap-0 overflow-hidden rounded-xl border bg-card"
        data-picking={chosen.length > 0 || undefined}
      >
        <Table>
          <TableCaption className="sr-only">{caption}</TableCaption>
          <TableHeader>
            {table.getHeaderGroups().map((group) => (
              <TableRow key={group.id}>
                {group.headers.map((header) => {
                  const numeric = header.column.columnDef.meta?.numeric;
                  const narrow = header.column.columnDef.meta?.narrow;
                  const label = flexRender(header.column.columnDef.header, header.getContext());
                  const Icon = SORT_ICON[header.column.getIsSorted() || "none"];
                  return (
                    <TableHead
                      key={header.id}
                      className={cn(
                        "first:pl-4 last:pr-4",
                        numeric && "text-right",
                        narrow && "w-px whitespace-nowrap",
                      )}
                    >
                      {header.column.getCanSort() ? (
                        <Button
                          variant="ghost"
                          size="sm"
                          className={cn("caps -mx-2.5 h-7 hover:text-foreground", numeric && "flex-row-reverse")}
                          onClick={header.column.getToggleSortingHandler()}
                        >
                          {label}
                          <Icon
                            data-icon={numeric ? "inline-start" : "inline-end"}
                            className={cn(
                              "transition-opacity",
                              header.column.getIsSorted()
                                ? "text-muted-foreground"
                                : "text-faint opacity-0 group-hover/button:opacity-100 group-focus-visible/button:opacity-100",
                            )}
                          />
                        </Button>
                      ) : (
                        label
                      )}
                    </TableHead>
                  );
                })}
              </TableRow>
            ))}
          </TableHeader>
          <TableBody>
            {table.getRowModel().rows.map((row) => {
              const tableRow = (
                <TableRow
                  key={row.id}
                  data-state={selected?.(row.original) ? "selected" : undefined}
                  aria-selected={selected ? selected(row.original) : undefined}
                  className={cn("group/row", (onRowClick || rowHref?.(row.original)) && "cursor-pointer")}
                  onMouseEnter={() => (hovered.current = row.id)}
                  onMouseLeave={() => (hovered.current = null)}
                  onClick={(event) => {
                    const href = rowHref?.(row.original);
                    const target = event.target as HTMLElement;
                    if ((!href && !onRowClick) || target.closest("a, button, input, [role=menuitem]")) return;
                    if (window.getSelection()?.toString()) return;
                    if (onRowClick) onRowClick(row.original);
                    else if (href) window.location.hash = href.replace(/^#/, "");
                  }}
                >
                  {row.getVisibleCells().map((cell) => (
                    <TableCell
                      key={cell.id}
                      className={cn(
                        "first:pl-4 last:pr-4",
                        cell.column.columnDef.meta?.numeric && "figure text-right text-[0.8125rem]",
                        cell.column.columnDef.meta?.narrow && "w-px whitespace-nowrap",
                      )}
                    >
                      {flexRender(cell.column.columnDef.cell, cell.getContext())}
                    </TableCell>
                  ))}
                </TableRow>
              );
              const menu = rowMenu?.(row.original);
              return menu ? (
                <ContextMenu key={row.id}>
                  <ContextMenuTrigger asChild>{tableRow}</ContextMenuTrigger>
                  <ContextMenuContent>{menu}</ContextMenuContent>
                </ContextMenu>
              ) : (
                tableRow
              );
            })}
            {matching === 0 && (
              <TableRow className="hover:bg-transparent">
                <TableCell colSpan={shown.length} className="p-0 whitespace-normal">
                  {rows.length === 0 ? (
                    <EmptyState
                      icon={empty?.icon ?? TrayIcon}
                      title={empty?.title ?? "Nothing here yet"}
                      description={empty?.description}
                    />
                  ) : query ? (
                    <EmptyState
                      icon={MagnifyingGlassMinusIcon}
                      title={`Nothing matches “${query}”`}
                      description="Try fewer words, or part of a file name."
                    />
                  ) : (
                    <EmptyState
                      icon={FunnelSimpleIcon}
                      title="Nothing in this view"
                      description="Clear the filter to see every row."
                    />
                  )}
                </TableCell>
              </TableRow>
            )}
          </TableBody>
        </Table>
      </Card>
      {paged && (
        <Pager
          label={`${caption} pages`}
          first={first}
          size={pagination.pageSize}
          matching={matching}
          page={pagination.pageIndex + 1}
          pages={table.getPageCount()}
          onPrevious={table.getCanPreviousPage() ? () => table.previousPage() : null}
          onNext={table.getCanNextPage() ? () => table.nextPage() : null}
        />
      )}
      {bulkActions && chosen.length > 0 && (
        <SelectionBar count={chosen.length} onClear={clear}>
          {bulkActions(chosen, clear)}
        </SelectionBar>
      )}
    </div>
  );
}
