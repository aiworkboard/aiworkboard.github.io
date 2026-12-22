// nano.js — optional on-device inference through Chrome's built-in Gemini Nano.
// Used when a visitor chooses the "Gemini Nano (local)" provider.
// The model runs in this browser with the Prompt API (window.LanguageModel,
// falling back to window.ai.languageModel). No API key and no network call.

const NANO_IO = {
  expectedInputs: [{ type: "text", languages: ["en"] }],
  expectedOutputs: [{ type: "text", languages: ["en"] }],
};

const MAX_TOOL_DESCRIPTION = 320;
const MAX_TOOL_SCHEMA = 1200;
const MAX_TOOL_RESULT = 2600;
const MAX_MESSAGE = 1800;

export function nanoApi() {
  const g = globalThis;
  if (g.LanguageModel && typeof g.LanguageModel.create === "function") return g.LanguageModel;
  if (g.ai?.languageModel && typeof g.ai.languageModel.create === "function") return g.ai.languageModel;
  return null;
}

export async function nanoAvailability() {
  const api = nanoApi();
  if (!api) {
    return {
      status: "unavailable",
      reason: "This browser has no Gemini Nano Prompt API (window.LanguageModel). Use Chrome with the Prompt API enabled.",
    };
  }
  try {
    let value;
    if (typeof api.availability === "function") {
      try { value = await api.availability(NANO_IO); }
      catch (error) {
        if (error instanceof TypeError) value = await api.availability();
        else throw error;
      }
    } else if (typeof api.capabilities === "function") {
      value = (await api.capabilities())?.available;
    }
    value = { readily: "available", "after-download": "downloadable", no: "unavailable" }[value] ?? value;
    const status = ["available", "downloadable", "downloading"].includes(value) ? value : "unavailable";
    return {
      status,
      reason: status === "unavailable"
        ? "Chrome reports the on-device model as unavailable on this device."
        : "",
    };
  } catch (error) {
    return { status: "unavailable", reason: String(error?.message || error) };
  }
}

async function createNanoSession({ system, signal, onProgress }) {
  const api = nanoApi();
  if (!api) {
    throw new Error("Gemini Nano is not available in this browser. Use Chrome with the Prompt API enabled, or choose the site default or your own provider key.");
  }
  const monitor = (event) => event.addEventListener("downloadprogress", (progress) => {
    const total = Number(progress.total);
    onProgress?.(total > 1 ? progress.loaded / total : progress.loaded);
  });
  const variants = [
    { ...NANO_IO, signal, monitor, initialPrompts: [{ role: "system", content: system }] },
    { ...NANO_IO, signal, monitor, systemPrompt: system },
    { signal, monitor, systemPrompt: system },
  ];
  let lastError;
  for (const variant of variants) {
    try { return await api.create(variant); }
    catch (error) {
      if (error?.name === "AbortError") throw error;
      if (error instanceof TypeError || error?.name === "NotSupportedError") {
        lastError = error;
        continue;
      }
      throw error;
    }
  }
  throw lastError;
}

function extractJson(text) {
  if (typeof text !== "string") return null;
  const trimmed = text.trim();
  const candidates = [trimmed, (trimmed.match(/```(?:json)?\s*([\s\S]*?)```/i) || [])[1]];
  for (const candidate of candidates) {
    if (!candidate) continue;
    try {
      const value = JSON.parse(candidate.trim());
      if (value && typeof value === "object" && !Array.isArray(value)) return value;
    } catch { /* try the next form */ }
  }
  for (let start = trimmed.indexOf("{"); start >= 0; start = trimmed.indexOf("{", start + 1)) {
    let depth = 0;
    let inString = false;
    let escaped = false;
    for (let i = start; i < trimmed.length; i++) {
      const char = trimmed[i];
      if (inString) {
        if (escaped) escaped = false;
        else if (char === "\\") escaped = true;
        else if (char === '"') inString = false;
        continue;
      }
      if (char === '"') inString = true;
      else if (char === "{") depth++;
      else if (char === "}" && --depth === 0) {
        try {
          const value = JSON.parse(trimmed.slice(start, i + 1));
          if (value && typeof value === "object" && !Array.isArray(value)) return value;
        } catch { /* keep scanning */ }
        break;
      }
    }
  }
  return null;
}

function contentText(content) {
  if (typeof content === "string") return content;
  if (Array.isArray(content)) {
    return content.map((part) => (typeof part === "string" ? part : part?.text || "")).join("\n");
  }
  if (content == null) return "";
  try { return JSON.stringify(content); } catch { return String(content); }
}

function toolInstructions(tools) {
  const available = (tools || [])
    .map((tool) => tool?.function || tool)
    .filter((fn) => fn?.name);
  if (!available.length) {
    return "No tools are available. Reply with a final answer.";
  }
  const lines = available.map((fn) => {
    const description = String(fn.description || "").replace(/\s+/g, " ").slice(0, MAX_TOOL_DESCRIPTION);
    const schema = JSON.stringify(fn.parameters || {}).slice(0, MAX_TOOL_SCHEMA);
    return `- ${fn.name}: ${description}\n  arguments schema: ${schema}`;
  });
  return `TOOLS:\n${lines.join("\n")}`;
}

function buildPrompt(messages, tools) {
  const systemParts = [];
  const conversation = [];
  for (const message of messages || []) {
    if (!message) continue;
    if (message.role === "system") {
      const text = contentText(message.content).trim();
      if (text) systemParts.push(text);
      continue;
    }
    conversation.push(message);
  }

  const linesFor = (message, limit) => {
    const role = message.role || "user";
    const content = contentText(message.content).trim();
    if (role === "tool") {
      return [`TOOL RESULT (${message.name || "tool"}): ${content.slice(0, MAX_TOOL_RESULT)}`];
    }
    if (role === "assistant") {
      const lines = [];
      const calls = Array.isArray(message.tool_calls) ? message.tool_calls : [];
      for (const call of calls) {
        const name = call?.function?.name || call?.name || "tool";
        const args = call?.function?.arguments || call?.arguments || "{}";
        lines.push(`ASSISTANT TOOL CALL: ${name} ${typeof args === "string" ? args : JSON.stringify(args)}`);
      }
      if (content) lines.push(`ASSISTANT: ${content.slice(0, limit)}`);
      return lines;
    }
    return [`${String(role).toUpperCase()}: ${content.slice(0, limit)}`];
  };

  let lastUser = -1;
  for (let i = conversation.length - 1; i >= 0; i--) {
    if (conversation[i].role === "user") { lastUser = i; break; }
  }
  const older = lastUser > 0 ? conversation.slice(0, lastUser).slice(-4) : [];
  const current = lastUser >= 0 ? conversation.slice(lastUser) : conversation.slice(-6);
  const conversationLines = [];
  for (const message of older) {
    conversationLinesPush(conversationLines, linesFor(message, 350));
  }
  for (const message of current) {
    const limit = message.role === "tool" ? MAX_TOOL_RESULT : MAX_MESSAGE;
    conversationLinesPush(conversationLines, linesFor(message, limit));
  }

  const protocol = [
    "You are the reasoning engine inside an Open Agentic Web assistant.",
    "Reply with exactly one JSON object and nothing else. No markdown code fences.",
    'To call a tool, reply: {"type":"tool_call","tool":"<tool name>","arguments":{...}}',
    'To answer the visitor, reply: {"type":"final","content":"<answer in Markdown, with full clickable links>"}',
    "Call a tool when the answer needs live or stored facts. Never invent tool results. After tool results, either call another tool or give the final answer.",
    "Follow the system instructions, including required links and scope. Keep answers concise and useful.",
  ].join("\n");
  const system = `${systemParts.join("\n\n")}\n\n${protocol}\n\n${toolInstructions(tools)}`;
  const body = conversationLines.length ? conversationLines.join("\n") : "USER: Hello";
  return `${system}\n\nCONVERSATION:\n${body}\n\nReturn only the JSON object.`;
}

function conversationLinesPush(target, lines) {
  for (const line of lines) if (line) target.push(line);
}

function parseTurn(raw, toolMap) {
  const object = extractJson(raw);
  if (!object) return null;
  const type = String(object.type || "").toLowerCase();
  const calls = Array.isArray(object.tool_calls) ? object.tool_calls : [];
  if (calls.length) {
    const toolCalls = [];
    for (const call of calls) {
      const name = call?.function?.name || call?.name || call?.tool;
      if (!toolMap.has(name)) continue;
      let args = call?.function?.arguments ?? call?.arguments ?? call?.args ?? {};
      if (typeof args === "string") {
        try { args = JSON.parse(args); } catch { args = {}; }
      }
      toolCalls.push({
        id: `call_nano_${Math.random().toString(36).slice(2, 10)}`,
        type: "function",
        function: { name, arguments: JSON.stringify(args || {}) },
      });
    }
    if (toolCalls.length) return { toolCalls };
  }
  const name = object.tool || object.name || object.tool_name || object.function?.name;
  let args = object.arguments ?? object.args ?? object.parameters ?? object.input ?? object.function?.arguments;
  if ((type === "tool_call" || type === "function_call" || type === "tool" || (!type && name)) && name && toolMap.has(name)) {
    if (typeof args === "string") {
      try { args = JSON.parse(args); } catch { args = {}; }
    }
    return {
      toolCalls: [{
        id: `call_nano_${Math.random().toString(36).slice(2, 10)}`,
        type: "function",
        function: { name, arguments: JSON.stringify(args || {}) },
      }],
    };
  }
  const content = object.content ?? object.answer ?? object.final ?? object.text ?? object.message;
  if (typeof content === "string" && content.trim()) return { content: content.trim() };
  if (content && typeof content === "object") {
    const nested = content.content ?? content.answer ?? content.text;
    if (typeof nested === "string" && nested.trim()) return { content: nested.trim() };
  }
  return null;
}

export async function browserNanoCompletion(messages = [], tools = [], { signal, onProgress } = {}) {
  signal?.throwIfAborted?.();
  const available = (tools || [])
    .map((tool) => tool?.function || tool)
    .filter((fn) => fn?.name);
  const toolMap = new Map(available.map((fn) => [fn.name, fn]));
  const prompt = buildPrompt(messages, tools);
  let session;
  try {
    session = await createNanoSession({ system: "You follow instructions exactly and reply only with the requested JSON.", signal, onProgress });
    let raw = await session.prompt(prompt, { signal });
    signal?.throwIfAborted?.();
    let parsed = parseTurn(raw, toolMap);
    if (!parsed) {
      const correction = "Your previous reply was not a valid response JSON object. Reply again with only one JSON object using the required shape: either {\"type\":\"tool_call\",\"tool\":\"<name>\",\"arguments\":{...}} or {\"type\":\"final\",\"content\":\"...\"}.";
      raw = await session.prompt(correction, { signal });
      parsed = parseTurn(raw, toolMap);
    }
    if (!parsed) {
      const text = String(raw ?? "").trim();
      if (text) parsed = { content: text };
    }
    if (!parsed) throw new Error("Gemini Nano returned an empty reply. Try again, or choose the site default or your own provider key.");
    if (parsed.toolCalls?.length) {
      return {
        content: "",
        toolCalls: parsed.toolCalls,
        finishReason: "tool_calls",
        usage: null,
        model: "gemini-nano",
      };
    }
    return {
      content: parsed.content || "",
      toolCalls: [],
      finishReason: "stop",
      usage: null,
      model: "gemini-nano",
    };
  } catch (error) {
    if (error?.name === "AbortError") throw error;
    if (error instanceof Error) {
      if (/not available|Prompt API|window\.LanguageModel/i.test(error.message)) throw error;
      throw new Error(`Gemini Nano could not answer (${error.name || "error"}: ${String(error.message || error).slice(0, 160)}). Use the site default or your own provider key if this Chrome build does not support the Prompt API.`);
    }
    throw error;
  } finally {
    try { session?.destroy?.(); } catch { /* ignore */ }
  }
}
