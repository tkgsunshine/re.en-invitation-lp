"""Re.en 検索集客の強化（2026-12-28）の反映。一度だけ実行する。

使い方: python3 scripts/apply_reen_seo_2026_12_28.py <新規記事・書き直しのJSON>
  1. 新しい記事（公開待ち）を editorial_calendar_matching.json の末尾に足す（毎朝1本ずつ公開される）
  2. 既存記事の題名・説明文・本文の書き直しをカレンダーに反映し、ページの目印を外して再生成させる
  3. 重複記事を統合する（ページ削除・301転送・転送先の付け替え・カレンダーから削除・サイト内リンクの付け替え）
その後、run_matching_column_pipeline.py の手順 2〜6b（write → rewrite → fix_toc → rebuild → seo_fix → normalize）を実行する。
"""
import glob
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CAL = os.path.join(ROOT, "editorial_calendar_matching.json")
MARK = "<!-- authored:cc -->"

# 統合する記事 -> 残す記事（Search Console の表示回数・本文の厚さで残す側を決めた）
MERGE = {"column-detail": 17, "column-detail-116": 168, "column-detail-164": 122, "column-detail-53": 77,
         "column-detail-126": 63, "column-detail-9": 3, "column-detail-19": 54, "column-detail-124": 15,
         "column-detail-61": 132}


def main():
    data = json.load(open(sys.argv[1], encoding="utf-8"))
    cal = json.load(open(CAL, encoding="utf-8"))
    cmap = {c["filename"]: c for c in cal}

    # 1. 新しい記事
    for e in data["new"]:
        assert e["filename"] not in cmap, e["filename"]
        assert not os.path.exists(os.path.join(ROOT, e["filename"])), e["filename"]
        n = int(re.search(r"(\d+)", e["filename"]).group(1))
        entry = {"vol": n, "filename": e["filename"], "category_name": e["category_name"], "title": e["title"],
                 "headline": e["headline"], "description": e["description"],
                 "banner_img": f"images/banners/column-detail-{n}.webp", "authored": True, "lead": e["lead"],
                 "body_sections": e["body_sections"], "highlight_box": e["highlight_box"], "faqs": e["faqs"],
                 "keywords": e["keywords"], "source_photo": e["source_photo"]}
        cal.append(entry)
        cmap[e["filename"]] = entry

    # 2. 書き直し
    for fn, upd in data["update"].items():
        c = cmap[fn]
        c.update(upd)
        c["authored"] = True
        path = os.path.join(ROOT, fn)
        page = open(path, encoding="utf-8").read()
        open(path, "w", encoding="utf-8").write(page.replace(MARK, ""))

    # 3. 統合
    vj_path = os.path.join(ROOT, "vercel.json")
    vj = json.load(open(vj_path, encoding="utf-8"))
    dest = {f"/{s}": f"/column-detail-{d}" for s, d in MERGE.items()}
    for r in vj["redirects"]:
        if r["destination"] in dest:  # 転送の連鎖を作らない
            r["destination"] = dest[r["destination"]]
    have = {r["source"] for r in vj["redirects"]}
    for s, d in MERGE.items():
        p = os.path.join(ROOT, f"{s}.html")
        if os.path.exists(p):
            os.remove(p)
        for src in (f"/{s}", f"/{s}.html"):
            if src not in have:
                vj["redirects"].insert(0, {"source": src, "destination": f"/column-detail-{d}", "permanent": True})
    json.dump(vj, open(vj_path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    link = re.compile(r'href="(/?)(column-detail(?:-\d+)?)(\.html)?(#[^"]*)?"')

    def repl(m):
        if m.group(2) in MERGE:
            return f'href="{m.group(1)}column-detail-{MERGE[m.group(2)]}{m.group(4) or ""}"'
        return m.group(0)

    cal = [c for c in cal if c["filename"][:-5] not in MERGE]
    for c in cal:
        c["lead"] = link.sub(repl, c.get("lead", ""))
        for sec in c.get("body_sections", []):
            sec["text"] = link.sub(repl, sec["text"])
    # 公開の仕組み（ルートの run_matching_column_pipeline.py）が読むのはルートのカレンダーだけ
    json.dump(cal, open(CAL, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    for f in glob.glob(os.path.join(ROOT, "*.html")) + [os.path.join(ROOT, "templates", "column-template.html")]:
        s = open(f, encoding="utf-8").read()
        n = link.sub(repl, s)
        if n != s:
            open(f, "w", encoding="utf-8").write(n)
    print("反映完了。続けて、パイプラインの手順 2〜6b を実行してください。")


if __name__ == "__main__":
    main()
