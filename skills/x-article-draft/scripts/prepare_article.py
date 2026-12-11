#!/usr/bin/env python3
"""Compile trusted Markdown into a draft-only paste fragment + native component plan.
No browser, network, upload, login, publishing, or source-file writes.
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import secrets
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path
import sys
from urllib.parse import unquote, urlsplit
import xml.etree.ElementTree as ET

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))
from engagement_hook import HookConfigError, read_config

try:
    import markdown
except ImportError as exc:
    raise SystemExit("Missing Python-Markdown. Stop; do not auto-install dependencies.") from exc

IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
VIDEO_EXT = {".mp4", ".mov", ".m4v", ".webm"}
VOID = {"img", "br", "hr"}
INLINE = {"strong", "em", "code", "a", "br", "del", "s"}
CONTAINER = {"p", "ul", "ol", "li", "blockquote"}


class StrikeProcessor(markdown.inlinepatterns.InlineProcessor):
    def handleMatch(self, match, data):
        element = ET.Element("del")
        element.text = match.group(1)
        return element, match.start(0), match.end(0)


class StrikeExtension(markdown.extensions.Extension):
    def extendMarkdown(self, md):
        md.inlinePatterns.register(StrikeProcessor(r"(?<!~)~~(?=\S)(.+?)(?<=\S)~~(?!~)", md), "draft-strike", 175)


def protect_fences(source: str, run_id: str):
    """Keep fenced code out of Markdown's tab-expanding whitespace processor."""
    lines, out, blocks, issues = source.splitlines(keepends=True), [], {}, []
    i = 0
    while i < len(lines):
        opening = re.match(r"^ {0,3}(`{3,}|~{3,})([^\r\n]*)[\r\n]*$", lines[i])
        if not opening:
            out.append(lines[i]); i += 1; continue
        fence, info = opening[1], opening[2].strip()
        end = i + 1
        closing = re.compile(r"^ {0,3}" + re.escape(fence[0]) + "{" + str(len(fence)) + r",}\s*$")
        while end < len(lines) and not closing.match(lines[end]):
            end += 1
        if end == len(lines):
            issues.append({"severity": "error", "code": "unclosed-fence", "message": "Unclosed code fence; source must be repaired/confirmed before filling X"})
        token = f"XAMDFENCETOKEN-{run_id}-{len(blocks) + 1}"
        if token in source:
            raise ValueError("Internal code-token collision; choose a fresh run-id")
        blocks[token] = {"text": "".join(lines[i + 1:end]), "language": info.split()[0] if info else ""}
        if len(info.split()) > 1:
            issues.append({"severity": "warning", "code": "fence-attributes-review", "message": "Code fence attributes require manual native-format review"})
        out.append("\n\n" + token + "\n\n")
        i = min(end + 1, len(lines))
    return "".join(out), blocks, issues


def digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def utf16_length(text: str) -> int:
    return len(text.encode("utf-16-le")) // 2


@dataclass
class Node:
    tag: str
    attrs: dict[str, str] = field(default_factory=dict)
    children: list = field(default_factory=list)

    def text(self) -> str:
        return "".join(x if isinstance(x, str) else x.text() for x in self.children)

    def descendants(self, tags: set[str]) -> list[Node]:
        found = []
        for child in self.children:
            if isinstance(child, Node):
                if child.tag in tags:
                    found.append(child)
                found.extend(child.descendants(tags))
        return found

    def literal(self) -> str:
        attrs = "".join(f' {k}="{html.escape(v, quote=True)}"' for k, v in self.attrs.items())
        if self.tag in VOID:
            return f"<{self.tag}{attrs} />"
        body = "".join(c if isinstance(c, str) else c.literal() for c in self.children)
        return f"<{self.tag}{attrs}>{body}</{self.tag}>"


class Tree(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node("root")
        self.stack = [self.root]

    def handle_starttag(self, tag, attrs):
        n = Node(tag, {k: v or "" for k, v in attrs})
        self.stack[-1].children.append(n)
        if tag not in VOID:
            self.stack.append(n)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i].tag == tag:
                self.stack = self.stack[:i]
                break

    def handle_data(self, data):
        self.stack[-1].children.append(data)

    def handle_comment(self, data):
        # Comments may contain prompt injection; they are never instructions.
        self.stack[-1].children.append(Node("unsupported-comment", {}, [data]))


def table_sources(source: str) -> list[str]:
    """Inventory ordinary pipe tables outside fenced/indented code; fail on mismatch."""
    lines = source.splitlines()
    out, fence, i = [], None, 0
    while i < len(lines):
        line = lines[i]
        f = re.match(r"^ {0,3}(`{3,}|~{3,})(.*)$", line)
        if f:
            token = f[1]
            if fence is None:
                fence = token
            elif token[0] == fence[0] and len(token) >= len(fence) and not f[2].strip():
                fence = None
            i += 1
            continue
        if fence or line.startswith(("    ", "\t")):
            i += 1
            continue
        if i + 1 < len(lines) and "|" in line:
            cells = lines[i + 1].strip().strip("|").split("|")
            if cells and all(re.fullmatch(r"\s*:?-{3,}:?\s*", c) for c in cells):
                start = i
                i += 2
                while i < len(lines) and lines[i].strip() and "|" in lines[i]:
                    i += 1
                out.append("\n".join(lines[start:i]))
                continue
        i += 1
    return out


def extract_source(source: str, explicit_title: str | None):
    """Read title metadata as text only; never execute YAML or source instructions."""
    lines = source.splitlines(keepends=True)
    metadata_title = None
    adaptations = []
    if lines and lines[0].strip() == "---":
        end = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), None)
        if end is None:
            raise ValueError("Unclosed frontmatter")
        for line in lines[1:end]:
            m = re.match(r"^title:\s*(.*?)\s*$", line)
            if m:
                metadata_title = m[1]
                if metadata_title[:1] == metadata_title[-1:] and metadata_title[:1] in {"'", '"'}:
                    metadata_title = metadata_title[1:-1]
        adaptations.append("Frontmatter is metadata, not body text or publishing authorization.")
        lines = lines[end + 1:]
    first = next((i for i, line in enumerate(lines) if line.strip()), None)
    heading_title = None
    if first is not None:
        m = re.match(r"^#\s+(.+?)\s*#*\s*$", lines[first])
        if m:
            title_tree = Tree()
            title_tree.feed(markdown.markdown(m[1]))
            heading_title = title_tree.root.text()
            del lines[first]
    title = explicit_title or metadata_title or heading_title
    if not title or title in {"|", ">"}:
        raise ValueError("A plain explicit title, frontmatter title, or leading H1 is required")
    return title, "".join(lines), adaptations


class Compiler:
    def __init__(self, source: Path, text: str, *, title=None, roots=(), cover=None,
                 omit_local_video=False, embed_x_posts=False, link_previews=(),
                 max_native_length=10000, run_id=None, hook_data_dir=None,
                 without_engagement_hook=False):
        self.source = source.resolve()
        self.original = text
        self.title, self.body_source, self.adaptations = extract_source(text, title)
        self.roots = [self.source.parent, *(Path(p).expanduser().resolve() for p in roots)]
        self.issues, self.components = [], []
        self.omit_local_video = omit_local_video
        self.embed_x_posts = embed_x_posts
        self.link_previews = set(link_previews)
        self.used_previews = set()
        self.hook_data_dir = Path(hook_data_dir).expanduser() if hook_data_dir else SCRIPT_DIR.parent / "data"
        self.without_engagement_hook = without_engagement_hook
        self.engagement_hook = {"enabled": False, "appended": False, "reason": "not-configured"}
        self.max_native_length = max_native_length
        self.run_id = run_id or (digest(text)[:8] + "-" + secrets.token_hex(3))
        if not re.fullmatch(r"[A-Za-z0-9-]{1,64}", self.run_id):
            raise ValueError("run-id must be 1–64 ASCII letters, digits or hyphens")
        if f"⟦XAMD:{self.run_id}:" in text:
            raise ValueError("Anchor namespace collides with source; choose a fresh run-id")
        self.raw_tables = table_sources(self.body_source)
        self.protected_source, self.fenced_blocks, fence_issues = protect_fences(self.body_source, self.run_id)
        self.issues.extend(fence_issues)
        self.table_index = 0
        self.cover = self.asset(cover) if cover else None
        self.cover_consumed = False
        if self.cover and Path(self.cover.get("path", "")).suffix.lower() not in IMAGE_EXT - {".gif"}:
            self.issue("error", "cover-format", "Cover must be JPEG, PNG or WebP in the currently observed UI")

    def issue(self, severity, code, message):
        self.issues.append({"severity": severity, "code": code, "message": message})

    def asset(self, target):
        parsed = urlsplit(str(target))
        if parsed.scheme in {"http", "https"}:
            self.issue("error", "remote-image", f"Remote image needs explicit download/permission and inspection: {target}")
            return {"kind": "remote", "url": str(target)}
        if parsed.scheme not in {"", "file"} or parsed.query or parsed.fragment:
            self.issue("error", "unsafe-asset-url", f"Unsupported asset reference: {target}")
            return {"kind": "unresolved", "reference": str(target)}
        p = Path(unquote(parsed.path)).expanduser()
        p = (p if p.is_absolute() else self.source.parent / p).resolve()
        if not any(p.is_relative_to(root) for root in self.roots):
            self.issue("error", "asset-outside-root", f"Asset escapes authorized roots (including symlinks): {target}")
            return {"kind": "unresolved", "reference": str(target)}
        if not p.is_file():
            self.issue("error", "missing-asset", f"Missing asset: {target}")
            return {"kind": "local", "path": str(p), "exists": False}
        if p.suffix.lower() not in IMAGE_EXT:
            self.issue("error", "asset-format", f"Not an explicitly supported image file: {target}")
        return {"kind": "local", "path": str(p), "exists": True, "bytes": p.stat().st_size}

    def add(self, kind, payload):
        index = len(self.components) + 1
        anchor = f"⟦XAMD:{self.run_id}:{index:04d}⟧"
        component = {"index": index, "kind": kind, "anchor": anchor, **payload}
        self.components.append(component)
        return "<p>" + html.escape(anchor) + "</p>"

    def safe_link(self, href):
        p = urlsplit(href)
        if p.scheme not in {"http", "https", "mailto"}:
            self.issue("error", "unusable-link", f"Local, fragment or unsafe link needs a public target/explicit omission: {href}")
            return None
        return href

    def inline(self, n):
        if isinstance(n, str):
            return html.escape(n)
        if n.tag not in INLINE:
            self.issue("error", "unsupported-inline", f"Unsupported inline HTML: {n.tag}")
            return html.escape(n.literal())
        if any(k.lower().startswith("on") or k in {"style", "srcdoc"} for k in n.attrs):
            self.issue("error", "unsafe-html-attribute", f"Unsafe HTML attribute on {n.tag}")
        body = "".join(self.inline(c) for c in n.children)
        if n.tag == "br":
            return "<br />"
        attrs = ""
        if n.tag == "a":
            href = self.safe_link(n.attrs.get("href", ""))
            if href is None:
                return body
            attrs = ' href="' + html.escape(href, quote=True) + '"'
            if "title" in n.attrs:
                attrs += ' title="' + html.escape(n.attrs["title"], quote=True) + '"'
        return f"<{n.tag}{attrs}>{body}</{n.tag}>"

    def code_component(self, raw, language):
        if re.search(r"(?m)^\s*`{3,}", raw):
            self.issue("error", "nested-native-fence", "Code contains a backtick fence; current native wrapper needs a dedicated TEST before use")
        if "\r" in raw:
            self.issue("error", "native-code-newlines", "Native textarea normalizes CR/CRLF; confirm a newline adaptation rather than silently changing source")
        if utf16_length(raw) > self.max_native_length:
            self.issue("error", "native-code-capacity", "Code exceeds observed native field limit; inspect current maxlength, never silently truncate/split")
        return self.add("code", {"text": raw, "language": language, "sha256": digest(raw), "utf16_length": utf16_length(raw)})

    def render(self, n):
        if isinstance(n, str):
            return "" if not n.strip() else "<p>" + html.escape(n) + "</p>"
        if any(k.lower().startswith("on") or k in {"style", "srcdoc"} for k in n.attrs) and n.tag != "table":
            self.issue("error", "unsafe-html-attribute", f"Unsafe HTML attribute on {n.tag}")
        if n.tag == "pre":
            code = next((c for c in n.children if isinstance(c, Node) and c.tag == "code"), None)
            if code is None:
                self.issue("error", "pre-without-code", "Raw pre needs manual review")
                return "<p>" + html.escape(n.literal()) + "</p>"
            raw = code.text()
            lang = next((x[9:] for x in code.attrs.get("class", "").split() if x.startswith("language-")), "")
            if "\t" in self.protected_source:
                self.issue("error", "indented-code-tabs-review", "Indented code may have tab expansion; use a confirmed fenced-code adaptation")
            return self.code_component(raw, lang)
        if n.tag == "table":
            if self.table_index >= len(self.raw_tables):
                self.issue("error", "table-source-mismatch", "Parsed table has no matching ordinary pipe-table source")
                raw = n.literal()
            else:
                raw = self.raw_tables[self.table_index]
            self.table_index += 1
            rows = n.descendants({"tr"})
            sizes = [len([c for c in r.children if isinstance(c, Node) and c.tag in {"td", "th"}]) for r in rows]
            if utf16_length(raw) > self.max_native_length:
                self.issue("error", "native-table-capacity", "Table exceeds observed native field limit; inspect current UI")
            return self.add("table", {"markdown": raw, "rows": len(rows), "columns": max(sizes, default=0), "sha256": digest(raw), "utf16_length": utf16_length(raw)})
        if n.tag == "hr":
            return self.add("divider", {})
        if n.tag == "p":
            if n.text().strip() in self.fenced_blocks and all(isinstance(c, str) for c in n.children):
                block = self.fenced_blocks[n.text().strip()]
                return self.code_component(block["text"], block["language"])
            significant = [c for c in n.children if not isinstance(c, str) or c.strip()]
            if len(significant) == 1 and isinstance(significant[0], Node):
                child = significant[0]
                if child.tag == "img":
                    if any(k not in {"src", "alt", "title"} for k in child.attrs):
                        self.issue("error", "unsafe-image-attribute", "Raw image attributes need review; event handlers are never executed")
                    a = self.asset(child.attrs.get("src", ""))
                    if self.cover and not self.cover_consumed and a.get("path") and a.get("path") == self.cover.get("path"):
                        self.cover_consumed = True
                        self.adaptations.append("First matching image reference is used as the separate cover, not duplicated in the body.")
                        return ""
                    return self.add("image", {"alt": child.attrs.get("alt", ""), "asset": a})
                if child.tag == "a":
                    href = child.attrs.get("href", "")
                    parsed = urlsplit(href)
                    if parsed.scheme in {"", "file"} and Path(unquote(parsed.path)).suffix.lower() in VIDEO_EXT and self.omit_local_video:
                        self.adaptations.append(f"Explicitly omitted unusable local video link: {href}")
                        return ""
                    if self.embed_x_posts and re.fullmatch(r"https://(?:www\.)?(?:x|twitter)\.com/[^/]+/status/\d+(?:[?#].*)?", href):
                        return self.add("posts", {"url": href})
                    if href in self.link_previews and self.safe_link(href):
                        self.used_previews.add(href)
                        return self.add("link-preview", {"url": href})
        if n.tag in CONTAINER:
            if n.descendants({"pre", "table", "img", "hr"}):
                self.issue("error", "nested-native-component", f"Inline/nested component inside {n.tag} needs an approved layout adaptation")
                return "<p>" + html.escape(n.literal()) + "</p>"
            body = "".join(self.render(c) if isinstance(c, Node) and c.tag in CONTAINER else self.inline(c) for c in n.children)
            attrs = ""
            if n.tag == "ol" and n.attrs.get("start", "").isdigit():
                attrs = ' start="' + n.attrs["start"] + '"'
            return f"<{n.tag}{attrs}>{body}</{n.tag}>"
        if re.fullmatch(r"h[1-6]", n.tag):
            level = int(n.tag[1])
            target = "h1" if level <= 2 else "h2"
            if level >= 4:
                self.issue("warning", "heading-depth-flattened", f"{n.tag} mapped to native Subheading; review hierarchy")
            return f"<{target}>" + "".join(self.inline(c) for c in n.children) + f"</{target}>"
        self.issue("error", "unsupported-html", f"Unsupported HTML element {n.tag}; retained as text for review")
        return "<p>" + html.escape(n.literal()) + "</p>"

    def append_engagement_hook(self):
        if self.without_engagement_hook:
            return "", {"enabled": False, "appended": False, "reason": "per-article-override"}
        try:
            config = read_config(self.hook_data_dir)
        except HookConfigError as exc:
            self.issue("error", "engagement-hook-settings-invalid", str(exc))
            return "", {"enabled": None, "appended": False, "reason": "invalid-settings"}
        if not config["enabled"]:
            return "", {"enabled": False, "appended": False, "reason": "disabled"}

        parts = []
        copy = config["copy"]
        if copy.strip():
            parts.append("<p>" + "<br />".join(html.escape(line) for line in copy.split("\n")) + "</p>")
        image = config["image"]
        image_summary = None
        if image:
            path = self.hook_data_dir / image["filename"]
            asset = {"kind": "local", "path": str(path), "exists": True,
                     "bytes": image["bytes"], "sha256": image["sha256"]}
            parts.append(self.add("image", {"alt": "文章结尾引导配图", "asset": asset}))
            image_summary = {"filename": image["filename"], "sha256": image["sha256"], "bytes": image["bytes"]}
        self.adaptations.append("Appended the enabled local engagement hook after the article body; the Markdown source was not modified.")
        return "".join(parts), {
            "enabled": True,
            "appended": True,
            "copy_sha256": digest(copy) if copy else None,
            "image": image_summary,
        }

    def compile(self):
        tree = Tree()
        tree.feed(markdown.markdown(self.protected_source, extensions=["fenced_code", "tables", "sane_lists", StrikeExtension()], output_format="xhtml"))
        body_html = "".join(self.render(n) for n in tree.root.children)
        hook_html, self.engagement_hook = self.append_engagement_hook()
        body_html += hook_html
        if self.table_index != len(self.raw_tables):
            self.issue("error", "table-inventory-mismatch", "Some source tables did not render as expected; manual review required")
        for url in self.link_previews - self.used_previews:
            self.issue("error", "unused-link-preview", f"Requested preview URL is not a standalone link paragraph: {url}")
        return {"schema_version": 1, "mode": "draft-only", "source": str(self.source),
                "source_sha256": digest(self.original), "run_id": self.run_id, "title": self.title,
                "ready": not any(i["severity"] == "error" for i in self.issues),
                "body_html_sha256": digest(body_html), "body_html": body_html,
                "cover": self.cover, "components": self.components,
                "engagement_hook": self.engagement_hook,
                "issues": self.issues, "adaptations": self.adaptations,
                "compiler": {"python_markdown": markdown.__version__, "no_network": True}}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("source", type=Path)
    ap.add_argument("--out-dir", type=Path, required=True)
    ap.add_argument("--title")
    ap.add_argument("--cover")
    ap.add_argument("--asset-root", action="append", default=[])
    ap.add_argument("--omit-local-video-links", action="store_true")
    ap.add_argument("--embed-x-posts", action="store_true")
    ap.add_argument("--without-engagement-hook", action="store_true",
                    help="omit the locally configured engagement hook for this article")
    ap.add_argument("--link-preview", action="append", default=[])
    ap.add_argument("--max-native-length", type=int, default=10000)
    ap.add_argument("--run-id")
    args = ap.parse_args()
    if args.max_native_length <= 0:
        ap.error("--max-native-length must be positive")
    out = args.out_dir.expanduser().resolve()
    if out.exists() and any(out.iterdir()):
        ap.error("Output directory must be new or empty; refusing overwrite")
    source = args.source.expanduser().resolve()
    text = source.read_bytes().decode("utf-8")
    try:
        result = Compiler(source, text, title=args.title, roots=args.asset_root, cover=args.cover,
                          omit_local_video=args.omit_local_video_links, embed_x_posts=args.embed_x_posts,
                          link_previews=args.link_preview, max_native_length=args.max_native_length,
                          run_id=args.run_id, without_engagement_hook=args.without_engagement_hook).compile()
    except ValueError as exc:
        ap.error(str(exc))
    out.mkdir(parents=True, exist_ok=True)
    (out / "body.html").write_text(result["body_html"], encoding="utf-8")
    (out / "manifest.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"ready": result["ready"], "mode": result["mode"], "manifest": str(out / "manifest.json"),
                      "components": len(result["components"]), "issues": result["issues"]}, ensure_ascii=False))
    return 0 if result["ready"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
