#!/usr/bin/env python3
"""生成主页用到的全部 SVG（深色 / 浅色各一份），只用 Python 标准库。

python3 scripts/build.py          重新生成横幅和项目卡片
python3 scripts/build.py --langs  同时从 GitHub 拉取语言统计（需要 GITHUB_TOKEN）
"""
import base64
import json
import os
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from html import escape
from pathlib import Path

USER = "CaoBill0522"
ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
# 镜像仓库，不算自己写的代码
SKIP_REPOS = {"android_packages_apps_OpenEUICC", USER}

FONT = ("'Resource Han Rounded','PingFang SC','Hiragino Sans GB','Microsoft YaHei',"
        "'Noto Sans CJK SC','Noto Sans SC',-apple-system,'Segoe UI',sans-serif")

# 配色取自 jcao.dev
THEMES = {
    "dark": dict(bg="#0a0a0a", card="#141414", inner="#1c1c1c", line="#2b2b2b",
                 fg="#f2f2f2", muted="#9c9c9c", accent="#dbcc8f"),
    "light": dict(bg="#faf8f1", card="#ffffff", inner="#f3efe2", line="#e2ddcc",
                  fg="#1a1a1a", muted="#66625a", accent="#80702a"),
}

# 仓库名, 标题, 两行简介, 语言, 标签
PROJECTS = [
    ("GalleryCleaner", "图库清道夫", ["像刷卡片一样清理相册，上滑标记，", "看完确认后一次删干净"], "Dart", "App Store · Android"),
    ("iExif", "iExif", ["照片 EXIF 编辑器，修改机型、镜头、", "拍摄参数、时间和地点"], "Swift", "App Store"),
    ("XCAgent", "XCAgent", ["多模型 AI 聊天客户端，可以并问，", "也可以让多个模型接力分析"], "Dart", "iOS · Android · 桌面"),
    ("CCGram", "CCGram", ["第三方 Telegram 客户端，", "Flutter 编写，协议层用官方 TDLib"], "Dart", "iOS · Android"),
    ("fym-server", "FYM Server", ["把自己的音乐放在自己的服务器上，", "用 iPhone、iPad、CarPlay 听"], "Python", "自建服务"),
    ("whois", "域名查询", ["查域名注册信息，顺便比较各家", "注册商的注册、续费和转入价格"], "Go", "网站"),
    ("PixelOS_diting", "PixelOS for diting", ["给小米 12T Pro / K50 至尊版构建的", "Android 17 系统，支持 eSIM"], "Shell", "Android ROM"),
    ("diting-kitkat-miuiv5", "MIUI V5 for diting", ["让骁龙 8+ 的手机，用官方 5.10 内核", "跑起 Android 4.4 和 MIUI V5"], "C", "Android ROM"),
]

LANG_COLORS = {
    "Dart": "#00B4AB", "Swift": "#F05138", "Python": "#3572A5", "Go": "#00ADD8", "C": "#8a8a8a",
    "C++": "#f34b7d", "Java": "#b07219", "Kotlin": "#A97BFF", "JavaScript": "#f1e05a", "HTML": "#e34c26",
    "CSS": "#663399", "Shell": "#89e051", "Vue": "#41b883", "PHP": "#4F5D95", "TypeScript": "#3178c6",
}


def svg(w, h, label, body, style=""):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
            f'role="img" aria-label="{escape(label, quote=True)}">\n'
            f'<style>text{{font-family:{FONT}}}{style}</style>\n{body}\n</svg>\n')


def hero(t):
    # 右侧：虚线草图逐渐描成实线的窗口和手机，对应“把想法变成现实”
    window = ('<rect x="560" y="62" width="196" height="136" rx="12"/><path d="M560 88h196"/>'
              '<path d="M580 112h70M580 130h104M596 148h64M580 166h44"/>')
    phone = ('<rect x="700" y="84" width="84" height="150" rx="16"/><path d="M730 96h24"/>'
             '<rect x="714" y="114" width="24" height="24" rx="7"/><rect x="746" y="114" width="24" height="24" rx="7"/>'
             '<rect x="714" y="146" width="24" height="24" rx="7"/><rect x="746" y="146" width="24" height="24" rx="7"/>'
             '<path d="M728 218h28"/>')
    style = (".draw>*{stroke-dasharray:640;animation:draw 3.2s ease-out both}"
             ".late>*{animation-delay:.7s}"
             "@keyframes draw{from{stroke-dashoffset:640}to{stroke-dashoffset:0}}"
             ".caret{animation:blink 1.1s steps(1) infinite}@keyframes blink{50%{opacity:0}}"
             "@media(prefers-reduced-motion:reduce){.draw>*,.caret{animation:none}}")
    body = f'''<rect x=".5" y=".5" width="839" height="279" rx="20" fill="{t['bg']}" stroke="{t['line']}"/>
<g fill="none" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.6">
<g stroke="{t['muted']}" stroke-opacity=".45" stroke-dasharray="3 6">{window}</g>
<g class="draw" stroke="{t['muted']}">{window}</g>
<g fill="{t['bg']}" stroke="{t['muted']}" stroke-dasharray="3 6">{phone}</g>
<g class="draw late" stroke="{t['accent']}" stroke-width="2">{phone}</g>
</g>
<text x="48" y="84" font-size="13" font-weight="700" letter-spacing="4" fill="{t['accent']}">JCAO.DEV</text>
<text x="46" y="143" font-size="42" font-weight="800" fill="{t['fg']}">你好，我是 Jcao</text>
<text x="48" y="184" font-size="18" fill="{t['muted']}">把一切想法变成触手可及的现实</text>
<rect class="caret" x="48" y="210" width="22" height="3" rx="1.5" fill="{t['accent']}"/>'''
    return svg(840, 280, "你好，我是 Jcao。把一切想法变成触手可及的现实", body, style)


def icon(repo, t):
    for ext, mime in (("png", "image/png"), ("svg", "image/svg+xml")):
        f = ASSETS / "icons" / f"{repo}.{ext}"
        if f.exists():
            data = base64.b64encode(f.read_bytes()).decode()
            return ('<clipPath id="c"><rect x="20" y="22" width="56" height="56" rx="13"/></clipPath>'
                    f'<image x="20" y="22" width="56" height="56" clip-path="url(#c)" href="data:{mime};base64,{data}"/>'
                    + (f'<rect x="20.5" y="22.5" width="55" height="55" rx="12.5" fill="none" stroke="{t["line"]}"/>'
                       if ext == "png" else ""))
    # 没有图标的系统移植项目：画一台手机
    return (f'<rect x="20" y="22" width="56" height="56" rx="13" fill="{t["inner"]}"/>'
            f'<g fill="none" stroke="{t["accent"]}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
            '<rect x="37" y="32" width="22" height="36" rx="5"/><path d="M45 62h6"/>'
            '<path d="M44.500 43.500 41.500 47l3 3.500M51.500 43.500l3 3.500-3 3.500"/></g>')


def card(p, t):
    repo, title, desc, lang, tag = p
    lines = "".join(f'<text x="94" y="{66 + i * 20}" font-size="13.5" fill="{t["muted"]}">{escape(s)}</text>'
                    for i, s in enumerate(desc))
    body = f'''<rect x=".5" y=".5" width="399" height="127" rx="16" fill="{t['card']}" stroke="{t['line']}"/>
{icon(repo, t)}
<text x="94" y="40" font-size="17" font-weight="700" fill="{t['fg']}">{escape(title)}</text>
{lines}
<circle cx="99" cy="107.500" r="4.500" fill="{LANG_COLORS[lang]}"/>
<text x="110" y="112" font-size="12" fill="{t['fg']}">{lang}</text>
<text x="380" y="112" font-size="12" text-anchor="end" fill="{t['accent']}">{escape(tag)}</text>'''
    # 上下各留 4px 透明边，让相邻两行卡片之间有间距
    return svg(400, 136, f"{title}：{''.join(desc)}", f'<g transform="translate(0 4)">{body}</g>')


def api(path):
    req = urllib.request.Request(f"https://api.github.com/{path}", headers={
        "Accept": "application/vnd.github+json", "User-Agent": "profile-readme",
        "Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)


def fetch_langs():
    """只统计公开的、非 fork 的仓库。"""
    repos, page = [], 1
    while batch := api(f"users/{USER}/repos?per_page=100&page={page}"):
        repos += batch
        page += 1
    names = [r["name"] for r in repos if not (r["fork"] or r["private"]) and r["name"] not in SKIP_REPOS]
    total = {}
    with ThreadPoolExecutor(6) as pool:
        for langs in pool.map(lambda n: api(f"repos/{USER}/{n}/languages"), names):
            for k, v in langs.items():
                total[k] = total.get(k, 0) + v
    if not total:
        sys.exit("没有取到语言数据，保留原来的图片")
    return total


def langs_card(total, t):
    whole = sum(total.values())
    ranked = sorted(total.items(), key=lambda kv: -kv[1])
    top = [(k, v / whole) for k, v in ranked[:7]]
    top.append(("其他", 1 - sum(v for _, v in top)))
    x, bars, legend = 32.0, "", ""
    for i, (name, share) in enumerate(top):
        color = LANG_COLORS.get(name, t["muted"])
        w = share * 776
        bars += f'<rect x="{x:.2f}" y="60" width="{max(w - 2, 1):.2f}" height="12" fill="{color}"/>'
        x += w
        lx, ly = 32 + (i % 4) * 196, 104 + (i // 4) * 28
        legend += (f'<circle cx="{lx + 5}" cy="{ly - 4.5}" r="5" fill="{color}"/>'
                   f'<text x="{lx + 18}" y="{ly}" font-size="14" fill="{t["fg"]}">{escape(name)}'
                   f'<tspan dx="8" fill="{t["muted"]}">{share * 100:.1f}%</tspan></text>')
    body = f'''<rect x=".5" y=".5" width="839" height="155" rx="16" fill="{t['card']}" stroke="{t['line']}"/>
<text x="32" y="38" font-size="15" font-weight="700" fill="{t['fg']}">公开仓库的语言占比</text>
<clipPath id="b"><rect x="32" y="60" width="776" height="12" rx="6"/></clipPath>
<g clip-path="url(#b)">{bars}</g>{legend}'''
    return svg(840, 156, "语言占比：" + "，".join(f"{k} {v * 100:.1f}%" for k, v in top), body)


def main():
    total = fetch_langs() if "--langs" in sys.argv else None
    for name, t in THEMES.items():
        (ASSETS / f"hero-{name}.svg").write_text(hero(t), "utf-8")
        for p in PROJECTS:
            (ASSETS / f"card-{p[0]}-{name}.svg").write_text(card(p, t), "utf-8")
        if total:
            (ASSETS / f"langs-{name}.svg").write_text(langs_card(total, t), "utf-8")


if __name__ == "__main__":
    main()
