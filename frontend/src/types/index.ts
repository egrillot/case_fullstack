// Mirrors the backend Pydantic schemas.

export interface Conversation {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
}

export interface Message {
  id: string;
  role: "user" | "assistant";
  content: string;
  created_at: string;
}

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
