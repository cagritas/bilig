/**
 * XSS-safe Markdown & code-block renderer for JARVIS Unified AI OS (zero external dependencies).
 */

export function escapeHtml(str) {
  return String(str ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function renderInline(line) {
  let out = escapeHtml(line);
  // Inline code
  out = out.replace(/`([^`]+)`/g, '<code class="md-inline-code">$1</code>');
  // Bold
  out = out.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
  // Safe http(s) markdown links [text](url)
  out = out.replace(/\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g, (_m, label, url) => {
    return `<a class="md-link" href="${url}" target="_blank" rel="noopener noreferrer">${label}</a>`;
  });
  return out;
}

export function renderMarkdown(raw) {
  const text = String(raw ?? "");
  if (!text.trim()) return "";

  const segments = [];
  const fenceRe = /```([a-zA-Z0-9_-]*)\n([\s\S]*?)```/g;
  let lastIdx = 0;
  let match;
  while ((match = fenceRe.exec(text)) !== null) {
    if (match.index > lastIdx) {
      segments.push({ type: "prose", content: text.slice(lastIdx, match.index) });
    }
    segments.push({ type: "code", lang: match[1] || "text", content: match[2] });
    lastIdx = fenceRe.lastIndex;
  }
  if (lastIdx < text.length) {
    segments.push({ type: "prose", content: text.slice(lastIdx) });
  }

  return segments
    .map((seg) => {
      if (seg.type === "code") {
        const lang = escapeHtml(seg.lang);
        const codeEsc = escapeHtml(seg.content.replace(/\n$/, ""));
        return (
          `<div class="md-code-wrap">` +
          `<div class="md-code-hdr"><span>${lang}</span>` +
          `<button type="button" class="btn-copy-code" data-copy-code="1">Kopyala</button></div>` +
          `<pre class="md-pre"><code>${codeEsc}</code></pre>` +
          `</div>`
        );
      }

      const lines = seg.content.split(/\r?\n/);
      const html = [];
      let inList = false;
      for (const rawLine of lines) {
        const line = rawLine.trimEnd();
        const trimmed = line.trim();
        if (!trimmed) {
          if (inList) {
            html.push("</ul>");
            inList = false;
          }
          continue;
        }
        if (/^###\s+/.test(trimmed)) {
          if (inList) {
            html.push("</ul>");
            inList = false;
          }
          html.push(`<h4 class="md-h4">${renderInline(trimmed.replace(/^###\s+/, ""))}</h4>`);
        } else if (/^##\s+/.test(trimmed)) {
          if (inList) {
            html.push("</ul>");
            inList = false;
          }
          html.push(`<h3 class="md-h3">${renderInline(trimmed.replace(/^##\s+/, ""))}</h3>`);
        } else if (/^#\s+/.test(trimmed)) {
          if (inList) {
            html.push("</ul>");
            inList = false;
          }
          html.push(`<h2 class="md-h2">${renderInline(trimmed.replace(/^#\s+/, ""))}</h2>`);
        } else if (/^[-*]\s+/.test(trimmed)) {
          if (!inList) {
            html.push('<ul class="md-ul">');
            inList = true;
          }
          html.push(`<li>${renderInline(trimmed.replace(/^[-*]\s+/, ""))}</li>`);
        } else {
          if (inList) {
            html.push("</ul>");
            inList = false;
          }
          html.push(`<p class="md-p">${renderInline(trimmed)}</p>`);
        }
      }
      if (inList) html.push("</ul>");
      return html.join("");
    })
    .join("");
}

export function renderColorizedDiff(rawDiff) {
  const txt = String(rawDiff ?? "");
  if (!txt.trim()) {
    return `<div class="muted-empty">(Diff boş)</div>`;
  }
  const lines = txt.split(/\r?\n/);
  const html = lines
    .map((ln) => {
      const esc = escapeHtml(ln || " ");
      let cls = "diff-line ctx";
      if (ln.startsWith("+++") || ln.startsWith("---") || ln.startsWith("diff ") || ln.startsWith("index ")) {
        cls = "diff-line meta";
      } else if (ln.startsWith("@@")) {
        cls = "diff-line hunk";
      } else if (ln.startsWith("+")) {
        cls = "diff-line add";
      } else if (ln.startsWith("-")) {
        cls = "diff-line del";
      }
      return `<div class="${cls}">${esc}</div>`;
    })
    .join("");
  return `<div class="diff-colorized">${html}</div>`;
}

export function attachCodeCopyHandlers(container) {
  container.querySelectorAll("[data-copy-code]").forEach((btn) => {
    if (btn.dataset.bound) return;
    btn.dataset.bound = "1";
    btn.addEventListener("click", async () => {
      const codeEl = btn.closest(".md-code-wrap")?.querySelector("code");
      if (!codeEl) return;
      try {
        await navigator.clipboard.writeText(codeEl.textContent || "");
        const prev = btn.textContent;
        btn.textContent = "Kopyalandi";
        setTimeout(() => {
          btn.textContent = prev;
        }, 1200);
      } catch {
        // Clipboard permission ignored silently on non-HTTPS LAN
      }
    });
  });
}
