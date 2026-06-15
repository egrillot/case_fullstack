import { render, screen } from "@testing-library/react";
import { describe, it, expect } from "vitest";
import App from "./App";

describe("App skeleton", () => {
  it("renders the empty-state heading", () => {
    render(<App />);
    expect(screen.getByText(/What do you want to explore/i)).toBeInTheDocument();
  });

  it("shows the new chat button and datasets panel", () => {
    render(<App />);
    expect(screen.getByText(/New chat/i)).toBeInTheDocument();
    expect(
      screen.getByRole("heading", { name: /Datasets/i }),
    ).toBeInTheDocument();
  });
});
