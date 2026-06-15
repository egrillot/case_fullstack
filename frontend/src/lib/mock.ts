// Placeholder data for the skeleton UI. Will be replaced by real API calls.

import type { Conversation, CsvFile } from "../types";

export const mockConversations: Conversation[] = [
  {
    id: "1",
    title: "Revenue by region",
    created_at: "2026-06-14T10:00:00Z",
    updated_at: "2026-06-14T10:12:00Z",
  },
  {
    id: "2",
    title: "Churn analysis — telco",
    created_at: "2026-06-13T09:00:00Z",
    updated_at: "2026-06-13T09:30:00Z",
  },
  {
    id: "3",
    title: "Car price distribution",
    created_at: "2026-06-12T15:00:00Z",
    updated_at: "2026-06-12T15:20:00Z",
  },
];

export const mockCsvFiles: CsvFile[] = [
  {
    id: "a",
    filename: "sales.csv",
    s3_key: "uuid/sales.csv",
    size_bytes: 12_400,
    row_count: 200,
    column_count: 6,
    uploaded_at: "2026-06-14T08:00:00Z",
  },
  {
    id: "b",
    filename: "telcoClient.csv",
    s3_key: "uuid/telcoClient.csv",
    size_bytes: 977_000,
    row_count: 7043,
    column_count: 21,
    uploaded_at: "2026-06-13T18:30:00Z",
  },
];

export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export function formatDate(iso: string): string {
  return new Date(iso).toLocaleDateString(undefined, {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}
