import React, { useState } from "react";
import { ArrowDown, ArrowUp, ArrowUpDown } from "lucide-react";

export interface Column<T> {
  key: string;
  header: string;
  render?: (row: T) => React.ReactNode;
  sortable?: boolean;
  align?: "left" | "center" | "right";
  width?: string;
}

interface DataTableProps<T> {
  data: T[];
  columns: Column<T>[];
  keyExtractor: (row: T, index: number) => string | number;
  pageSize?: number;
  emptyMessage?: string;
  caption?: string;
  onRowClick?: (row: T) => void;
  selectedRowKey?: string | number | null;
}

export function DataTable<T>({
  data,
  columns,
  keyExtractor,
  pageSize = 10,
  emptyMessage = "No records to display",
  caption,
  onRowClick,
  selectedRowKey,
}: DataTableProps<T>) {
  const [sortKey, setSortKey] = useState<string | null>(null);
  const [sortOrder, setSortOrder] = useState<"asc" | "desc">("asc");
  const [currentPage, setCurrentPage] = useState(1);

  const handleSort = (key: string) => {
    if (sortKey === key) {
      if (sortOrder === "asc") {
        setSortOrder("desc");
      } else {
        setSortKey(null);
      }
    } else {
      setSortKey(key);
      setSortOrder("asc");
    }
  };

  const sortedData = React.useMemo(() => {
    if (!sortKey) return data;
    return [...data].sort((a, b) => {
      const recA = a as Record<string, unknown>;
      const recB = b as Record<string, unknown>;
      const valA = recA[sortKey];
      const valB = recB[sortKey];

      if (valA === valB) return 0;
      if (valA === null || valA === undefined) return 1;
      if (valB === null || valB === undefined) return -1;

      if (typeof valA === "number" && typeof valB === "number") {
        return sortOrder === "asc" ? valA - valB : valB - valA;
      }

      const strA = String(valA).toLowerCase();
      const strB = String(valB).toLowerCase();
      return sortOrder === "asc" ? strA.localeCompare(strB) : strB.localeCompare(strA);
    });
  }, [data, sortKey, sortOrder]);

  const totalPages = Math.ceil(sortedData.length / pageSize) || 1;
  const paginatedData = sortedData.slice(
    (currentPage - 1) * pageSize,
    currentPage * pageSize
  );

  return (
    <div className="w-full overflow-hidden rounded-sm border border-outline bg-surface-container-low">
      <div className="overflow-x-auto">
        <table className="w-full text-left border-collapse font-label text-label-sm">
          {caption && <caption className="sr-only">{caption}</caption>}
          <thead className="bg-surface-container border-b border-outline text-on-surface-variant uppercase text-label-sm">
            <tr>
              {columns.map((col) => {
                const isSorted = sortKey === col.key;
                const alignClass =
                  col.align === "right"
                    ? "text-right"
                    : col.align === "center"
                    ? "text-center"
                    : "text-left";

                return (
                  <th
                    key={col.key}
                    scope="col"
                    style={{ width: col.width }}
                    className={`px-gutter-md py-gutter-sm font-semibold text-on-surface-variant ${alignClass}`}
                    aria-sort={
                      isSorted
                        ? sortOrder === "asc"
                          ? "ascending"
                          : "descending"
                        : undefined
                    }
                  >
                    {col.sortable ? (
                      <button
                        type="button"
                        onClick={() => handleSort(col.key)}
                        className="inline-flex items-center gap-gutter-xs hover:text-on-surface focus:outline-none focus:text-primary transition-colors uppercase tracking-wider"
                      >
                        <span>{col.header}</span>
                        {isSorted ? (
                          sortOrder === "asc" ? (
                            <ArrowUp className="h-3.5 w-3.5 text-primary" aria-label="Sorted ascending" />
                          ) : (
                            <ArrowDown className="h-3.5 w-3.5 text-primary" aria-label="Sorted descending" />
                          )
                        ) : (
                          <ArrowUpDown className="h-3 w-3 opacity-40" aria-label="Click to sort" />
                        )}
                      </button>
                    ) : (
                      <span className="uppercase tracking-wider">{col.header}</span>
                    )}
                  </th>
                );
              })}
            </tr>
          </thead>
          <tbody className="divide-y divide-outline-variant font-label text-label-sm">
            {paginatedData.length === 0 ? (
              <tr>
                <td
                  colSpan={columns.length}
                  className="px-gutter-md py-gutter-xl text-center text-on-surface-variant"
                >
                  {emptyMessage}
                </td>
              </tr>
            ) : (
              paginatedData.map((row, index) => {
                const key = keyExtractor(row, index);
                const isSelected = selectedRowKey != null && selectedRowKey === key;
                return (
                  <tr
                    key={key}
                    onClick={onRowClick ? () => onRowClick(row) : undefined}
                    aria-selected={isSelected}
                    className={`transition-colors duration-state-change ${
                      isSelected
                        ? "bg-primary-container/20 text-on-surface"
                        : "hover:bg-surface-container text-on-surface"
                    } ${onRowClick ? "cursor-pointer" : ""}`}
                  >
                    {columns.map((col) => {
                      const alignClass =
                        col.align === "right"
                          ? "text-right"
                          : col.align === "center"
                          ? "text-center"
                          : "text-left";
                      return (
                        <td
                          key={col.key}
                          className={`px-gutter-md py-gutter-sm ${alignClass}`}
                        >
                          {col.render
                            ? col.render(row)
                            : String((row as Record<string, unknown>)[col.key] ?? "—")}
                        </td>
                      );
                    })}
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>

      {/* Pagination Controls */}
      {totalPages > 1 && (
        <div className="flex items-center justify-between border-t border-outline bg-surface-container px-gutter-md py-gutter-sm font-label text-label-sm text-on-surface-variant">
          <div>
            Showing{" "}
            <span className="text-on-surface tabular-nums">
              {Math.min((currentPage - 1) * pageSize + 1, sortedData.length)}
            </span>{" "}
            to{" "}
            <span className="text-on-surface tabular-nums">
              {Math.min(currentPage * pageSize, sortedData.length)}
            </span>{" "}
            of <span className="text-on-surface tabular-nums">{sortedData.length}</span> entries
          </div>
          <div className="flex items-center gap-gutter-sm">
            <button
              type="button"
              onClick={() => setCurrentPage((p) => Math.max(1, p - 1))}
              disabled={currentPage === 1}
              className="px-gutter-sm py-gutter-xs rounded-xs border border-outline bg-surface-dim text-on-surface hover:border-primary disabled:opacity-40 disabled:hover:border-outline focus:outline-none focus:ring-1 focus:ring-primary"
            >
              $ prev
            </button>
            <span className="tabular-nums">
              Page {currentPage} of {totalPages}
            </span>
            <button
              type="button"
              onClick={() => setCurrentPage((p) => Math.min(totalPages, p + 1))}
              disabled={currentPage === totalPages}
              className="px-gutter-sm py-gutter-xs rounded-xs border border-outline bg-surface-dim text-on-surface hover:border-primary disabled:opacity-40 disabled:hover:border-outline focus:outline-none focus:ring-1 focus:ring-primary"
            >
              $ next
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
