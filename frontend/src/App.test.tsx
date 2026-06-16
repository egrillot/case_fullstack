import { render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import App from "./App";
import type { Conversation, CsvFile, Page } from "./types";

// Mock the API layer so the hooks don't hit the network in jsdom.
const emptyPage = <T,>(): Page<T> => ({
  items: [],
  total: 0,
  limit: 25,
  offset: 0,
});

const mocks = vi.hoisted(() => ({
  listConversations: vi.fn(),
  listCsvFiles: vi.fn(),
  createConversation: vi.fn(),
  uploadCsvFiles: vi.fn(),
}));

vi.mock("./services/api", () => mocks);

afterEach(() => {
  vi.clearAllMocks();
});

describe("App empty state", () => {
  it("renders the empty-state heading", async () => {
    mocks.listConversations.mockResolvedValue(emptyPage<Conversation>());
    mocks.listCsvFiles.mockResolvedValue(emptyPage<CsvFile>());

    render(<App />);
    expect(
      screen.getByText(/What do you want to explore/i),
    ).toBeInTheDocument();
  });

  it("hides the chat sidebar when there are no conversations", async () => {
    mocks.listConversations.mockResolvedValue(emptyPage<Conversation>());
    mocks.listCsvFiles.mockResolvedValue(emptyPage<CsvFile>());

    render(<App />);
    // "New chat" lives in the history sidebar, which is hidden until a
    // conversation exists.
    await waitFor(() => {
      expect(screen.queryByText(/New chat/i)).not.toBeInTheDocument();
    });
  });

  it("prompts to upload a dataset when none exist", async () => {
    mocks.listConversations.mockResolvedValue(emptyPage<Conversation>());
    mocks.listCsvFiles.mockResolvedValue(emptyPage<CsvFile>());

    render(<App />);
    await waitFor(() => {
      expect(
        screen.getByText(/Upload your first dataset/i),
      ).toBeInTheDocument();
    });
  });

  it("shows the chat sidebar once a conversation exists", async () => {
    mocks.listConversations.mockResolvedValue({
      items: [
        {
          id: "c1",
          title: "Revenue by region",
          created_at: "2026-06-14T10:00:00Z",
          updated_at: "2026-06-14T10:00:00Z",
        },
      ],
      total: 1,
      limit: 25,
      offset: 0,
    } satisfies Page<Conversation>);
    mocks.listCsvFiles.mockResolvedValue({
      items: [
        {
          id: "f1",
          filename: "sales.csv",
          size_bytes: 100,
          row_count: 10,
          column_count: 3,
          uploaded_at: "2026-06-14T10:00:00Z",
        },
      ],
      total: 1,
      limit: 25,
      offset: 0,
    } satisfies Page<CsvFile>);

    render(<App />);
    await waitFor(() => {
      expect(screen.getByText(/New chat/i)).toBeInTheDocument();
    });
    expect(screen.getByText(/Revenue by region/i)).toBeInTheDocument();
  });
});
