#!/usr/bin/env python3
"""Build a static, progressively enhanced academic homepage. No dependencies."""
from collections import Counter
from datetime import date
from html import escape
from pathlib import Path
import json
import re
import shutil

ROOT = Path(__file__).resolve().parents[1]


def e(value):
    return escape(str(value), quote=True)


def bilingual(en, zh):
    return f'<span data-lang="en">{e(en)}</span><span data-lang="zh">{e(zh)}</span>'


def bibtex(p):
    entry_type = {"conference": "inproceedings", "journal": "article", "preprint": "misc"}[p["kind"]]
    fields = [("title", "{" + p["title"] + "}"), ("author", " and ".join(p["authors"])), ("year", str(p["year"]))]
    if p["kind"] in ("conference", "journal"):
        fields.append(("booktitle" if p["kind"] == "conference" else "journal", p["venue"]))
    if p.get("volume"):
        fields.append(("volume", p["volume"]))
    if p.get("pages") or p.get("article_number"):
        fields.append(("pages", p.get("pages", p.get("article_number")).replace("–", "--")))
    if p.get("arxiv") and p["kind"] == "preprint":
        fields.extend([("eprint", p["arxiv"]), ("archivePrefix", "arXiv")])
    elif p["kind"] == "preprint":
        fields.append(("howpublished", p["venue"]))
    if p.get("doi"):
        fields.append(("doi", p["doi"]))
    if p.get("url"):
        fields.append(("url", p["url"]))
    return f'@{entry_type}{{{p["id"]},\n' + ",\n".join(f"  {key} = {{{value}}}" for key, value in fields) + "\n}"


def figure_html(p):
    figure = p.get("image")
    if not figure:
        return ""
    thumbnail = figure.get("thumbnail")
    high_density = f' srcset="{e(figure["path"])} 2x"' if thumbnail else ""
    caption = ""
    if figure.get("kind") == "adapted":
        caption = "<figcaption>" + bilingual("Redrawn method diagram", "重绘方法图") + "</figcaption>"
    return f'''<figure class="pub-figure">
      <a class="figure-link" href="{e(figure['path'])}" target="_blank" rel="noopener noreferrer" data-figure-title="{e(p['title'])}" data-caption-en="{e(figure['caption']['en'])}" data-caption-zh="{e(figure['caption']['zh'])}">
        <img src="{e(thumbnail or figure['path'])}"{high_density} width="{figure['width']}" height="{figure['height']}" loading="lazy" decoding="async" alt="{e(figure['alt']['en'])}" data-alt-en="{e(figure['alt']['en'])}" data-alt-zh="{e(figure['alt']['zh'])}">
      </a>
      {caption}
    </figure>'''


def listing_date(p):
    if p.get("status") == "accepted" and p.get("notification_month"):
        return p["notification_month"]
    return p.get("date") or str(p["year"])


def paper_html(p, name, homepages):
    equal = set(p.get("equal_contribution_authors", []))
    corresponding = set(p.get("corresponding_authors", []))
    labels = []
    for author in p.get("authors", []):
        label = e(author)
        if author in homepages:
            label = f'<a href="{e(homepages[author])}">{label}</a>'
        if author == name:
            label = f"<strong>{label}</strong>"
        if author in equal:
            label += "<sup>*</sup>"
        if author in corresponding:
            label += "<sup>†</sup>"
        labels.append(label)
    authors = ", ".join(labels)
    if p["kind"] == "submission":
        status = bilingual("Submitted", "已投稿")
        if p["status"] == "planned":
            status = bilingual("Planned submission", "拟投稿")
        issue = p.get("special_issue")
        if issue:
            status += " · " + bilingual(f"Special issue: {issue}", f"《{issue}》专刊")
        author_line = f'<p class="authors">{authors}</p>' if authors else ""
        return f"""<article class="publication" id="{e(p['id'])}" data-year="{p['year']}">
          <div class="publication-row">
            {figure_html(p)}
            <div class="publication-copy">
              <h3>{e(p['title'])}</h3>
              {author_line}
              <p class="pub-meta"><span class="venue-label">{e(p['venue'])}</span> · {status}</p>
              <p class="pub-summary">{bilingual(**p['summary'])}</p>
            </div>
          </div>
        </article>"""
    if p.get("status") == "accepted" and not p.get("authors"):
        status = bilingual("Accepted", "已录用")
        if p.get("notification_month"):
            year, month = p["notification_month"].split("-")
            status = bilingual(f"Accepted {month}/{year}", f"{year} 年 {int(month)} 月录用")
        return f'<article class="publication" id="{e(p["id"])}" data-year="{listing_date(p)[:4]}"><h3>{e(p["title"])}</h3><p class="pub-meta">{e(p["venue_short"])} · {status}</p></article>'
    kind = {"conference": ("Conference paper", "会议论文"), "journal": ("Journal article", "期刊论文"), "preprint": ("Preprint", "预印本")}[p["kind"]]
    if p.get("status") == "accepted":
        kind = ("Accepted", "已录用")
        if p.get("notification_month") and not p.get("url"):
            year, month = p["notification_month"].split("-")
            kind = (f"Accepted {month}/{year}", f"{year} 年 {int(month)} 月录用")
    venue = p.get("venue_short", p["venue"])
    if p.get("arxiv") and p["kind"] == "preprint":
        venue = "arXiv:" + p["arxiv"]
    if p["venue"] == "SSRN preprint":
        venue = "SSRN"
    title = e(p["title"])
    links = []
    if p.get("url"):
        attrs = f'href="{e(p["url"])}" target="_blank" rel="noopener noreferrer"'
        title = f'<a {attrs}>{title}</a>'
        links.append(f'<a {attrs}>{bilingual("Paper", "论文")}</a>')
    for key, label in (("pdf", "PDF"), ("code", bilingual("Code", "代码")), ("project", bilingual("Project page", "项目主页"))):
        if p.get(key):
            links.append(f'<a href="{e(p[key])}" target="_blank" rel="noopener noreferrer">{label}</a>')
    links.append(f'<button class="bib-button" type="button" aria-expanded="false" aria-controls="bib-{e(p["id"])}" data-enhanced hidden>BibTeX</button>')
    summary = p.get("summary")
    summary_html = f'<p class="pub-summary">{bilingual(**summary)}</p>' if summary else ""
    citation = e(bibtex(p))
    return f'''<article class="publication" id="{e(p['id'])}" data-year="{listing_date(p)[:4]}">
      <div class="publication-row">
      {figure_html(p)}
      <div class="publication-copy">
      <h3>{title}</h3>
      <p class="authors">{authors}</p>
      <p class="pub-meta"><span class="venue-label">{e(venue)}{"" if str(p["year"]) in venue else ", " + str(p["year"])}</span><span class="meta-separator" aria-hidden="true">·</span>{bilingual(*kind)}</p>
      <div class="pub-links">{'<span class="pub-link-separator" aria-hidden="true">/</span>'.join(links)}</div>
      {summary_html}
      </div>
      </div>
      <div class="bib-panel" id="bib-{e(p['id'])}" hidden>
        <div class="bib-actions"><button class="copy-button" type="button">Copy BibTeX</button><span class="copy-status" role="status" aria-live="polite"></span></div>
        <pre tabindex="0">{citation}</pre>
      </div>
    </article>'''


def main():
    profile = json.loads((ROOT / "data/profile.json").read_text(encoding="utf-8"))
    publications = json.loads((ROOT / "data/publications.json").read_text(encoding="utf-8"))
    assert publications and len({p["id"] for p in publications}) == len(publications), "Duplicate or missing publication IDs"
    for p in publications:
        assert re.fullmatch(r"[a-z0-9-]+", p["id"]), "Unsafe publication ID"
        if p.get("authors") or p.get("status") not in ("accepted", "submitted", "planned"):
            assert profile["name"] in p["authors"], "Profile author absent from publication"
        for key in ("url", "pdf", "code", "project"):
            assert not p.get(key) or p[key].startswith("https://"), "Use verified HTTPS links"
    # Stable sorting preserves source order for identical dates.
    publications.sort(key=listing_date, reverse=True)
    years = sorted({listing_date(p)[:4] for p in publications}, reverse=True)
    homepages = json.loads((ROOT / "data/author-homepages.json").read_text())
    blocks = []
    for year in years:
        papers = "\n".join(paper_html(p, profile["name"], homepages) for p in publications if listing_date(p)[:4] == year)
        blocks.append(f'<div class="publication-year" aria-labelledby="year-{year}"><h3 class="year-heading" id="year-{year}">{year}</h3>{papers}</div>')
    research = "".join('<li><strong>' + bilingual(r["en"], r["zh"]) + '</strong><p>' + bilingual(r["descriptionEn"], r["descriptionZh"]) + '</p></li>' for r in profile["research"])
    about = profile["about"]
    advisor = profile.get("advisor")
    if advisor:
        url = e(advisor["url"])
        first_paragraph = (
            f'<span data-lang="en">{e(about["en"])}. I work in the <a href="https://itlab.tju.edu.cn/">Intelligent Information Processing Laboratory</a> under the supervision of <a href="{url}">{e(advisor["en"])}</a> and <a href="https://itlab.tju.edu.cn/person/yumei/index.html">Prof. Mei Yu</a>.</span>'
            f'<span data-lang="zh">{e(about["zh"])}，在<a href="https://itlab.tju.edu.cn/">智能信息处理实验室</a>师从<a href="{url}">{e(advisor["zh"])}</a>和<a href="https://itlab.tju.edu.cn/person/yumei/index.html">喻梅教授</a>。</span>'
        )
    else:
        first_paragraph = bilingual(about["en"] + ".", about["zh"] + "。")
    about_paragraphs = [f'<p class="about-affiliation">{first_paragraph}</p>']
    for index, paragraph in enumerate(profile.get("aboutDetails", [])):
        detail_class = "about-focus" if index == 0 else "about-detail"
        about_paragraphs.append(f'<p class="{detail_class}">{bilingual(**paragraph)}</p>')
    about_blocks = "\n".join(about_paragraphs)
    education = "".join(
        '<li><div class="education-heading"><h3>' + bilingual(**item["degree"])
        + '</h3><p class="education-period">' + bilingual(**item["period"])
        + '</p></div><p class="education-detail">' + bilingual(**item["institution"])
        + '<span class="education-separator" aria-hidden="true"> · </span>' + bilingual(**item["major"])
        + '</p></li>' for item in profile.get("education", [])
    )
    checked = date.fromisoformat(profile["updated"])
    counts = Counter(p["status"] if p["kind"] == "submission" else p["kind"] for p in publications)
    conference_papers = {}
    for paper in publications:
        if paper["kind"] == "conference":
            key = (paper.get("notification_month") or str(paper.get("notification_year", paper["year"])), paper.get("venue_short") or paper["venue"])
            conference_papers.setdefault(key, []).append(paper)
    news_items = []
    for (when, venue), papers in sorted(conference_papers.items(), key=lambda item: item[0][0], reverse=True):
        year, _, month = when.partition("-")
        date_label = f"{month}/{year}" if month else year
        count = len(papers)
        titles = ", ".join(
            f'<a href="#{e(paper["id"])}">{e(paper.get("short_title") or paper["title"])}</a>'
            for paper in papers
        )
        subject = "paper was" if count == 1 else "papers were"
        news_items.append(
            f'<li><time datetime="{e(when)}">{e(date_label)}</time> <div class="news-copy"><span aria-hidden="true">🎉</span> '
            f'<span data-lang="en">{count} {subject} accepted to <strong>{e(venue)}</strong> ({titles}).</span>'
            f'<span data-lang="zh"><strong>{e(venue)}</strong> 录用 {count} 篇论文（{titles}）。</span></div></li>'
        )
    categories = [
        ("journal", "journal article", "期刊论文"),
        ("conference", "conference paper", "会议论文（含已录用）"),
        ("preprint", "preprint", "预印本"),
        ("submitted", "submitted", "已投稿"),
        ("planned", "planned submission", "拟投稿"),
    ]
    totals_en = [f"{len(publications)} total"]
    totals_zh = [f"共 {len(publications)} 篇"]
    for key, en, zh in categories:
        count = counts[key]
        if count:
            suffix = "s" if count > 1 and key != "submitted" else ""
            totals_en.append(f"{count} {en}{suffix}")
            totals_zh.append(f"{count} 篇{zh}")
    intro_en = " · ".join(totals_en)
    intro_zh = " · ".join(totals_zh)
    schema = {"@context": "https://schema.org", "@type": "Person", "name": profile["name"], "url": profile["siteUrl"], "affiliation": {"@type": "CollegeOrUniversity", "name": profile["affiliation"]["en"]}, "sameAs": [profile["scholar"], profile["github"]], "knowsAbout": [r["en"] for r in profile["research"]]}
    fields = {
        "NAME": e(profile["name"]), "DESCRIPTION": e(profile["name"] + " at " + profile["affiliation"]["en"] + ". " + profile["aboutDetails"][0]["en"]),
        "EMAIL": e(profile["email"]),
        "AFFILIATION": bilingual(**profile["affiliation"]), "LOCATION": bilingual(**profile["location"]),
        "SCHOLAR": e(profile["scholar"]), "GITHUB": e(profile["github"]), "SITE_URL": e(profile["siteUrl"]),
        "CITATIONS": profile["metrics"]["citations"], "HINDEX": profile["metrics"]["hIndex"], "I10INDEX": profile["metrics"]["i10Index"],
        "DATE": profile["updated"], "DATE_EN": checked.strftime("%b %d, %Y"), "YEAR": checked.year,
        "NEWS": "\n".join(news_items), "ABOUT_BLOCKS": about_blocks, "RESEARCH": research, "EDUCATION": education,
        "PUBLICATION_INTRO": bilingual(intro_en, intro_zh), "PUBLICATIONS": "\n".join(blocks),
        "STRUCTURED_DATA": json.dumps(schema, ensure_ascii=False).replace("<", "\\u003c"),
        "CSS": (ROOT / "assets/site.css").read_text(encoding="utf-8"), "JS": (ROOT / "assets/site.js").read_text(encoding="utf-8")
    }
    template = (ROOT / "template.html").read_text(encoding="utf-8")
    html = re.sub(r"@@([A-Z0-9_]+)@@", lambda m: str(fields[m[1]]), template)
    assert not re.search(r"@@[A-Z0-9_]+@@", html), "Unresolved template variable"
    (ROOT / "index.html").write_text(html, encoding="utf-8")
    bibliography = "\n\n".join(bibtex(p) for p in publications if p.get("authors") and p["kind"] != "submission") + "\n"
    (ROOT / "publications.bib").write_text(bibliography, encoding="utf-8")
    (ROOT / ".nojekyll").touch()
    dist = ROOT / "dist"
    if dist.exists():
        shutil.rmtree(dist)
    (dist / "assets").mkdir(parents=True)
    for name in ("index.html", "publications.bib", ".nojekyll"):
        shutil.copy2(ROOT / name, dist / name)
    shutil.copy2(ROOT / "assets/portrait.jpg", dist / "assets/portrait.jpg")
    for paper in publications:
        figure = paper.get("image", {})
        for key in ("path", "thumbnail"):
            if key not in figure:
                continue
            asset = Path(figure[key])
            assert not asset.is_absolute() and ".." not in asset.parts and asset.parts[:2] == ("assets", "papers"), "Invalid figure path"
            (dist / asset.parent).mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / asset, dist / asset)
    print(f"Built {len(publications)} publications into {dist}")


if __name__ == "__main__":
    main()
