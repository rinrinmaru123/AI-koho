# Hagurumaブログの承認済み下書き（AI社員デスクの drafts のJSON）から microCMS 用のキューを作る。
# python3 scripts/build-hg-blog.py <draft.json> <id> "<アイキャッチの文字(\n可)>"
# 出力: hg-queue/<id>.json, <id>.png(アイキャッチ), <id>-imgN.png(章の画像・図解)
import json, re, sys, subprocess, html, os

src, did, thumb_title = sys.argv[1], sys.argv[2], sys.argv[3]
d = json.load(open(src))
Q = "hg-queue"
os.makedirs(Q, exist_ok=True)

def inline(t):
    t = html.escape(t, quote=False)
    return re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)

lines = d["body"].splitlines()
start = next(i for i, l in enumerate(lines) if l.startswith("【導入】"))
blocks = []  # (kind, text)
mode = None
for l in lines[start:]:
    s = l.strip()
    if not s:
        continue
    m = re.match(r"【(見出し|小見出し)】(.*)", s)
    if m:
        blocks.append(("h2" if m.group(1) == "見出し" else "h3", m.group(2).strip()))
        continue
    if s.startswith("【図解】"):
        blocks.append(("fig", ""))
        continue
    if s.startswith("【導入】") or s.startswith("【本文】"):
        rest = re.sub(r"^【[^】]+】", "", s).strip()
        if rest:
            blocks.append(("p", rest))
        continue
    blocks.append(("p", s))

content, faq, sections, cur = [], [], [], None
in_faq, q = False, None
for k, t in blocks:
    if k == "h2":
        in_faq = "よくある質問" in t
        if in_faq:
            continue
        cur = {"h2": t, "h3": []}
        sections.append(cur)
        content.append(f"<h2>{inline(t)}</h2>")
        content.append(f"{{{{SEC{len(sections)}}}}}")
        continue
    if in_faq:
        if k == "h3":
            q = re.sub(r"^\d+-\d+\.\s*", "", t)
            faq.append({"question": q, "answer": ""})
        elif k == "p" and faq:
            faq[-1]["answer"] = (faq[-1]["answer"] + "\n" + t).strip()
        continue
    if k == "h3":
        if cur: cur["h3"].append(re.sub(r"^\d+-\d+\.\s*", "", t))
        content.append(f"<h3>{inline(t)}</h3>")
    elif k == "fig":
        content.append("{{IMGF}}")
    else:
        content.append(f"<p>{inline(t)}</p>")

# 章の画像: 「1.」「2.」「3.」の章だけ（Haguruma紹介・まとめは入れない）
specs, images, n = [], [], 0
for i, s in enumerate(sections, 1):
    mark = f"{{{{SEC{i}}}}}"
    if not re.match(r"^[123]\.", s["h2"]):
        content = [c for c in content if c != mark]
        continue
    n += 1
    head = re.sub(r"^\d+\.\s*", "", s["h2"])
    pts = [re.sub(r"（[^）]*）", "", p) for p in s["h3"][:3]]
    pts = [p if len(p) <= 20 else p[:19] + "…" for p in pts]
    out = f"{Q}/{did}-img{n}.png"
    specs.append({"brand": "haguruma", "out": out, "label": f"POINT {n}", "heading": head, "points": pts})
    content = [f"{{{{IMG{n}}}}}" if c == mark else c for c in content]
    images.append({"key": f"IMG{n}", "file": os.path.basename(out), "alt": f"{head}：" + "・".join(s["h3"][:3])})
fig = d.get("figure")
if fig:
    out = f"{Q}/{did}-imgF.png"
    specs.append({"kind": "table", "brand": "haguruma", "out": out, "heading": fig["heading"], "rows": fig["rows"], "note": fig.get("note", "")})
    images.append({"key": "IMGF", "file": os.path.basename(out), "alt": fig.get("alt", fig["heading"])})
json.dump(specs, open(f"{Q}/.spec-{did}.json", "w"), ensure_ascii=False)
subprocess.run(["node", "scripts/render-section.js", f"{Q}/.spec-{did}.json"], check=True)
os.remove(f"{Q}/.spec-{did}.json")
subprocess.run(["node", "scripts/render-haguruma-thumb.js", thumb_title, f"{Q}/{did}.png"], check=True,
               env={**os.environ, "THUMB_LAYOUT": os.environ.get("THUMB_LAYOUT", "")} if os.environ.get("THUMB_LAYOUT") else None)

body = "\n".join(content)
faq_html = "<h2>よくある質問（Q&amp;A）</h2>\n" + "\n".join(
    f"<h3>Q. {html.escape(f['question'], quote=False)}</h3>\n<p>{inline(f['answer'])}</p>" for f in faq)
# 「まとめ」の前に Q&A を入れた版（faq欄が使えないとき用）
parts = body.split("<h2>まとめ</h2>")
with_faq = (parts[0] + faq_html + "\n<h2>まとめ</h2>" + parts[1]) if len(parts) == 2 else body + "\n" + faq_html
desc = d.get("excerpt") or d.get("metaDescription", "")
if len(desc) > 120: desc = desc[:119] + "…"
q = {"slug": d["wpSlug"], "title": d["title"], "description": desc, "category": "hatarakikata",
     "content": body, "contentWithFaq": with_faq, "faq": faq, "images": images, "publish": True}
json.dump(q, open(f"{Q}/{did}.json", "w"), ensure_ascii=False, indent=1)
print(f"{Q}/{did}.json", len(body), "chars,", len(faq), "faq,", len(images), "images")
