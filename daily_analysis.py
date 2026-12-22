"""
每日解读卡片更新器 — 把分类 markdown 写入 t10y3m-dashboard.html 主卡片。

用法: python daily_analysis.py <markdown文件路径>
写入位置: <!-- DAILY_ANALYSIS_START --> 与 <!-- DAILY_ANALYSIS_END --> 之间
同时更新页面顶部日期徽章 #briefDateBadge。

markdown 约定:
  ## 2026-12-11（周五）例报摘要      → 日期 / 星期 / 摘要标题 + 顶部徽章
  ### 🌍 隔夜外盘                    → 一个分类卡片（### 📌 数据源 → 页脚）
  - **加粗** 正文 +0.4% / -3.13%     → 条目；涨红跌绿（中国习惯）
兼容旧格式：无 "### " 时退化为单个卡片。
"""
import html as html_mod
import os
import re
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
DASH = os.path.join(BASE, 't10y3m-dashboard.html')
START = '<!-- DAILY_ANALYSIS_START -->'
END = '<!-- DAILY_ANALYSIS_END -->'
DATE_BADGE_RE = r'(<div class="hero-date" id="briefDateBadge">).*?(</div>)'

# (关键词, data-cat, 标签, 默认图标)
CATS = [
    (('盯盘', '预警', '触发', '风险线'), 'signal', '信号', '⚠️'),
    (('隔夜', '外盘', '美股', '全球', '海外', '欧股'), 'global', '外盘', '🌍'),
    (('新闻', '影响', '政策', '事件', '短期'), 'news', '新闻', '📰'),
    (('A股', '盘面', '指数', '成交', '两市', '午盘', '收盘', '港股'), 'ashare', 'A股', '📉'),
    (('持仓', '个股', '标的', 'ETF', '仓位', '成本'), 'holding', '持仓', '💼'),
    (('预判', '展望', '策略', '操作', '今日'), 'forecast', '预判', '🔭'),
    (('数据', '来源', '备注', '说明', '附注', '免责'), 'meta', '元信息', '📌'),
]

NUM_RE = re.compile(r'([+-]\d+(?:\.\d+)?\s*(?:%|个百分点))')


def classify(title):
    for keys, cat, tag, icon in CATS:
        if any(k in title for k in keys):
            return cat, tag, icon
    return 'global', '要点', '•'


def inline(esc_line):
    """escape 之后再加粗、涨跌着色。"""
    s = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', esc_line)

    def color(m):
        token = m.group(1)
        cls = 'up' if token.lstrip().startswith('+') else 'down'
        return '<span class="%s">%s</span>' % (cls, token)

    s = NUM_RE.sub(color, s)
    return re.sub(r'\[原文\]\((https?://[\w.-]+\.sina\.com\.cn/[\w./-]+)\)$',
                  r'<a href="\1" target="_blank" rel="noopener noreferrer" style="color:inherit;text-decoration:underline">原文</a>', s)


def md_to_html(text):
    lines = [l.rstrip() for l in text.strip().split('\n')]
    date, week, summary = '', '', '例报摘要'
    sections = []          # [(cat, tag, icon, title, [items])]
    foot = []
    cur = None

    for raw in lines:
        if not raw.strip():
            continue
        if raw.startswith('## '):
            head = raw[3:].strip()
            m = re.search(r'(\d{4}-\d{2}-\d{2})', head)
            if m:
                date = m.group(1)
            mw = re.search(r'[（(](周.)[）)]', head)
            if mw:
                week = mw.group(1)
            rest = re.sub(r'\d{4}-\d{2}-\d{2}|[（(]周.[）)]', '', head).strip(' ·-')
            if rest:
                summary = rest
            continue
        if raw.startswith('### '):
            body = raw[4:].strip()
            parts = body.split(None, 1)
            icon, title = (parts[0], parts[1]) if len(parts) == 2 else ('•', parts[0])
            cat, tag, default_icon = classify(title)
            if not icon or icon.startswith('#'):
                icon = default_icon
            cur = {'cat': cat, 'tag': tag, 'icon': icon, 'title': title, 'items': [], 'foot': cat == 'meta'}
            sections.append(cur)
            continue
        if raw.startswith('- '):
            item = inline(html_mod.escape(raw[2:].strip()))
            if cur and cur['foot']:
                foot.append(item)
            elif cur:
                cur['items'].append(item)
            else:
                # 旧格式：没有 ### 时兜底成一个卡片
                cur = {'cat': 'global', 'tag': '要点', 'icon': '📋',
                       'title': summary, 'items': [item], 'foot': False}
                sections.append(cur)
            continue
        # 普通行
        item = inline(html_mod.escape(raw.strip()))
        if cur and cur['foot']:
            foot.append(item)
        elif cur:
            cur['items'].append(item)

    out = []
    out.append('    <div class="brief-summary">')
    if date:
        out.append('      <span class="brief-date">%s</span>' % date)
    if week:
        out.append('      <span class="brief-week">%s</span>' % week)
    out.append('      <h3>%s</h3>' % html_mod.escape(summary))
    out.append('    </div>')

    cards = [s for s in sections if not s['foot']]
    if cards:
        out.append('    <div class="brief-grid">')
        for s in cards:
            out.append('      <section class="sec" data-cat="%s">' % s['cat'])
            out.append('        <div class="sec-head"><span class="sec-icon">%s</span><h4>%s</h4><span class="sec-tag">%s</span></div>'
                       % (s['icon'], html_mod.escape(s['title']), s['tag']))
            out.append('        <ul class="sec-list">')
            for it in s['items']:
                out.append('          <li>%s</li>' % it)
            out.append('        </ul>')
            out.append('      </section>')
        out.append('    </div>')

    out.append('    <div class="brief-foot">')
    if foot:
        for f in foot:
            out.append('      <div>%s</div>' % f)
    out.append('      <div>本报告由 WorkBuddy 每工作日 10:00 自动生成 · 红色为涨 / 绿色为跌 · 仅供参考，不构成投资建议</div>')
    out.append('    </div>')
    return '\n'.join(out), date, week


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    md_path = sys.argv[1]
    with open(md_path, 'r', encoding='utf-8') as f:
        raw = f.read()
        from holdings import render
        summary, raw = render(raw)
        content, date, week = md_to_html(raw)
        content = summary + content
    with open(DASH, 'r', encoding='utf-8') as f:
        dash = f.read()
    if START not in dash or END not in dash:
        print('ERROR: markers not found in dashboard')
        sys.exit(1)

    head, rest = dash.split(START, 1)
    _, tail = rest.split(END, 1)
    dash = head + START + '\n' + content + '\n  ' + END + tail

    if date:
        badge = '%s · %s' % (date, week) if week else date
        dash, n = re.subn(DATE_BADGE_RE, lambda m: m.group(1) + badge + m.group(2), dash, count=1)
        if not n:
            print('WARN: date badge element not found, skipped')

    with open(DASH, 'w', encoding='utf-8') as f:
        f.write(dash)
    print('Daily analysis injected from %s (%d chars html, date=%s)'
          % (md_path, len(content), date or 'n/a'))


if __name__ == '__main__':
    main()
