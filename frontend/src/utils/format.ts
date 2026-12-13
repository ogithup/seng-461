// Display helpers shared by the panels. Timestamps from the API are ISO 8601 in UTC.

export function formatTime(iso: string): string {
  const date = new Date(iso);
  return Number.isNaN(date.getTime())
    ? iso
    : date.toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit", second: "2-digit" });
}

export function formatDate(iso: string): string {
  const date = new Date(iso);
  return Number.isNaN(date.getTime())
    ? iso
    : date.toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
}

export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  return `${(bytes / 1024).toFixed(1)} KB`;
}

export function formatDuration(ms: number): string {
  return ms < 1000 ? `${ms} ms` : `${(ms / 1000).toFixed(1)} s`;
}

// A task prompt may end in an opaque token the agent reads back later, e.g.
// `Write index.html (blog site "X") [delta:eJyr…]` (Sprint 4 orchestrator). It means nothing to
// a person, so it is hidden from the label; the full prompt stays available as a tooltip.
const MACHINE_SUFFIX = /\s+\[[a-z]+:[A-Za-z0-9_-]{8,}\]$/;

export function displayPrompt(prompt: string): string {
  return prompt.replace(MACHINE_SUFFIX, "");
}

export interface TaskLabel {
  /** What the task does, e.g. `Write index.html`. */
  action: string;
  /** The site it belongs to, e.g. `Landing site · Mavi Café`, when the prompt says. */
  context: string | null;
}

// The orchestrator's readable step (docs/sprint5-contracts.md §5):
// `Write index.html (landing site "Mavi Café")`, optionally with a legacy payload after it.
const WRITE_STEP = /^Write (\S+) \((blog|portfolio|landing) site "(.*)"\)$/s;

/**
 * A task prompt as a short action plus the site it is for. Prompts in any other form (commands,
 * a future agent's wording) are shown as they are, without their machine payload.
 */
export function taskLabel(prompt: string): TaskLabel {
  const readable = displayPrompt(prompt);
  const step = WRITE_STEP.exec(readable);
  if (!step) return { action: readable, context: null };
  const [, path, siteType, title] = step;
  const kind = `${siteType[0].toUpperCase()}${siteType.slice(1)} site`;
  return { action: `Write ${path}`, context: title.trim() ? `${kind} · ${title}` : kind };
}
