"""Thumbnail layout check (founder 2026-12-22, after the W50/W51 B thumbnails had words on top of each other and a
headline cut off at the frame edge): reads a rendered HTML page in the browser and lists every place where its
words overlap other words or the presenter's picture, or run past the frame or their own box.

It measures what the browser drew (one rectangle per line of text), so it needs no OCR and makes no model call.
Phase post runs it on every thumbnail it renders and writes the result next to the images as
`thumbnail_layout.json`; the packaging check (pipeline/publish/packaging_check.py) turns it into FAIL / PASS lines.
A hand-made thumbnail has no page to measure: the packaging check's `--look` pass reads those.
"""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

log = logging.getLogger(__name__)

LAYOUT_FILE = "thumbnail_layout.json"
OVERLAP_SHARE = 0.12      # two blocks' line boxes overlapping by more than this share of the smaller one
PICTURE_SHARE = 0.12      # a line box covering a picture (the presenter, a logo) by more than this share of the line
EDGE_SLACK = 2            # pixels: anti-aliasing, not a cut

# One rectangle per drawn line of each text node, grouped by the positioned block it belongs to (the headline, the
# badge, the pill): lines of one block may touch each other; blocks must not. Pictures are <img> and elements with a
# background image, as far as they are drawn (cut by a round frame), smaller than half the frame (a full-frame
# backdrop is behind everything on purpose). A block on its own plate (the Approve pill) may sit on a picture.
LAYOUT_JS = """([overlapShare, pictureShare, slack]) => {
  const W = innerWidth, H = innerHeight, out = [];
  const shown = el => { for (let e = el; e && e !== document.documentElement; e = e.parentElement) {
      const s = getComputedStyle(e); if (s.display === 'none' || s.visibility === 'hidden' || +s.opacity < 0.05) return false; }
    return true; };
  const block = el => { let b = el; while (b && b !== document.body && getComputedStyle(b).position === 'static') b = b.parentElement; return b; };
  const label = t => t.replace(/\\s+/g, ' ').trim().slice(0, 40);
  const inter = (a, b) => Math.max(0, Math.min(a.right, b.right) - Math.max(a.left, b.left)) *
                          Math.max(0, Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top));
  const area = r => r.width * r.height;
  const groups = new Map();
  const walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let n; (n = walk.nextNode());) {
    const el = n.parentElement;
    if (!n.textContent.trim() || !el || !shown(el)) continue;
    const range = document.createRange(); range.selectNodeContents(n);
    const rects = [...range.getClientRects()].filter(r => r.width > 2 && r.height > 2);
    if (!rects.length) continue;
    const b = block(el);
    if (!groups.has(b)) groups.set(b, {el: b, rects: [], text: ''});
    const g = groups.get(b); g.rects.push(...rects); g.text += ' ' + n.textContent;
    // cut off: by the frame, or by an ancestor that hides what overflows it
    for (const r of rects) {
      let cut = r.left < -slack || r.top < -slack || r.right > W + slack || r.bottom > H + slack;
      for (let a = el; !cut && a && a !== document.body; a = a.parentElement) {
        const s = getComputedStyle(a);
        if (s.overflowX !== 'visible' || s.overflowY !== 'visible') {
          const c = a.getBoundingClientRect();
          cut = r.left < c.left - slack || r.right > c.right + slack || r.top < c.top - slack || r.bottom > c.bottom + slack;
        }
      }
      if (cut) { out.push({kind: 'clipped', text: label(n.textContent)}); break; }
    }
  }
  const list = [...groups.values()];
  for (let i = 0; i < list.length; i++) for (let j = i + 1; j < list.length; j++) {
    const A = list[i], B = list[j];
    if (A.el.contains(B.el) || B.el.contains(A.el)) continue;
    let hit = false;
    for (const a of A.rects) { for (const b of B.rects) {
      if (inter(a, b) > overlapShare * Math.min(area(a), area(b))) { hit = true; break; } } if (hit) break; }
    if (hit) out.push({kind: 'overlap', text: label(A.text), other: label(B.text)});
  }
  // what of an element is drawn: its box cut by every ancestor that hides overflow (a cut-out in a round frame)
  const visible = e => { let r = e.getBoundingClientRect(), x0 = r.left, y0 = r.top, x1 = r.right, y1 = r.bottom;
    for (let a = e.parentElement; a && a !== document.body; a = a.parentElement) {
      const s = getComputedStyle(a);
      if (s.overflowX !== 'visible' || s.overflowY !== 'visible') { const c = a.getBoundingClientRect();
        x0 = Math.max(x0, c.left); y0 = Math.max(y0, c.top); x1 = Math.min(x1, c.right); y1 = Math.min(y1, c.bottom); } }
    x0 = Math.max(x0, 0); y0 = Math.max(y0, 0); x1 = Math.min(x1, W); y1 = Math.min(y1, H);
    return {left: x0, top: y0, right: x1, bottom: y1, width: Math.max(0, x1 - x0), height: Math.max(0, y1 - y0)}; };
  const pics = [...document.querySelectorAll('body *')].filter(e => shown(e) && (e.tagName === 'IMG' ||
      /url\\(/.test(getComputedStyle(e).backgroundImage))).map(e => [e, visible(e)])
      .filter(([e, r]) => area(r) > 0 && area(r) < 0.5 * W * H);     // a full-frame backdrop is behind on purpose
  // a block on its own plate (a pill, a badge) is a sticker placed on the picture on purpose: only bare words count
  const plated = e => { const c = getComputedStyle(e).backgroundColor; return c !== 'transparent' && !/rgba\\(.*,\\s*0\\)$/.test(c); };
  for (const g of list) for (const [p, pr] of pics) {
    if (p.contains(g.el) || g.el.contains(p) || plated(g.el)) continue;
    if (g.rects.some(r => inter(r, pr) > pictureShare * area(r))) {
      out.push({kind: 'over_picture', text: label(g.text), other: p.className || p.tagName.toLowerCase()}); break; }
  }
  return out;
}"""


def check(page: Any) -> list[dict[str, str]]:
    """Problems on the page a Playwright `page` shows now: [{"kind": clipped|overlap|over_picture, "text", "other"}]."""
    return page.evaluate(LAYOUT_JS, [OVERLAP_SHARE, PICTURE_SHARE, EDGE_SLACK])


def record(out_dir: Path, image_name: str, problems: list[dict[str, str]]) -> None:
    """Adds one image's result to out_dir/thumbnail_layout.json and logs each problem."""
    path = out_dir / LAYOUT_FILE
    try:
        data = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    except (OSError, ValueError):
        data = {}
    data[image_name] = problems
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    for p in problems:
        log.warning("Thumbnail layout (%s): %s", image_name, describe(p))


def describe(p: dict[str, str]) -> str:
    if p.get("kind") == "clipped":
        return f"«{p.get('text', '')}» is cut off by the frame or its box"
    if p.get("kind") == "overlap":
        return f"«{p.get('text', '')}» overlaps «{p.get('other', '')}»"
    if p.get("kind") == "over_picture":
        return f"«{p.get('text', '')}» sits on the picture ({p.get('other', '')})"
    return str(p)


def load(image: Path) -> list[dict[str, str]] | None:
    """The recorded problems for this image, or None when it was not measured (a hand-made thumbnail) or the image
    is newer than the record (replaced after the render)."""
    path = image.parent / LAYOUT_FILE
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if image.stat().st_mtime > path.stat().st_mtime + 1:
            return None
    except (OSError, ValueError):
        return None
    got = data.get(image.name)
    return got if isinstance(got, list) else None
