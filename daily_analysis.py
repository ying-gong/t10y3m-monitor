"""
每日解读卡片更新器 — 把 markdown 格式的例报摘要写入 t10y3m-dashboard.html
用法: python daily_analysis.py <markdown文件路径>
写入位置: <!-- DAILY_ANALYSIS_START --> 与 <!-- DAILY_ANALYSIS_END --> 之间
支持: 段落 / **加粗** / "- " 列表 / "## " 小标题(渲染为加粗段落)
"""
import html as html_mod
import os
import re
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
DASH = os.path.join(BASE, 't10y3m-dashboard.html')
START = '<!-- DAILY_ANALYSIS_START -->'
END = '<!-- DAILY_ANALYSIS_END -->'


def md_to_html(text):
    text = text.strip()
    out = []
    in_list = False
    for line in text.split('\n'):
        line = line.rstrip()
        if not line.strip():
            if in_list:
                out.append('</ul>')
                in_list = False
            continue
        esc = html_mod.escape(line.strip())
        esc = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', esc)
        if esc.startswith('## '):
            if in_list:
                out.append('</ul>')
                in_list = False
            out.append(f'<p style="margin-top:10px;">{esc[3:]}</p>')
        elif esc.startswith('- '):
            if not in_list:
                out.append('<ul style="margin:6px 0 6px 18px;padding:0;">')
                in_list = True
            out.append(f'<li style="margin:3px 0;">{esc[2:]}</li>')
        else:
            if in_list:
                out.append('</ul>')
                in_list = False
            out.append(f'<p style="margin:8px 0;">{esc}</p>')
    if in_list:
        out.append('</ul>')
    return '\n'.join(f'    {l}' for l in out)


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    md_path = sys.argv[1]
    with open(md_path, 'r', encoding='utf-8') as f:
        content = md_to_html(f.read())
    with open(DASH, 'r', encoding='utf-8') as f:
        dash = f.read()
    if START not in dash or END not in dash:
        print('ERROR: markers not found in dashboard')
        sys.exit(1)
    head, rest = dash.split(START, 1)
    _, tail = rest.split(END, 1)
    new = head + START + '\n' + content + '\n  ' + END + tail
    with open(DASH, 'w', encoding='utf-8') as f:
        f.write(new)
    print(f'Daily analysis injected from {md_path} ({len(content)} chars html)')


if __name__ == '__main__':
    main()
