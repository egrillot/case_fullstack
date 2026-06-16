// Typed client for the backend API. All paths go through Vite's /api proxy.

import type { Conversation, CsvFile, Message, Page } from "../types";

const BASE = "/api";

async function getJson<T>(path: string): Promise<T> {
  const res = await fetch(`${BASE}${path}`);
  if (!res.ok) {
    throw new Error(`GET ${path} failed: ${res.status}`);
  }
  return res.json() as Promise<T>;
}

export interface PageParams {
  limit?: number;
  offset?: number;
}

function pageQuery({ limit, offset }: PageParams): string {
  const q = new URLSearchParams();
  if (limit != null) q.set("limit", String(limit));
  if (offset != null) q.set("offset", String(offset));
  const s = q.toString();
  return s ? `?${s}` : "";
}

export function listConversations(
  params: PageParams = {},
): Promise<Page<Conversation>> {
  return getJson(`/conversations${pageQuery(params)}`);
}

export function listMessages(
  conversationId: string,
  params: PageParams = {},
): Promise<Page<Message>> {
  return getJson(`/conversations/${conversationId}/messages${pageQuery(params)}`);
}

export function listCsvFiles(params: PageParams = {}): Promise<Page<CsvFile>> {
  return getJson(`/csv${pageQuery(params)}`);
}

export async function createConversation(): Promise<Conversation> {
  const res = await fetch(`${BASE}/conversations`, { method: "POST" });
  if (!res.ok) throw new Error(`POST /conversations failed: ${res.status}`);
  return res.json();
}

/**
 * Upload one or more CSVs with progress reporting. The backend always returns
 * a list, so this resolves to a CsvFile[] even for a single file.
 *
 * Uses XMLHttpRequest (not fetch) because only XHR exposes upload progress
 * events, which the UI needs to drive a progress bar. `onProgress` receives a
 * 0–1 fraction for the whole batch.
 */
export function uploadCsvFiles(
  files: File[],
  onProgress?: (fraction: number) => void,
): Promise<CsvFile[]> {
  return new Promise((resolve, reject) => {
    const form = new FormData();
    for (const file of files) form.append("files", file);

    const xhr = new XMLHttpRequest();
    xhr.open("POST", `${BASE}/csv`);

    xhr.upload.onprogress = (e) => {
      if (onProgress && e.lengthComputable) {
        onProgress(e.loaded / e.total);
      }
    };

    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300) {
        onProgress?.(1);
        try {
          resolve(JSON.parse(xhr.responseText) as CsvFile[]);
        } catch {
          reject(new Error("Invalid JSON in upload response"));
        }
      } else {
        // Surface the backend's detail message when present.
        let detail = `Upload failed: ${xhr.status}`;
        try {
          const body = JSON.parse(xhr.responseText);
          if (body?.detail) detail = body.detail;
        } catch {
          /* keep default */
        }
        reject(new Error(detail));
      }
    };

    xhr.onerror = () => reject(new Error("Network error during upload"));
    xhr.send(form);
  });
}
