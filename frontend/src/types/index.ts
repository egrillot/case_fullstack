// Mirrors the backend Pydantic schemas.

export interface Conversation {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
}

export type ArtifactKind =
  | "thinking"
  | "sql"
  | "query_result"
  | "figure"
  | "table";

export interface Artifact {
  id: string;
  kind: ArtifactKind;
  position: number;
  content: string | null;
  figure_json: string | null;
  csv_file_id: string | null;
  meta: Record<string, unknown> | null;
}

export interface Message {
  id: string;
  role: "user" | "assistant";
  content: string;
  created_at: string;
  artifacts?: Artifact[];
}

/** Structured events streamed from the agent run (mirrors the backend). */
export type ChatEvent =
  | { type: "reasoning"; delta: string }
  | { type: "text"; delta: string }
  | { type: "tool_call"; tool: string; args: Record<string, unknown> }
  | { type: "tool_result"; tool: string; summary: string }
  | {
      type: "artifact";
      kind: ArtifactKind;
      title: string;
      figure_json?: string;
    }
  | { type: "title"; value: string }
  | { type: "done" }
  | { type: "error"; message: string };

export interface CsvFile {
  id: string;
  filename: string;
  size_bytes: number;
  row_count: number | null;
  column_count: number | null;
  uploaded_at: string;
}

export interface Page<T> {
  items: T[];
  total: number;
  limit: number;
  offset: number;
}
