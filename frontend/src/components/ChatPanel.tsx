import { useEffect, useRef } from "react";
import type { ChatMessage } from "../hooks/useAgentSession";
import { ChatInput } from "./ChatInput";

/** One-click starting points shown in an empty chat. */
export const EXAMPLE_PROMPTS = [
  "Create a cafe website called Mavi Cafe",
  "Create a portfolio website called Deniz Aras",
  "Create a landing page for a project planning app called Flowly",
  "Create a blog called Travel Notes",
];

interface Props {
  messages: ChatMessage[];
  sending: boolean;
  onSend: (text: string) => Promise<boolean>;
  blockedReason?: string;
  /** Shown instead of the default text when there are no messages yet. */
  emptyHint?: string;
}

export function ChatPanel({ messages, sending, onSend, blockedReason, emptyHint }: Props) {
  const endRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    endRef.current?.scrollIntoView?.({ block: "end" });
  }, [messages.length, sending]);

  return (
    <section className="card chat-panel" aria-label="Chat">
      <h2>Chat</h2>
      <div className="messages" role="log" aria-live="polite">
        {messages.length === 0 && (
          <p className="muted empty">{emptyHint ?? "No messages yet. Tell the agent what to build."}</p>
        )}
        {messages.length === 0 && !sending && !blockedReason && (
          <div className="examples" aria-label="Example requests">
            <p className="muted examples-title">Try an example</p>
            {EXAMPLE_PROMPTS.map((text) => (
              <button key={text} type="button" className="chip" onClick={() => void onSend(text)}>
                {text}
              </button>
            ))}
          </div>
        )}
        {messages.map((m) => (
          <div key={m.id} className={`bubble ${m.role}`}>
            <span className="who">{m.role === "user" ? "You" : m.role === "agent" ? "Agent" : "Error"}</span>
            <p>{m.text}</p>
          </div>
        ))}
        {sending && (
          <div className="bubble agent pending">
            <span className="who">Agent</span>
            <p>Working on it…</p>
          </div>
        )}
        <div ref={endRef} />
      </div>
      <ChatInput
        onSend={onSend}
        disabled={sending || Boolean(blockedReason)}
        disabledReason={blockedReason}
      />
    </section>
  );
}
