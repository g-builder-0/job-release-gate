import { useRef, type KeyboardEvent, type ReactNode } from "react";

export type Column<T> = {
  header: string;
  cell: (row: T) => ReactNode;
  numeric?: boolean;
};

/**
 * A table whose rows can be reached with the keyboard: Tab enters the table, the arrow keys,
 * Home and End move between rows, and Enter opens the row when it can be opened.
 */
export function DataTable<T>({
  caption,
  columns,
  rows,
  rowKey,
  onOpen,
  empty,
  className = "",
  rowClass,
}: {
  caption: string;
  columns: Column<T>[];
  rows: T[];
  rowKey: (row: T) => string;
  onOpen?: (row: T) => void;
  empty: ReactNode;
  className?: string;
  rowClass?: (row: T) => string | undefined;
}) {
  const body = useRef<HTMLTableSectionElement>(null);

  if (rows.length === 0) return <p className="empty">{empty}</p>;

  const move = (event: KeyboardEvent<HTMLTableRowElement>, index: number) => {
    const all = Array.from(body.current?.rows ?? []);
    const target = {
      ArrowDown: Math.min(index + 1, all.length - 1),
      ArrowUp: Math.max(index - 1, 0),
      Home: 0,
      End: all.length - 1,
    }[event.key];
    if (target !== undefined) {
      event.preventDefault();
      all[target]?.focus();
    } else if (event.key === "Enter" && onOpen && event.target === event.currentTarget) {
      event.preventDefault();
      onOpen(rows[index] as T);
    }
  };

  return (
    <table className={`data-table ${className}`}>
      <caption>{caption}</caption>
      <thead>
        <tr>
          {columns.map((column) => (
            <th key={column.header} scope="col" className={column.numeric ? "numeric" : undefined}>
              {column.header}
            </th>
          ))}
        </tr>
      </thead>
      <tbody ref={body}>
        {rows.map((row, index) => (
          <tr
            key={rowKey(row)}
            tabIndex={index === 0 ? 0 : -1}
            className={[onOpen && "openable", rowClass?.(row)].filter(Boolean).join(" ") || undefined}
            onKeyDown={(event) => move(event, index)}
            onClick={onOpen ? () => onOpen(row) : undefined}
          >
            {columns.map((column) => (
              <td key={column.header} className={column.numeric ? "numeric" : undefined}>
                {column.cell(row)}
              </td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  );
}
