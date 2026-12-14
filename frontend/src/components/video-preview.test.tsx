import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { formatDuration, VideoPreview } from "./video-preview";

const info = {
  title: "Treino de chutes",
  thumbnail: null,
  duration_seconds: 42,
  platform: "Instagram",
  uploader: "conta_publica",
};

describe("formatDuration", () => {
  it("formats seconds as m:ss and h:mm:ss", () => {
    expect(formatDuration(42)).toBe("0:42");
    expect(formatDuration(3725)).toBe("1:02:05");
    expect(formatDuration(null)).toBe("");
  });
});

describe("VideoPreview", () => {
  it("shows title, platform, duration and the selected format", () => {
    render(
      <VideoPreview info={info} format="mp4" onFormatChange={() => {}} onDownload={() => {}} busy={false} />,
    );
    expect(screen.getByText("Treino de chutes")).toBeInTheDocument();
    expect(screen.getByText(/Instagram/)).toBeInTheDocument();
    expect(screen.getByText("0:42")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "MP4" })).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByRole("button", { name: "MP3" })).toHaveAttribute("aria-pressed", "false");
  });

  it("calls onFormatChange and onDownload", () => {
    const onFormatChange = vi.fn();
    const onDownload = vi.fn();
    render(
      <VideoPreview info={info} format="mp4" onFormatChange={onFormatChange} onDownload={onDownload} busy={false} />,
    );
    fireEvent.click(screen.getByRole("button", { name: "MP3" }));
    expect(onFormatChange).toHaveBeenCalledWith("mp3");
    fireEvent.click(screen.getByRole("button", { name: /Baixar vídeo/ }));
    expect(onDownload).toHaveBeenCalledTimes(1);
  });

  it("shows a busy download button", () => {
    render(<VideoPreview info={info} format="mp3" onFormatChange={() => {}} onDownload={() => {}} busy />);
    const button = screen.getByRole("button", { name: /Preparando/ });
    expect(button).toBeDisabled();
  });
});
