import { describe, expect, it } from "vitest";
import { displayPrompt, taskLabel } from "../utils/format";

describe("taskLabel", () => {
  it("splits the Sprint 5 readable step into the file and its site", () => {
    expect(taskLabel('Write index.html (landing site "Mavi Café")')).toEqual({
      action: "Write index.html",
      context: "Landing site · Mavi Café",
    });
    expect(taskLabel('Write about.html (portfolio site "Ada Lovelace")')).toEqual({
      action: "Write about.html",
      context: "Portfolio site · Ada Lovelace",
    });
  });

  it("reads legacy prompts that carry a [delta:] or [spec:] payload", () => {
    const legacy = 'Write style.css (blog site "Travel Notes") [delta:eJyrVkrLz1eyUlAqSa0oUbJSSs7PS8tMLy1OVaoFAIj_Cbk]';
    expect(taskLabel(legacy)).toEqual({ action: "Write style.css", context: "Blog site · Travel Notes" });
    expect(taskLabel('Write index.html (blog site "X") [spec:abcdefgh12]').action).toBe("Write index.html");
  });

  it("keeps titles with quotes and brackets intact", () => {
    expect(taskLabel('Write index.html (blog site "The "Best" (Notes)")').context).toBe('Blog site · The "Best" (Notes)');
  });

  it("shows any other prompt as it is", () => {
    expect(taskLabel("Run npm test")).toEqual({ action: "Run npm test", context: null });
    expect(taskLabel("Write file1.html")).toEqual({ action: "Write file1.html", context: null });
    expect(taskLabel('Write index.html (shop site "X")')).toEqual({ action: 'Write index.html (shop site "X")', context: null });
  });

  it("names the site type alone when the title is empty", () => {
    expect(taskLabel('Write index.html (landing site "")').context).toBe("Landing site");
  });
});

describe("displayPrompt", () => {
  it("drops only a trailing machine payload", () => {
    expect(displayPrompt('Write a (blog site "X") [delta:abcdefgh12]')).toBe('Write a (blog site "X")');
    expect(displayPrompt("Run echo [ok]")).toBe("Run echo [ok]");
  });
});
