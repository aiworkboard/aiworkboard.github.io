import { boot } from "./runtime/index.js";

const GREETING =
  "I'm Sourcing Desk. Tell me what AI training or data annotation work you need — role, skills, pay, platform, or timing. I'll ask AIworkboard, the connected provider network, for current offers and hand you the apply links to accept yourself.";

const DETAIL_HOST = "aiworkboard.github.io";
const SELF_HOST = location.hostname;
const IGNORED_HOSTS = new Set([
  "fonts.googleapis.com",
  "fonts.gstatic.com",
  DETAIL_HOST,
  SELF_HOST,
]);

const accepted = new Set();
let lastUserCount = 0;
let queued = false;

/* Linkify raw Markdown and bare URLs in bot messages, like Bob's page. */
const SKIP_TAGS = new Set(["A", "CODE", "PRE", "SCRIPT", "STYLE", "TEXTAREA", "BUTTON", "INPUT", "SELECT", "OPTION"]);
const LINK_PATTERN = /\[([^\]\n]+)\]\((https?:\/\/[^\s)]+)\)|(https?:\/\/[^\s<]+)/g;

function linkifyText(text) {
  if (!/https?:\/\//.test(text)) return null;
  LINK_PATTERN.lastIndex = 0;
  let match;
  let last = 0;
  let changed = false;
  const fragment = document.createDocumentFragment();
  while ((match = LINK_PATTERN.exec(text))) {
    changed = true;
    if (match.index > last) fragment.append(document.createTextNode(text.slice(last, match.index)));
    let label = match[1];
    let href = match[2];
    let trailing = "";
    if (!label) {
      href = match[3].replace(/[.,;:!?]+$/, "");
      trailing = match[3].slice(href.length);
      label = href;
    }
    const link = document.createElement("a");
    link.href = href;
    link.textContent = label;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    fragment.append(link);
    if (trailing) fragment.append(document.createTextNode(trailing));
    last = match.index + match[0].length;
  }
  if (!changed) return null;
  if (last < text.length) fragment.append(document.createTextNode(text.slice(last)));
  return fragment;
}

function linkifyMessage(message) {
  const root = message.querySelector(".ns-rich") || message;
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  const nodes = [];
  while (walker.nextNode()) {
    const node = walker.currentNode;
    if (!node.nodeValue || !/https?:\/\//.test(node.nodeValue)) continue;
    let parent = node.parentElement;
    let skip = false;
    while (parent && parent !== root.parentElement) {
      if (SKIP_TAGS.has(parent.tagName)) {
        skip = true;
        break;
      }
      parent = parent.parentElement;
    }
    if (!skip) nodes.push(node);
  }
  for (const node of nodes) {
    if (!node.isConnected) continue;
    const fragment = linkifyText(node.nodeValue);
    if (fragment) node.replaceWith(fragment);
  }
  for (const anchor of message.querySelectorAll("a[href]")) {
    anchor.target = "_blank";
    anchor.rel = "noopener noreferrer";
  }
}

function shorten(text, max) {
  const compact = String(text || "").replace(/\s+/g, " ").trim();
  return compact.length > max ? `${compact.slice(0, max - 1)}…` : compact;
}

function classifyLink(href) {
  try {
    const url = new URL(href, location.href);
    if (url.protocol !== "https:" && url.protocol !== "http:") return null;
    if (url.origin === location.origin || url.hostname === SELF_HOST) return null;
    if (url.hostname === DETAIL_HOST) {
      if (url.pathname.startsWith("/jobs/")) return "detail";
      return null;
    }
    if (IGNORED_HOSTS.has(url.hostname)) return null;
    if (/\.(?:json|js|css|png|jpg|jpeg|svg|webp)(?:$|[?#])/i.test(url.pathname)) return null;
    return "apply";
  } catch {
    return null;
  }
}

function collectLinks() {
  const found = new Map();
  for (const message of document.querySelectorAll("#ns-msgs .ns-msg.bot")) {
    const anchors = message.querySelectorAll("a[href]");
    for (const anchor of anchors) {
      const href = anchor.href;
      const kind = classifyLink(href);
      if (!kind) continue;
      const label = shorten(anchor.textContent || "", 110) || (kind === "apply" ? "Apply link" : "View job details");
      if (!found.has(href)) {
        found.set(href, {
          href,
          label,
          kind,
          host: new URL(href).hostname.replace(/^www\./, ""),
          displayUrl: shorten(href, 125),
        });
      }
    }
  }
  return [...found.values()].sort((a, b) => (a.kind === "apply" ? 0 : 1) - (b.kind === "apply" ? 0 : 1));
}

function renderHandoff(links) {
  const list = document.querySelector("#handoff-list");
  const empty = document.querySelector("#handoff-empty");
  const count = document.querySelector("#handoff-count");
  if (!list || !empty || !count) return;
  count.textContent = `${links.length} link${links.length === 1 ? "" : "s"}`;
  empty.hidden = links.length > 0;
  list.replaceChildren();

  for (const item of links.slice(0, 8)) {
    const article = document.createElement("article");
    article.className = "handoff-item";

    const meta = document.createElement("div");
    meta.className = "handoff-meta";
    const tag = document.createElement("span");
    tag.className = `handoff-tag${item.kind === "detail" ? " detail" : ""}`;
    tag.textContent = item.kind === "apply" ? "Apply link" : "Job details";
    const host = document.createElement("span");
    host.className = "handoff-host";
    host.textContent = item.host;
    meta.append(tag, host);

    const title = document.createElement("p");
    title.className = "handoff-title";
    title.textContent = item.label;

    const url = document.createElement("p");
    url.className = "handoff-url";
    url.textContent = item.displayUrl;

    const button = document.createElement("a");
    button.className = `handoff-btn${item.kind === "detail" ? " detail-btn" : ""}${accepted.has(item.href) ? " is-accepted" : ""}`;
    button.href = item.href;
    button.target = "_blank";
    button.rel = "noopener noreferrer";
    button.textContent = accepted.has(item.href)
      ? "Accepted — opened in new tab"
      : item.kind === "apply"
        ? "Accept & open apply link"
        : "Open job details";
    if (accepted.has(item.href)) {
      button.removeAttribute("href");
      button.setAttribute("aria-disabled", "true");
    } else {
      button.addEventListener("click", () => {
        accepted.add(item.href);
        const status = document.querySelector("#handoff-status");
        if (status) {
          status.textContent =
            item.kind === "apply"
              ? `Apply link accepted — opened ${item.host} in a new tab. Nothing was submitted for you.`
              : `Job details opened on ${item.host}. Use the apply link inside if you decide to apply.`;
        }
        window.setTimeout(() => {
          renderHandoff(collectLinks());
          updateStages();
        }, 0);
        document.querySelector("#handoff")?.classList.add("is-used");
        document.querySelector("#handoff")?.scrollIntoView({ behavior: "smooth", block: "nearest" });
      });
    }

    article.append(meta, title, url, button);
    list.append(article);
  }
}

function updateStages() {
  const userCount = document.querySelectorAll("#ns-msgs .ns-msg.user").length;
  const links = collectLinks();
  const active = userCount === 0 ? 0 : links.length === 0 ? 1 : accepted.size === 0 ? 2 : 3;
  document.querySelectorAll("#stage-list [data-stage]").forEach((item, index) => {
    item.classList.toggle("is-done", index < active);
    item.classList.toggle("is-active", index === active);
    if (index === active) item.setAttribute("aria-current", "step");
    else item.removeAttribute("aria-current");
  });
}

function processMessages() {
  queued = false;
  document.querySelectorAll("#ns-msgs .ns-msg.bot").forEach(linkifyMessage);

  const userCount = document.querySelectorAll("#ns-msgs .ns-msg.user").length;
  if (userCount === 0 && lastUserCount > 0) {
    accepted.clear();
    const status = document.querySelector("#handoff-status");
    if (status) status.textContent = "";
  }
  lastUserCount = userCount;

  const links = collectLinks();
  renderHandoff(links);
  updateStages();
}

function scheduleProcess() {
  if (queued) return;
  queued = true;
  window.setTimeout(processMessages, 120);
}

function startMessageObserver() {
  const list = document.querySelector("#ns-msgs");
  if (!list) {
    window.setTimeout(startMessageObserver, 100);
    return;
  }
  new MutationObserver(scheduleProcess).observe(list, { childList: true, subtree: true, characterData: true });
  scheduleProcess();
}

function bindSamples() {
  document.querySelectorAll("[data-sample]").forEach((button) => {
    button.addEventListener("click", () => {
      const input = document.querySelector("#ns-input");
      if (!input) return;
      input.value = button.dataset.sample || "";
      input.dispatchEvent(new Event("input", { bubbles: true }));
      input.focus();
      document.querySelector("#ns-send")?.click();
    });
  });
}

function markControls() {
  const marks = [
    ["#ns-key", "key"],
    ["#ns-apply", "key-save"],
    ["#ns-input", "input"],
    ["#ns-send", "send"],
  ];
  for (const [selector, role] of marks) {
    document.querySelector(selector)?.setAttribute("data-agent-check", role);
  }
}

async function start() {
  const status = document.querySelector("#assistant-status");
  bindSamples();
  try {
    const booted = await boot("#agent-app", {
      originUrl: new URL("./", import.meta.url).href,
      sandboxWorkerUrl: new URL("runtime/sandbox-worker.js", import.meta.url).href,
    });
    const { engine } = booted;
    if (status) {
      status.textContent = engine.publisherFundedLLM
        ? "Connected with this page's default inference. Provider network: AIworkboard (1 connected)."
        : "Connected. Choose default inference or Gemini Nano (local) under AI model settings.";
    }
    const first = document.querySelector("#ns-msgs .ns-msg.bot");
    if (first) first.textContent = GREETING;
    markControls();
    window.setTimeout(markControls, 50);
    startMessageObserver();
  } catch (error) {
    if (status) {
      status.textContent =
        "Sourcing Desk could not load. You can still inspect the AIworkboard provider network above.";
    }
    console.error("Sourcing Desk startup failed", error);
  }
}

start();
