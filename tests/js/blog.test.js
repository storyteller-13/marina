"use strict";

const { resetDom } = require("./helpers");

function jsonResponse(body, ok = true) {
  return Promise.resolve({
    ok,
    json: () => Promise.resolve(body),
    text: () => Promise.resolve(typeof body === "string" ? body : JSON.stringify(body)),
  });
}

beforeEach(() => {
  resetDom();
  jest.resetModules();
  require("../../public/js/blog-common.js"); // the pages load it before blog.js / blog-post.js
  window.fetch = jest.fn();
});

afterEach(() => {
  jest.restoreAllMocks();
});

test("helpers: assetUrl, escapeHtml, parseFrontMatter", () => {
  require("../../public/js/blog.js");
  const { assetUrl, escapeHtml } = window.MarinaBlog;
  const { parseFrontMatter } = globalThis; // shared helper from blog-common.js

  expect(assetUrl("/blog/posts.json")).toBe("http://localhost/blog/posts.json");
  expect(escapeHtml(`&<>"'`)).toBe("&amp;&lt;&gt;&quot;&#39;");
  expect(parseFrontMatter("hello")).toEqual({ meta: {}, body: "hello" });
  expect(parseFrontMatter("---\ntitle only")).toEqual({
    meta: {},
    body: "---\ntitle only",
  });
  const parsed = parseFrontMatter("---\r\n: skip\nnope\ntitle: Hi\n---\nbody");
  expect(parsed.meta).toEqual({ title: "Hi" });
  expect(parsed.body).toBe("body");

});

test("loadBlog and loadDrafts return when roots are missing", async () => {
  require("../../public/js/blog.js");
  await window.MarinaBlog.loadBlog();
  await window.MarinaBlog.loadDrafts();
  expect(window.fetch).not.toHaveBeenCalled();
});

test("loadBlog groups posts under their year heading", async () => {
  document.body.innerHTML = '<div id="blog-post-list"><p class="blog-year-empty">No posts yet.</p>'
    + '<div id="blog-post-list-2027"></div><div id="blog-post-list-2026"></div></div>';
  window.fetch.mockImplementation(() => jsonResponse([
    { slug: "new-year", title: "n", date: "2027; 01; 02" },
    { slug: "old-year", title: "o", date: "2026; 12; 30" },
    { slug: "undated", title: "u" },
    { slug: "older", title: "x", date: "2019; 01; 01" },
  ]));

  require("../../public/js/blog.js");
  await window.MarinaBlog.loadBlog();

  const slugsIn = (id) => [...document.querySelectorAll(`#${id} > .blog-line > a`)]
    .map((a) => a.getAttribute("href"));
  expect(slugsIn("blog-post-list-2027")).toEqual(["/blog/new-year.html"]);
  expect(slugsIn("blog-post-list-2026")).toEqual(["/blog/old-year.html", "/blog/undated.html"]);
  expect(slugsIn("blog-post-list")).toEqual(["/blog/older.html"]);
  expect(document.querySelector(".blog-year-empty")).toBeNull();
});

test("loadBlog keeps going without the empty-year message", async () => {
  document.body.innerHTML = '<div id="blog-post-list"><div id="blog-post-list-2027"></div></div>';
  window.fetch.mockImplementation(() => jsonResponse([{ slug: "a", title: "a", date: "2027; 01; 02" }]));

  require("../../public/js/blog.js");
  await window.MarinaBlog.loadBlog();

  expect(document.querySelectorAll("#blog-post-list-2027 .blog-line")).toHaveLength(1);
});

test("loadBlog renders the generated index order with one revalidating request", async () => {
  document.body.innerHTML = '<div id="blog-post-list"></div>';
  window.fetch.mockImplementation(() => jsonResponse([
    { slug: "10", title: "ten", date: "2020-01-01" },
    { slug: "2", title: "two", date: "2020-01-01" },
    { slug: "zeta", title: "z", date: "" },
    { slug: "alpha", title: "a", date: "" },
    { slug: "fresh", title: "Fresh <b>", date: "2024-01-01" },
    { slug: "untitled-post", date: "2018-01-01" },
    { slug: "semicolon-old", title: "old semi", date: "2026; 09; 06" },
    { slug: "semicolon-new", title: "new semi", date: "2026; 09; 16" },
  ]));

  require("../../public/js/blog.js");
  await window.MarinaBlog.loadBlog();

  // Titles and dates come from posts.json; the posts themselves are not downloaded.
  expect(window.fetch).toHaveBeenCalledTimes(1);
  expect(window.fetch).toHaveBeenCalledWith("http://localhost/blog/posts.json", { cache: "no-cache" });

  const hrefs = [...document.querySelectorAll(".blog-line-link")].map((a) => a.getAttribute("href"));
  // Newest first by date; equal dates keep the index order, undated posts go last.
  expect(hrefs).toEqual([
    "/blog/semicolon-new.html", "/blog/semicolon-old.html", "/blog/fresh.html",
    "/blog/10.html", "/blog/2.html", "/blog/untitled-post.html",
    "/blog/zeta.html", "/blog/alpha.html",
  ]);
  expect(document.body.innerHTML).toContain("Fresh &lt;b&gt;");
  expect(document.body.innerHTML).toContain("untitled post");

  window.fetch.mockResolvedValueOnce({
    ok: true,
    json: () => Promise.resolve({ not: "array" }),
  });
  await window.MarinaBlog.loadBlog();
  expect(document.getElementById("blog-post-list").textContent).toContain("Index response must be an array.");
});

test("loadBlog empty index, http error, and json throw", async () => {
  document.body.innerHTML = '<div id="blog-post-list"></div>';
  const root = () => document.getElementById("blog-post-list");

  window.fetch.mockResolvedValueOnce({
    ok: true,
    json: () => Promise.resolve([]),
  });
  require("../../public/js/blog.js");
  await window.MarinaBlog.loadBlog();
  expect(root().textContent).toContain("No posts yet.");

  window.fetch.mockResolvedValueOnce({ ok: false });
  await window.MarinaBlog.loadBlog();
  expect(root().querySelector(".blog-error")).not.toBeNull();

  window.fetch.mockResolvedValueOnce({
    ok: true,
    json: () => Promise.reject(new Error("boom")),
  });
  await window.MarinaBlog.loadBlog();
  expect(root().textContent).toContain("boom");

  window.fetch.mockResolvedValueOnce({
    ok: true,
    json: () => Promise.resolve([null]),
  });
  await window.MarinaBlog.loadBlog();
  expect(root().textContent).toContain("Technical Notes index contains an invalid entry.");

  window.fetch.mockResolvedValueOnce({
    ok: true,
    json: () => Promise.resolve([{ slug: "../unsafe", title: "unsafe" }]),
  });
  await window.MarinaBlog.loadBlog();
  expect(root().textContent).toContain("Technical Notes index contains an invalid entry.");
});

test("loadDrafts covers string entries, index fields, empty and errors", async () => {
  document.body.innerHTML = '<div id="blog-draft-list"></div>';
  const root = () => document.getElementById("blog-draft-list");

  window.fetch.mockImplementation(() => jsonResponse([
    "  listed draft  ",
    "   ",
    { slug: "alpha", title: "A", date: "2020-01-01", status: "" },
    { slug: "beta", title: "Beta", date: "2025-01-01", status: "editing" },
    { slug: "gamma", title: "G", date: "2024-01-01" },
    { slug: "untitled-draft" },
    { title: "no-slug" },
    { slug: "queued-one", title: "keep-draft", date: "2019-01-01", status: "queued" },
  ]));

  require("../../public/js/blog.js");
  await window.MarinaBlog.loadDrafts();
  expect(window.fetch).toHaveBeenCalledTimes(1);
  const text = root().textContent;
  expect(text).toContain("wip; listed draft");
  expect(text).toContain("untitled draft");
  expect(text).toContain("editing; Beta");
  expect(text).toContain("2020-01-01; A");
  expect(text).toContain("queued; keep-draft");
  expect(text.indexOf("Beta")).toBeLessThan(text.indexOf("G"));

  window.fetch.mockResolvedValueOnce({ ok: false });
  await window.MarinaBlog.loadDrafts();
  expect(root().textContent).toContain("Could not load drafts list.");

  window.fetch.mockResolvedValueOnce({
    ok: true,
    json: () => Promise.resolve({ not: "array" }),
  });
  await window.MarinaBlog.loadDrafts();
  expect(root().textContent).toContain("Index response must be an array.");

  window.fetch.mockResolvedValueOnce({
    ok: true,
    json: () => Promise.resolve([]),
  });
  await window.MarinaBlog.loadDrafts();
  expect(root().textContent).toContain("Nothing listed here yet.");

  window.fetch.mockResolvedValueOnce({
    ok: true,
    json: () => Promise.resolve(["   ", { title: "   " }]),
  });
  await window.MarinaBlog.loadDrafts();
  expect(root().textContent).toContain("Nothing listed here yet.");

  window.fetch.mockResolvedValueOnce({
    ok: true,
    json: () => Promise.resolve([null]),
  });
  await window.MarinaBlog.loadDrafts();
  expect(root().textContent).toContain("Drafts index contains an invalid entry.");

  window.fetch.mockResolvedValueOnce({
    ok: true,
    json: () => Promise.reject(new Error("draft-boom")),
  });
  await window.MarinaBlog.loadDrafts();
  expect(root().textContent).toContain("draft-boom");
});

test("DOMContentLoaded boots both loaders", async () => {
  document.body.innerHTML = '<div id="blog-post-list"></div><div id="blog-draft-list"></div>';
  window.fetch.mockResolvedValue({
    ok: true,
    json: () => Promise.resolve([]),
    text: () => Promise.resolve(""),
  });
  require("../../public/js/blog.js");
  window.dispatchEvent(new Event("DOMContentLoaded"));
  await new Promise((resolve) => setTimeout(resolve, 0));
  expect(window.fetch).toHaveBeenCalled();
});

test("titleWithKind colors the post type word and escapes the rest", () => {
  require("../../public/js/blog.js");
  const { titleWithKind } = window.MarinaBlog;

  expect(titleWithKind("📚 BOOK → A <b> Title")).toBe(
    '📚 <span class="blog-line-kind blog-line-kind-book">BOOK</span> → A &lt;b&gt; Title',
  );
  expect(titleWithKind("🏄‍♀️ REPORT → Evals")).toContain('class="blog-line-kind blog-line-kind-report">REPORT</span>');
  expect(titleWithKind("No type <here>")).toBe("No type &lt;here&gt;");
});
