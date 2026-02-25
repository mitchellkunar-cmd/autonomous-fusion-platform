"use client";

import { useCallback, useRef, useState } from "react";
import { runFbdi, runSetup, runTest, streamJob } from "@/lib/api";
import type { StreamMessage } from "@/lib/api";

type AgentType = "auto" | "fbdi" | "setup" | "test";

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
  if (/setup|configure|create.*org|enable.*module|task/i.test(lower))
    return "setup";
  if (/test|validate|regression|compare|snapshot/i.test(lower)) return "test";
  return "auto";
}

const agentLabels: Record<AgentType, string> = {
  auto: "Auto-detect",
  fbdi: "FBDI Agent",
  setup: "Setup Agent",
  test: "Test Agent",
};

const agentColors: Record<AgentType, string> = {
  auto: "badge-gray",
  fbdi: "badge-blue",
  setup: "badge-yellow",
  test: "badge-green",
};

export default function WorkspacePage() {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [agent, setAgent] = useState<AgentType>("auto");
  const [running, setRunning] = useState(false);
  const [progress, setProgress] = useState<string[]>([]);
  const bottomRef = useRef<HTMLDivElement>(null);
  const wsRef = useRef<WebSocket | null>(null);

  const scrollToBottom = useCallback(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, []);

  const addMessage = useCallback(
    (msg: Omit<Message, "id" | "timestamp">) => {
      setMessages((prev) => [
        ...prev,
        {
          ...msg,
          id: crypto.randomUUID(),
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

    setRunning(true);
    try {
      let jobId: string;
      if (detected === "fbdi") {
        const res = await runFbdi({ instruction: text });
        jobId = res.job_id;
      } else if (detected === "setup") {
        const res = await runSetup({ instruction: text });
        jobId = res.job_id;
      } else {
        const res = await runTest({ plan_json: { instruction: text } });
        jobId = res.job_id;
      }

      addMessage({
        role: "system",
        content: `Job started: ${jobId} (${agentLabels[detected]})`,
        agentType: detected,
      });

      // Stream progress
      const ws = streamJob(jobId, {
        onProgress: (msg) => {
          setProgress((prev) => [...prev, msg]);
        },
        onComplete: (data) => {
          addMessage({
            role: "assistant",
            content:
              typeof data === "string"
                ? data
                : "```json\n" + JSON.stringify(data, null, 2) + "\n```",
            agentType: detected,
          });
          setRunning(false);
          setProgress([]);
        },
        onError: (err) => {
          addMessage({ role: "system", content: `Error: ${err}` });
          setRunning(false);
          setProgress([]);
        },
      });
      wsRef.current = ws;
    } catch (err) {
      addMessage({
        role: "system",
        content: `Failed to start agent: ${err instanceof Error ? err.message : String(err)}`,
      });
      setRunning(false);
    }
  };

  return (
    <div className="flex h-full flex-col">
      {/* Header */}
      <div className="flex items-center justify-between border-b border-gray-800 pb-4">
        <div>
          <h1 className="text-2xl font-bold text-white">Agent Workspace</h1>
          <p className="mt-1 text-sm text-gray-400">
            Natural language interface to all agents
          </p>
        </div>
        <div className="flex items-center gap-2">
          <label className="text-xs text-gray-500">Agent:</label>
          <select
            className="input text-xs"
            value={agent}
            onChange={(e) => setAgent(e.target.value as AgentType)}
          >
            {Object.entries(agentLabels).map(([k, v]) => (
              <option key={k} value={k}>
                {v}
              </option>
            ))}
          </select>
        </div>
      </div>

      {/* Messages */}
      <div className="flex-1 overflow-y-auto py-4">
        {messages.length === 0 && (
          <div className="flex h-full items-center justify-center">
            <div className="text-center">
              <p className="text-lg text-gray-500">
                Describe what you need in plain English
              </p>
              <div className="mt-4 flex flex-wrap justify-center gap-2">
                {[
                  "Generate an FBDI template for AP invoices",
                  "Set up a new inventory organization for Dallas",
                  "Run regression tests for SCM inventory",
                ].map((example) => (
                  <button
                    key={example}
                    onClick={() => setInput(example)}
                    className="rounded-md border border-gray-700 px-3 py-1.5 text-xs text-gray-400 hover:border-gray-600 hover:text-gray-300"
                  >
                    {example}
                  </button>
                ))}
              </div>
            </div>
          </div>
        )}

        {messages.map((msg) => (
          <div
            key={msg.id}
            className={`mb-4 flex ${msg.role === "user" ? "justify-end" : "justify-start"}`}
          >
            <div
              className={`max-w-[80%] rounded-lg px-4 py-3 text-sm ${
                msg.role === "user"
                  ? "bg-indigo-600 text-white"
                  : msg.role === "system"
                    ? "border border-gray-800 bg-gray-900 text-gray-400"
                    : "border border-gray-800 bg-gray-900 text-gray-200"
              }`}
            >
              {msg.agentType && (
                <span
                  className={`mb-1 inline-block ${agentColors[msg.agentType as AgentType] ?? "badge-gray"}`}
                >
                  {agentLabels[msg.agentType as AgentType] ?? msg.agentType}
                </span>
              )}
              <div className="whitespace-pre-wrap">{msg.content}</div>
            </div>
          </div>
        ))}

        {/* Progress */}
        {running && progress.length > 0 && (
          <div className="mb-4 border-l-2 border-indigo-600 pl-4">
            {progress.map((p, i) => (
              <p key={i} className="text-xs text-gray-500">
                {p}
              </p>
            ))}
            <div className="mt-1 flex items-center gap-2">
              <div className="h-1.5 w-1.5 animate-pulse rounded-full bg-indigo-500" />
              <span className="text-xs text-indigo-400">Working...</span>
            </div>
          </div>
        )}

        <div ref={bottomRef} />
      </div>

      {/* Input */}
      <div className="border-t border-gray-800 pt-4">
        <div className="flex gap-3">
          <input
            type="text"
            className="input flex-1"
            placeholder="Describe what you need..."
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && !e.shiftKey && handleSubmit()}
            disabled={running}
          />
          <button
            className="btn-primary"
            onClick={handleSubmit}
            disabled={running || !input.trim()}
          >
            {running ? "Running..." : "Send"}
          </button>
        </div>
      </div>
    </div>
  );
}
