"use client";

import { useCallback, useRef, useState } from "react";
import { runChat, runFbdi, runSetup, runTest, pollJob } from "@/lib/api";
import type { FusionCredentials } from "@/lib/api";
import { useFusionConnection } from "@/lib/fusion-connection";

type AgentType = "auto" | "chat" | "fbdi" | "setup" | "test";

interface Message {
  id: string;
  role: "user" | "assistant" | "system";
  content: string;
  timestamp: string;
  agentType?: string;
}

function detectAgent(input: string): AgentType {
  const lower = input.toLowerCase();
  if (/fbdi|file.?based|data.?import|csv|template/i.test(lower)) return "fbdi";
  if (/setup|configure|create.*org|enable.*module|task/i.test(lower)) return "setup";
  if (/test|validate|regression|compare|snapshot/i.test(lower)) return "test";
  return "chat";
}

const agentLabels: Record<AgentType, string> = {
  auto: "Auto-detect",
  chat: "Chat",
  fbdi: "FBDI Agent",
  setup: "Setup Agent",
  test: "Test Agent",
};

const PROMPT_SUGGESTIONS = [
  "Generate an FBDI template for AP invoices",
  "Set up a new inventory organization for Dallas",
  "Run regression tests for SCM inventory",
  "Configure a new legal entity in Fusion",
  "Validate period-end close procedures",
];

function MessageRow({ msg }: { msg: Message }) {
  const isUser = msg.role === "user";
  const isSystem = msg.role === "system";

  if (isSystem) {
    return (
      <div className="my-2 flex justify-center">
        <span className="text-xs text-text-faint">{msg.content}</span>
      </div>
    );
  }

  const hasCode = msg.content.includes("```");

  return (
    <div className={`flex mb-4 ${isUser ? "justify-end" : "justify-start"}`}>
      <div className={`max-w-[75%] ${isUser ? "text-right" : "text-left"}`}>
        {!isUser && msg.agentType && (
          <span className="mb-1 inline-block text-[10px] font-semibold uppercase tracking-wider text-accent">
            {agentLabels[msg.agentType as AgentType] ?? msg.agentType}
          </span>
        )}
        <div
          className={`rounded-card px-4 py-3 text-sm leading-relaxed ${
            isUser
              ? "bg-accent/10 text-text-primary border border-accent/20"
              : "bg-bg-card text-text-secondary border border-border"
          }`}
        >
          {hasCode ? (
            <pre className="whitespace-pre-wrap font-mono text-xs">
              {msg.content}
            </pre>
          ) : (
            <div className="whitespace-pre-wrap">{msg.content}</div>
          )}
        </div>
        <span className="mt-1 block text-[10px] text-text-faint">
          {new Date(msg.timestamp).toLocaleTimeString()}
        </span>
      </div>
    </div>
  );
}

export default function WorkspacePage() {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [agent, setAgent] = useState<AgentType>("auto");
  const [running, setRunning] = useState(false);
  const [progress, setProgress] = useState<string[]>([]);
  const bottomRef = useRef<HTMLDivElement>(null);
  const pollerRef = useRef<{ stop: () => void } | null>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);

  const {
    url: fusionUrl,
    username: fusionUsername,
    password: fusionPassword,
    connected: fusionConnected,
    setProfile: setFusionProfile,
    disconnect: disconnectFusion,
  } = useFusionConnection();

  const [urlDraft, setUrlDraft] = useState("");
  const [usernameDraft, setUsernameDraft] = useState("");
  const [passwordDraft, setPasswordDraft] = useState("");
  const [showFusionPanel, setShowFusionPanel] = useState(false);

  const scrollToBottom = useCallback(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, []);

  const addMessage = useCallback(
    (msg: Omit<Message, "id" | "timestamp">) => {
      setMessages((prev) => [
        ...prev,
        {
          ...msg,
          id: Math.random().toString(36).slice(2) + Date.now().toString(36),
          timestamp: new Date().toISOString(),
        },
      ]);
      setTimeout(scrollToBottom, 50);
    },
    [scrollToBottom]
  );

  const handleSubmit = async () => {
    const text = input.trim();
    if (!text || running) return;
    setInput("");
    setProgress([]);

    const detected = agent === "auto" ? detectAgent(text) : agent;
    addMessage({ role: "user", content: text });

    if (detected !== "chat" && !fusionConnected) {
      addMessage({
        role: "system",
        content:
          "Connect to a Fusion instance before using the " +
          agentLabels[detected] +
          '. Click "Connect Fusion" above.',
      });
      setShowFusionPanel(true);
      return;
    }

    const creds: FusionCredentials = fusionConnected
      ? {
          fusion_base_url: fusionUrl || undefined,
          fusion_username: fusionUsername || undefined,
          fusion_password: fusionPassword || undefined,
        }
      : {};

    setRunning(true);
    try {
      let jobId: string;
      if (detected === "fbdi") {
        const res = await runFbdi({ instruction: text, ...creds });
        jobId = res.job_id;
      } else if (detected === "setup") {
        const res = await runSetup({ instruction: text, ...creds });
        jobId = res.job_id;
      } else if (detected === "test") {
        const res = await runTest({ plan_json: { instruction: text }, ...creds });
        jobId = res.job_id;
      } else {
        const res = await runChat({ instruction: text });
        jobId = res.job_id;
      }

      addMessage({
        role: "system",
        content: `Job ${jobId} started - ${agentLabels[detected]}`,
        agentType: detected,
      });

      const poller = pollJob(jobId, {
        onProgress: (msg) => {
          setProgress((prev) => [...prev, msg]);
        },
        onComplete: (data) => {
          let content: string;
          if (typeof data === "string") {
            content = data;
          } else if (data && typeof data === "object" && "summary" in data) {
            content = String((data as Record<string, unknown>).summary);
          } else if (data && typeof data === "object" && "answer" in data) {
            content = String((data as Record<string, unknown>).answer);
          } else {
            content = "```json\n" + JSON.stringify(data, null, 2) + "\n```";
          }
          addMessage({ role: "assistant", content, agentType: detected });
          setRunning(false);
          setProgress([]);
        },
        onError: (err) => {
          addMessage({ role: "system", content: `Error: ${err}` });
          setRunning(false);
          setProgress([]);
        },
      });
      pollerRef.current = poller;
    } catch (err) {
      addMessage({
        role: "system",
        content: `Failed to start agent: ${err instanceof Error ? err.message : String(err)}`,
      });
      setRunning(false);
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSubmit();
    }
  };

  const hasMessages = messages.length > 0;

  return (
    <div className="flex h-full flex-col overflow-hidden -mx-6 -my-8 lg:-mx-10">
      {/* Header */}
      <div className="shrink-0 border-b border-border bg-bg-card px-6 py-4">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="font-heading text-lg font-bold text-text-primary">
              Agent Workspace
            </h1>
            <p className="mt-0.5 text-sm text-text-muted">
              Natural language interface to all Fusion agents
            </p>
          </div>
          <div className="flex items-center gap-3">
            <div className="flex items-center gap-2">
              <label className="text-xs font-medium text-text-faint">Agent</label>
              <select
                className="input text-xs"
                value={agent}
                onChange={(e) => setAgent(e.target.value as AgentType)}
              >
                {Object.entries(agentLabels).map(([k, v]) => (
                  <option key={k} value={k}>{v}</option>
                ))}
              </select>
            </div>
            <button
              className={`flex items-center gap-2 rounded-btn border px-3 py-[7px] text-xs font-medium transition-colors ${
                fusionConnected
                  ? "border-success/30 text-success"
                  : "border-border text-text-muted hover:border-border-hover hover:text-text-secondary"
              }`}
              onClick={() => setShowFusionPanel(!showFusionPanel)}
            >
              <div className={`dot ${fusionConnected ? "dot-ok" : "dot-idle"}`} />
              {fusionConnected ? "Fusion Connected" : "Connect Fusion"}
            </button>
          </div>
        </div>
      </div>

      {/* Fusion Connection Panel */}
      {showFusionPanel && !fusionConnected && (
        <div className="shrink-0 border-b border-border bg-bg-card px-6 py-4">
          <p className="mb-2 text-xs font-medium text-text-secondary">
            Oracle Fusion Credentials
          </p>
          <p className="mb-3 text-xs text-text-faint">
            Credentials are sent per-request and never stored.
          </p>
          <div className="flex flex-wrap items-end gap-2">
            <div>
              <label className="mb-1 block text-[10px] font-semibold uppercase tracking-wide text-text-faint">Fusion URL</label>
              <input className="input text-xs w-64" placeholder="https://fa-xxxx.oraclecloud.com" value={urlDraft} onChange={(e) => setUrlDraft(e.target.value)} />
            </div>
            <div>
              <label className="mb-1 block text-[10px] font-semibold uppercase tracking-wide text-text-faint">Username</label>
              <input className="input text-xs w-40" placeholder="admin@example.com" value={usernameDraft} onChange={(e) => setUsernameDraft(e.target.value)} />
            </div>
            <div>
              <label className="mb-1 block text-[10px] font-semibold uppercase tracking-wide text-text-faint">Password</label>
              <input className="input text-xs w-40" type="password" placeholder="password" value={passwordDraft} onChange={(e) => setPasswordDraft(e.target.value)} />
            </div>
            <button
              className="btn-primary text-xs"
              disabled={!urlDraft || !usernameDraft || !passwordDraft}
              onClick={() => {
                setFusionProfile({ url: urlDraft, username: usernameDraft, password: passwordDraft });
                setUrlDraft("");
                setUsernameDraft("");
                setPasswordDraft("");
                setShowFusionPanel(false);
              }}
            >
              Connect
            </button>
            <button className="btn-secondary text-xs" onClick={() => setShowFusionPanel(false)}>Cancel</button>
          </div>
        </div>
      )}
      {showFusionPanel && fusionConnected && (
        <div className="shrink-0 border-b border-border bg-bg-card px-6 py-3 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <div className="dot dot-ok" />
            <span className="text-xs text-text-secondary">Connected to <span className="font-mono text-text-muted">{fusionUrl}</span></span>
          </div>
          <button className="text-xs text-danger hover:underline" onClick={() => { disconnectFusion(); setShowFusionPanel(false); }}>Disconnect</button>
        </div>
      )}

      {/* Messages */}
      <div className="flex-1 overflow-y-auto">
        {!hasMessages ? (
          <div className="flex h-full flex-col items-center justify-center px-6">
            <h2 className="font-heading text-base font-semibold text-text-secondary">
              Agent Workspace
            </h2>
            <p className="mt-1 text-sm text-text-faint text-center max-w-sm">
              Describe what you need in plain English.
            </p>
            <div className="mt-6 flex flex-wrap justify-center gap-2 max-w-lg">
              {PROMPT_SUGGESTIONS.map((s) => (
                <button
                  key={s}
                  onClick={() => { setInput(s); inputRef.current?.focus(); }}
                  className="rounded-btn border border-border bg-bg-card px-3 py-1.5 text-xs text-text-muted transition-colors hover:border-border-hover hover:text-text-secondary"
                >
                  {s}
                </button>
              ))}
            </div>
          </div>
        ) : (
          <div className="px-6 py-6">
            {messages.map((msg) => (
              <MessageRow key={msg.id} msg={msg} />
            ))}
            {running && (
              <div className="flex justify-start mb-4">
                <div className="rounded-card border border-border bg-bg-card px-4 py-3">
                  <div className="flex items-center gap-2">
                    <div className="spinner" />
                    <span className="text-xs text-text-muted">
                      {progress.length > 0 ? progress[progress.length - 1] : "Agent is working..."}
                    </span>
                  </div>
                  {progress.length > 1 && (
                    <div className="mt-2 space-y-1 border-t border-border pt-2">
                      {progress.slice(0, -1).map((p, i) => (
                        <p key={i} className="text-[11px] text-text-faint">{p}</p>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            )}
            <div ref={bottomRef} />
          </div>
        )}
      </div>

      {/* Input */}
      <div className="shrink-0 border-t border-border bg-bg-card px-6 py-4">
        <div className="flex items-end gap-3">
          <textarea
            ref={inputRef}
            rows={1}
            className="input w-full resize-none min-h-[40px] max-h-40 py-2 leading-relaxed"
            placeholder={running ? "Agent is working..." : "Describe what you need"}
            value={input}
            onChange={(e) => {
              setInput(e.target.value);
              e.target.style.height = "auto";
              e.target.style.height = `${Math.min(e.target.scrollHeight, 160)}px`;
            }}
            onKeyDown={handleKeyDown}
            disabled={running}
          />
          <button
            className="btn-primary shrink-0 h-[40px] px-5"
            onClick={handleSubmit}
            disabled={running || !input.trim()}
          >
            {running ? "Running" : "Send"}
          </button>
        </div>
        <p className="mt-2 text-[10px] text-text-faint">
          Enter to send. Shift+Enter for new line. Credentials are never stored.
        </p>
      </div>
    </div>
  );
}
