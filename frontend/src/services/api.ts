// Typed client for the backend API. All paths go through Vite's /api proxy.

import type { ChatEvent, Conversation, CsvFile, Message, Page } from "../types";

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

/** URL to download a generated table artifact as a CSV file. */
export function artifactDownloadUrl(artifactId: string): string {
  return `${BASE}/artifacts/${artifactId}/download`;
}

/**
 * Send a message and consume the agent's reply as a stream of structured
 * events. Uses fetch + a ReadableStream reader (not EventSource, which can't
 * POST) and parses the SSE `event:`/`data:` frames.
 *
 * `onEvent` is called for every event as it arrives. The promise resolves when
 * the stream ends (a `done` event or the connection closing). Pass an
 * AbortSignal to cancel an in-flight run.
 */
export async function streamMessage(
  conversationId: string,
  message: string,
  onEvent: (event: ChatEvent) => void,
  signal?: AbortSignal,
): Promise<void> {
  const res = await fetch(
    `${BASE}/conversations/${conversationId}/messages`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message }),
      signal,
    },
  );
  if (!res.ok || !res.body) {
    throw new Error(`POST message failed: ${res.status}`);
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  // SSE frames are separated by a blank line. We accumulate bytes, split on
  // "\n\n", and parse the `data:` payload of each complete frame.
  const flushFrames = () => {
    let sep: number;
    while ((sep = buffer.indexOf("\n\n")) !== -1) {
      const frame = buffer.slice(0, sep);
      buffer = buffer.slice(sep + 2);
      const dataLine = frame
        .split("\n")
        .find((l) => l.startsWith("data:"));
      if (!dataLine) continue;
      try {
        onEvent(JSON.parse(dataLine.slice(5).trim()) as ChatEvent);
      } catch {
        /* ignore malformed frame */
      }
    }
  };

  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    flushFrames();
  }
  buffer += decoder.decode();
  flushFrames();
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
