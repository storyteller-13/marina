"use strict";

/* global assetUrl, escapeHtml, parseFrontMatter -- from blog-common.js, loaded first */

/** Emphasis inside a fragment that has already been escaped. */
function applyEmphasis(html) {
  return html
    .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
    .replace(/\*([^*]+)\*/g, "<em>$1</em>");
}

/** The studio's name, in capitals, gets the NULLSTAR rainbow and its triangle A (`.brand` in custom.css). */
function applyBrand(html) {
  return html.replace(/\bNULLSTAR\b/g, '<span class="brand">NULLST<span class="brand-a"><span>A</span></span>R</span>');
}

/**
 * Inline markdown -> HTML. Code spans, images and links are swapped for placeholders before
 * anything else runs, so their contents are never re-parsed: `a*b*` stays literal inside code,
 * and a `*` in a URL can't put <em> into an href.
 */
function parseInline(text) {
  // Slot tokens use a private-use character that is stripped from the input, so text can't forge one.
  const MARK = "\uE000";
  const slots = [];
  const slot = (html, raw = "") => `${MARK}${slots.push({ html, raw }) - 1}${MARK}`;
  const SLOT = new RegExp(`${MARK}(\\d+)${MARK}`, "g");
  const resolve = (html) => html.replace(SLOT, (_, n) => slots[Number(n)].html);
  const plain = (text) => text.replace(SLOT, (_, n) => slots[Number(n)].raw);

  let src = text.replaceAll(MARK, "");
  src = src.replace(/`([^`]+)`/g, (_, code) => slot(`<code>${escapeHtml(code)}</code>`, code));
  src = src.replace(/!\[([^\]]*)\]\(([^)]+)\)/g, (_, alt, imgSrc) =>
    slot(`<img src="${escapeHtml(imgSrc.trim())}" alt="${escapeHtml(plain(alt))}" loading="lazy" decoding="async">`));
  src = src.replace(/\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g, (_, label, href) =>
    slot(`<a target="_blank" rel="noopener noreferrer" href="${escapeHtml(href)}">${resolve(applyBrand(applyEmphasis(escapeHtml(label))))}</a>`));
  src = src.replace(/<br\s*\/?>/gi, () => slot("<br>"));

  return resolve(applyBrand(applyEmphasis(escapeHtml(src))));
}

/** A line holding only `<br>` tags: a spacer between blocks. */
const SPACER_LINE = /^(?:<br\s*\/?>\s*)+$/i;
const SPACER_HTML = '<div class="blog-spacer" aria-hidden="true"></div>';

/** The last line of the "our rules" disclaimer; the post summary goes right after it. */
const DISCLAIMER_MARKER = "living notes that I change as I fancy";

/** Heading text without markdown/html syntax: links and images keep their label, tags and emphasis marks are dropped. */
function plainHeadingText(text) {
  return text
    .replace(/!\[([^\]]*)\]\([^)]*\)/g, "$1")
    .replace(/\[([^\]]+)\]\([^)]*\)/g, "$1")
    .replace(/<[^>]+>/g, "")
    .replace(/[*_`]/g, "")
    .trim();
}

/** URL-safe id for a heading; keeps letters and digits in any script (e.g. japanese). */
function slugify(text) {
  return plainHeadingText(text)
    .toLowerCase()
    .replace(/[^\p{L}\p{N}]+/gu, "-")
    .replace(/^-+|-+$/g, "") || "section";
}

/**
 * Links to the post's main sections: the highest heading level after the disclaimer
 * that has at least two headings (some posts use # for parts, others start at ##).
 * Each one lists the headings exactly one level below it as indented subitems.
 */
function renderSummary(headings) {
  const levels = [...new Set(headings.map((h) => h.level))].sort((a, b) => a - b);
  const level = levels.find((l) => headings.filter((h) => h.level === l).length >= 2);
  if (!level) return "";

  const link = (h) => `<a href="#${h.id}">${escapeHtml(plainHeadingText(h.text))}</a>`;
  const sections = [];
  for (const h of headings) {
    if (h.level === level) sections.push({ heading: h, subitems: [] });
    else if (h.level === level + 1 && sections.length) sections.at(-1).subitems.push(h);
  }
  const items = sections
    .map(({ heading, subitems }) => {
      const nested = subitems.map((h) => `<li>${link(h)}</li>`).join("");
      return `<li>${link(heading)}${nested && `<ul>${nested}</ul>`}</li>`;
    })
    .join("");
  const label = escapeHtml("Summary");
  return [
    SPACER_HTML,
    `<nav class="post-summary" aria-label="${label}"><p><strong>${label}</strong></p><ul>${items}</ul></nav>`,
    SPACER_HTML,
  ].join("\n");
}

/** A list item line: indentation, marker ("-", "*" or "1."), text. */
const LIST_ITEM = /^(\s*)([-*]|\d+\.)\s+(.*)$/;

/**
 * Consume consecutive list item lines starting at `start`. Deeper-indented items nest
 * inside the item above them; a top-level item of the other list type ends the block.
 * Returns the HTML lines and the index of the first line after the block.
 */
function parseListBlock(lines, start) {
  const items = [];
  let i = start;
  while (i < lines.length) {
    const m = lines[i].match(LIST_ITEM);
    if (!m) break;
    const item = { indent: m[1].replace(/\t/g, "    ").length, ordered: /\d/.test(m[2]), text: m[3].trim() };
    if (items.length && item.indent <= items[0].indent && item.ordered !== items[0].ordered) break;
    items.push(item);
    i += 1;
  }

  // Render items[from, to) that sit at items[from]'s depth; anything deeper nests under the item above it.
  function render(from, to) {
    const parts = [];
    let k = from;
    while (k < to) {
      const item = items[k];
      let end = k + 1;
      while (end < to && items[end].indent > item.indent) end += 1;
      const nested = end > k + 1 ? render(k + 1, end).join("") : "";
      parts.push(`<li>${parseInline(item.text)}${nested}</li>`);
      k = end;
    }
    const tag = items[from].ordered ? "ol" : "ul";
    return [`<${tag}>`, ...parts, `</${tag}>`];
  }

  return { html: render(0, items.length), next: i };
}

/**
 * Poems sit between a ":::poem" line and a ":::" line. Unlike code fences they are prose: each line is
 * inline markdown, line breaks are kept, a blank line starts a new stanza, and a "— Author" line is the
 * attribution. Returns the HTML lines and the index of the first line after the block.
 */
const POEM_OPEN = ":::poem";
const POEM_CLOSE = ":::";

function parsePoemBlock(lines, start) {
  const stanzas = [[]];
  const attribution = [];
  let i = start + 1;
  while (i < lines.length && lines[i].trim() !== POEM_CLOSE) {
    const text = lines[i].trim();
    if (!text) {
      if (stanzas.at(-1).length) stanzas.push([]);
    } else if (/^(—|--)\s*/.test(text)) {
      attribution.push(text.replace(/^(—|--)\s*/, ""));
    } else {
      stanzas.at(-1).push(text);
    }
    i += 1;
  }

  const html = ['<div class="blog-poem">'];
  for (const stanza of stanzas.filter((s) => s.length)) {
    html.push(`<p class="blog-poem-stanza">${stanza.map(parseInline).join("<br>")}</p>`);
  }
  for (const name of attribution) {
    html.push(`<p class="blog-poem-attribution">— ${parseInline(name)}</p>`);
  }
  html.push("</div>");
  return { html, next: Math.min(i + 1, lines.length) };
}

/**
 * A P.S. note sits between a ":::ps" line and a ":::" line. It renders with the same markup as the P.S.
 * at the bottom of the blog list (aside.blog-ps), so every post's P.S. looks identical.
 */
const PS_OPEN = ":::ps";

/** How many P.S. blocks a post has, ignoring any that sit inside a code fence. */
function countPsBlocks(lines) {
  let count = 0;
  let inCode = false;
  for (const line of lines) {
    const trimmed = line.trim();
    if (trimmed.startsWith("```")) inCode = !inCode;
    else if (!inCode && trimmed === PS_OPEN) count += 1;
  }
  return count;
}

/** A single P.S. is labelled "P.S."; when a post has several they are numbered PS1, PS2, ... */
function parsePsBlock(lines, start, label) {
  const text = [];
  let i = start + 1;
  while (i < lines.length && lines[i].trim() !== POEM_CLOSE) {
    if (lines[i].trim()) text.push(lines[i].trim());
    i += 1;
  }
  const body = parseInline(text.join(" "));
  const html = [
    '<aside class="blog-ps" aria-label="P.S.">',
    `<p><span class="blog-ps-label">${label}</span> ${body}</p>`,
    "</aside>",
  ];
  return { html, next: Math.min(i + 1, lines.length) };
}

/**
 * An info box sits between a ":::info Title" line and a ":::" line. Its body is ordinary post markdown
 * (bullets, code, emoji lists), rendered by markdownToHtml; a ":::" inside a code fence does not close it.
 */
const INFO_OPEN = /^:::info(?:\s+(.*))?$/;

function parseInfoBlock(lines, start, title) {
  const body = [];
  let inCode = false;
  let i = start + 1;
  while (i < lines.length && (inCode || lines[i].trim() !== POEM_CLOSE)) {
    if (lines[i].trim().startsWith("```")) inCode = !inCode;
    body.push(lines[i]);
    i += 1;
  }
  const label = title ? title.trim() : "Info";
  const html = [
    `<aside class="blog-info" aria-label="${escapeHtml(plainHeadingText(label))}">`,
    `<p class="blog-info-title"><span class="blog-info-icon" aria-hidden="true">🔎</span>${parseInline(label)}</p>`,
    markdownToHtml(body.join("\n")),
    "</aside>",
  ];
  return { html, next: Math.min(i + 1, lines.length) };
}

/** A line that starts with an emoji number: 0️⃣ to 9️⃣ (keycaps) or 🔟. */
const EMOJI_NUMBER = /^((?:[0-9]️?⃣)|\u{1F51F})\s*(.*)$/u;

/**
 * Paragraph lines -> HTML blocks. Lines starting with an emoji number become an emoji list
 * (ol.emoji-list), each item's number in its own column so wrapped text lines up; a line that
 * follows an item without a number of its own continues that item. Other lines stay a paragraph,
 * with the author's line breaks kept.
 */
function renderParagraphLines(lines, nested) {
  const blocks = [];
  let para = [];
  let items = null;
  const flushPara = () => {
    if (para.length) blocks.push(`<p>${parseInline(para.join("\n")).replace(/\n/g, "<br>")}</p>`);
    para = [];
  };
  const flushItems = () => {
    if (!items) return;
    const cls = nested && !blocks.length ? "emoji-list emoji-list--nested" : "emoji-list";
    const lis = items.map(({ num, text }) =>
      `<li><span class="emoji-list-num">${num}</span><span class="emoji-list-text">${parseInline(text.join("\n")).replace(/\n/g, "<br>")}</span></li>`);
    blocks.push(`<ol class="${cls}">`, ...lis, "</ol>");
    items = null;
  };
  for (const line of lines) {
    const m = line.match(EMOJI_NUMBER);
    if (m) {
      flushPara();
      items = items || [];
      items.push({ num: m[1], text: [m[2]] });
    } else if (items) {
      items.at(-1).text.push(line);
    } else {
      para.push(line);
    }
  }
  flushPara();
  flushItems();
  return blocks;
}

function markdownToHtml(markdown) {
  const lines = markdown.replace(/\r\n/g, "\n").split("\n");
  const out = [];
  let i = 0;
  let inCode = false;
  const headings = [];
  const usedIds = new Map();
  let summaryAt = -1;
  const psCount = countPsBlocks(lines);
  let psSeen = 0;

  function uniqueId(text) {
    const base = slugify(text);
    const count = usedIds.get(base) || 0;
    usedIds.set(base, count + 1);
    return count ? `${base}-${count + 1}` : base;
  }

  function splitTableRow(row) {
    const trimmedRow = row.trim();
    if (!trimmedRow.startsWith("|") || !trimmedRow.endsWith("|")) {
      return null;
    }
    return trimmedRow
      .slice(1, -1)
      .split("|")
      .map((cell) => cell.trim());
  }

  while (i < lines.length) {
    const line = lines[i];
    const trimmed = line.trim();

    if (trimmed.startsWith("```")) {
      if (!inCode) {
        const codeLang = trimmed.slice(3).trim();
        const cls = codeLang ? ` class="language-${escapeHtml(codeLang)}"` : "";
        out.push(`<pre><code${cls}>`);
        inCode = true;
      } else {
        out.push("</code></pre>");
        inCode = false;
      }
      i += 1;
      continue;
    }

    if (inCode) {
      out.push(escapeHtml(line));
      i += 1;
      continue;
    }

    if (!trimmed) {
      i += 1;
      continue;
    }

    if (SPACER_LINE.test(trimmed)) {
      out.push(SPACER_HTML);
      i += 1;
      continue;
    }

    if (trimmed === PS_OPEN) {
      psSeen += 1;
      const label = psCount > 1 ? `PS${psSeen}` : "P.S.";
      const ps = parsePsBlock(lines, i, label);
      out.push(...ps.html);
      i = ps.next;
      continue;
    }

    const infoOpen = trimmed.match(INFO_OPEN);
    if (infoOpen) {
      const info = parseInfoBlock(lines, i, infoOpen[1]);
      out.push(...info.html);
      i = info.next;
      continue;
    }

    if (trimmed === POEM_OPEN) {
      const poem = parsePoemBlock(lines, i);
      out.push(...poem.html);
      i = poem.next;
      continue;
    }

    if (/^#{1,6}\s+/.test(trimmed)) {
      const level = trimmed.match(/^#+/)[0].length;
      const text = trimmed.replace(/^#{1,6}\s+/, "");
      const id = uniqueId(text);
      if (summaryAt !== -1) headings.push({ level, id, text });
      out.push(`<h${level} id="${escapeHtml(id)}">${parseInline(text)}</h${level}>`);
      i += 1;
      continue;
    }

    if (/^>\s+/.test(trimmed)) {
      const quote = trimmed.replace(/^>\s+/, "");
      out.push(`<blockquote><p>${parseInline(quote)}</p></blockquote>`);
      i += 1;
      continue;
    }

    if (LIST_ITEM.test(line)) {
      const block = parseListBlock(lines, i);
      out.push(...block.html);
      i = block.next;
      continue;
    }

    if (/^---+$/.test(trimmed)) {
      out.push("<hr>");
      i += 1;
      continue;
    }

    const standaloneImage = trimmed.match(/^!\[([^\]]*)\]\(([^)]+)\)\s*$/);
    if (standaloneImage) {
      const alt = standaloneImage[1];
      const src = standaloneImage[2].trim();
      out.push(`<p><img src="${escapeHtml(src)}" alt="${escapeHtml(alt)}" loading="lazy" decoding="async"></p>`);
      i += 1;
      continue;
    }

    const headerCells = splitTableRow(trimmed);
    const separatorLine = i + 1 < lines.length ? lines[i + 1].trim() : "";
    const separatorCells = splitTableRow(separatorLine);
    const isTableSeparator = separatorCells && separatorCells.length === headerCells?.length
      && separatorCells.every((cell) => /^:?-{3,}:?$/.test(cell));

    if (headerCells && isTableSeparator) {
      out.push("<table>");
      out.push("<thead><tr>");
      for (const cell of headerCells) out.push(`<th>${parseInline(cell)}</th>`);
      out.push("</tr></thead>");

      i += 2; // skip header + separator
      const bodyRows = [];
      while (i < lines.length) {
        const rowCells = splitTableRow(lines[i].trim());
        if (!rowCells || rowCells.length !== headerCells.length) break;
        bodyRows.push(rowCells);
        i += 1;
      }

      if (bodyRows.length) {
        out.push("<tbody>");
        for (const row of bodyRows) {
          out.push("<tr>");
          for (const cell of row) out.push(`<td>${parseInline(cell)}</td>`);
          out.push("</tr>");
        }
        out.push("</tbody>");
      }
      out.push("</table>");
      continue;
    }

    // An emoji list right under a bullet that leads into it (ends in ":") is indented with that bullet's text.
    const before = lines.slice(0, i).reverse().find((l) => l.trim());
    const underLeadIn = Boolean(before && LIST_ITEM.test(before) && before.trim().endsWith(":"));
    const paragraphLines = [trimmed];
    i += 1;
    while (
      i < lines.length &&
      lines[i].trim() &&
      !SPACER_LINE.test(lines[i].trim()) &&
      !/^(#{1,6}\s+|>\s+|(-|\*)\s+|\d+\.\s+|```|:::|---+$)/.test(lines[i].trim())
    ) {
      paragraphLines.push(lines[i].trim());
      i += 1;
    }
    out.push(...renderParagraphLines(paragraphLines, underLeadIn));
    if (summaryAt === -1 && paragraphLines.some((l) => l.includes(DISCLAIMER_MARKER))) {
      summaryAt = out.length;
    }
  }

  if (inCode) out.push("</code></pre>");
  if (summaryAt !== -1) {
    const summary = renderSummary(headings);
    if (summary) out.splice(summaryAt, 0, summary);
  }
  return out.join("\n");
}

async function copyToClipboard(text) {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    try {
      const ta = document.createElement("textarea");
      ta.value = text;
      ta.setAttribute("readonly", "");
      ta.style.position = "fixed";
      ta.style.left = "-9999px";
      document.body.appendChild(ta);
      ta.select();
      const ok = document.execCommand("copy");
      document.body.removeChild(ta);
      return ok;
    } catch {
      return false;
    }
  }
}

function enhanceCodeBlocks(root) {
  if (!root) {
    return;
  }
  root.querySelectorAll("pre").forEach((pre) => {
    if (pre.closest(".blog-code-wrap")) {
      return;
    }
    const code = pre.querySelector("code");
    if (!code) {
      return;
    }

    // The markdown renderer leaves a newline on each side of the code; it would show as a blank line.
    code.textContent = code.textContent.replace(/^\n|\n$/g, "");

    const wrap = document.createElement("div");
    wrap.className = "blog-code-wrap";
    const toolbar = document.createElement("div");
    toolbar.className = "blog-code-toolbar";

    const langMatch = code.className.match(/language-(\S+)/);
    let lang = langMatch ? langMatch[1] : "";

    // Colour the code (code-highlight.js): by its fence tag, or by detecting Python / TypeScript / ... when
    // untagged. Emoji tags (notes, math) and unknown tags stay plain. The detected language becomes the label.
    const highlighter = globalThis.MarinaHighlight;
    if (highlighter) {
      const kind = lang ? highlighter.normalizeLanguage(lang) : highlighter.detectLanguage(code.textContent);
      if (kind) {
        code.innerHTML = highlighter.highlightCode(code.textContent, kind);
        code.classList.add("blog-code-highlighted");
        lang = lang || kind;
      }
    }

    if (lang) {
      const label = document.createElement("span");
      label.className = "blog-code-lang";
      label.textContent = lang;
      toolbar.append(label);
    }

    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "blog-code-copy";
    btn.setAttribute("aria-label", "Copy code to clipboard");
    btn.textContent = "Copy";

    btn.addEventListener("click", async () => {
      const ok = await copyToClipboard(code.textContent);
      btn.textContent = ok ? "Copied!" : "Copy failed";
      setTimeout(() => {
        btn.textContent = "Copy";
      }, 2200);
    });

    toolbar.append(btn);
    pre.parentNode.insertBefore(wrap, pre);
    wrap.append(toolbar, pre);
  });
}

/** Posts render after page load, so a shared #section link has to be scrolled to by hand. */
function scrollToHashTarget() {
  const id = decodeURIComponent(window.location.hash.slice(1));
  if (!id) return;
  const target = document.getElementById(id);
  if (target) target.scrollIntoView();
}

/** "2026; 11; 6" or "2026-11-06" -> "2026-11-06" (for <time datetime>), or "" if unparseable. */
function isoDate(date) {
  const m = date.trim().match(/^(\d{4})[;\-/]\s*(\d{1,2})[;\-/]\s*(\d{1,2})$/);
  return m ? `${m[1]}-${m[2].padStart(2, "0")}-${m[3].padStart(2, "0")}` : "";
}

/** Show the post's date under its title, written as in the front matter; hide the line when there is none. */
function renderPostDate(dateRoot, date) {
  if (!dateRoot) return;
  const time = dateRoot.querySelector("time");
  const text = (date || "").trim();
  time.textContent = text;
  const iso = isoDate(text);
  if (iso) time.setAttribute("datetime", iso);
  else time.removeAttribute("datetime");
  dateRoot.hidden = !text;
}

async function loadPost() {
  // Generated per-post pages (blog/<slug>.html) name their post in a meta tag; pages/post.html takes ?post=.
  const slug = document.querySelector('meta[name="post-slug"]')?.content
    || new URLSearchParams(window.location.search).get("post");
  const titleRoot = document.getElementById("post-title");
  const subtitleRoot = document.getElementById("post-subtitle");
  const contentRoot = document.getElementById("post-content");
  const articleRoot = titleRoot?.closest(".blog-post-page");

  if (!slug || !titleRoot || !subtitleRoot || !contentRoot) {
    if (contentRoot) contentRoot.innerHTML = `<p>${"Missing post slug."}</p>`;
    return;
  }

  // Generated post pages are fully rendered at build time; keep the fetch fallback for /pages/post.html?post=.
  if (contentRoot.dataset.rendered === "true") {
    enhanceCodeBlocks(contentRoot);
    scrollToHashTarget();
    return;
  }

  const mdPath = assetUrl(`blog/posts/${encodeURIComponent(slug)}.md`);

  try {
    // "no-cache": revalidate (ETag) on each visit rather than re-download the post.
    const postResponse = await fetch(mdPath, { cache: "no-cache" });
    if (!postResponse.ok) {
      throw new Error("Could not load post content.");
    }
    const markdown = await postResponse.text();
    const { meta, body } = parseFrontMatter(markdown);

    titleRoot.textContent = meta.title || slug.replace(/-/g, " ");
    document.title = `${titleRoot.textContent} · Marina von Steinkirch`;
    renderPostDate(document.getElementById("post-date"), meta.date);
    subtitleRoot.textContent = meta.subtitle || "";
    subtitleRoot.style.display = meta.subtitle ? "block" : "none";
    if (articleRoot) {
      articleRoot.classList.toggle("blog-post-page--no-subtitle", !meta.subtitle);
    }
    contentRoot.innerHTML = markdownToHtml(body);
    enhanceCodeBlocks(contentRoot);
    scrollToHashTarget();
  } catch (error) {
    contentRoot.innerHTML = `<p class="blog-error">${escapeHtml(error.message)}</p>`;
  }
}

window.addEventListener("DOMContentLoaded", loadPost);

globalThis.MarinaBlogPost = {
  assetUrl,
  escapeHtml,
  parseInline,
  parseFrontMatter,
  markdownToHtml,
  plainHeadingText,
  slugify,
  renderSummary,
  scrollToHashTarget,
  copyToClipboard,
  enhanceCodeBlocks,
  isoDate,
  renderPostDate,
  loadPost,
};
