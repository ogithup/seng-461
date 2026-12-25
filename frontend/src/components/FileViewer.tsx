import { useEffect, useRef } from "react";
import type { useProjectFiles } from "../hooks/useProjectFiles";

interface Props {
  files: ReturnType<typeof useProjectFiles>;
}

/** The source of the file picked in the Files list; shown under the preview, only while one is open. */
export function FileViewer({ files }: Props) {
  const { selected, content } = files;
  const ref = useRef<HTMLElement>(null);

  // The preview above is tall, so bring a newly opened file into view.
  useEffect(() => {
    if (selected) ref.current?.scrollIntoView?.({ behavior: "smooth", block: "nearest" });
  }, [selected]);

  if (!selected) return null;

  return (
    <section ref={ref} className="card file-viewer-card" aria-label="File viewer">
      <div className="panel-head">
        <h2>
          Code <code>{selected}</code>
        </h2>
        <button type="button" className="secondary small" onClick={() => files.open(null)}>
          Close
        </button>
      </div>
      {files.contentError ? (
        <p className="panel-error">{files.contentError}</p>
      ) : content ? (
        <pre aria-label={`Contents of ${selected}`}>
          <code>{content.content}</code>
        </pre>
      ) : (
        <p className="muted">Loading…</p>
      )}
    </section>
  );
}
