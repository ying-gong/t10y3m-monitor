"""Build a human-readable snapshot and render the same rows on GitHub Pages."""
from html import escape

DRIVERS = [
 ('纳指科技','优先核对场内溢价，溢价收窄可能抵消指数反弹','科技盈利若能消化高利率，指数有上行空间，ETF 仍有溢价回落风险'),
 ('半导体设备','观察板块成交和设备订单，若反弹缺乏量能则仍有抛压','资本开支持续增长利于设备需求，扩产放缓则需下调预期'),
 ('中信证券','若两市交投持续回暖，券商有修复机会','融资需求与交易活跃度提升有利收入，市场低迷则承压'),
 ('三七互娱','关注新品上线与流水，缺少业绩验证时防范冲高回落','留存和投放回报改善才有利于利润增长，获客成本是风险'),
 ('黄金ETF','美债实际利率回落有利于金价修复，反之反弹受限','降息和避险需求可能支持黄金，人民币升值会削弱本币回报'),
 ('红利低波','成长板块回落时可能相对占优，风格切换时警惕回撤','持续分红支撑长期回报，企业盈利下滑或削减分红会削弱这一判断')]

def build(q, funds, stamp, now, premium):
    rows = []
    moves = []
    for i, (k,(name,short,long)) in enumerate(zip(funds,DRIVERS)):
        x=q[k]
        t=stamp(k)
        if t.date()!=now.date() or (now.hour in (10,14) and now.minute>=30 and (t.hour,t.minute)<(now.hour,30)):
            raise ValueError('Stale holding '+k)
        price,prev,change,high,low=[x[j] for j in (3,4,32,33,34)]
        v,h,l,d=map(float,(price,high,low,change))
        if not (0<l<=v<=h and float(prev)>0 and -100<d<100):
            raise ValueError(k)
        moves.append((d,name))
        pos=(v-l)/(h-l) if h>l else .5
        action='持有'
        if i==0 and (premium is None or premium>25):
            action='观望'
            tip=f'溢价未回落或未核清前不加仓，跌破 {low} 留意减仓风险'
        elif d<0 and pos<.35:
            action='观望'
            tip=f'先等 {low} 企稳，跌破不急买，收复 {high} 再评估加仓'
        elif i==5:
            tip=f'回踩 {low} 企稳可考虑分批加仓，跌破则等待'
        elif d>0:
            tip=f'突破 {high} 站稳继续持有，冲高回落可考虑分批卖出'
        else:
            tip=f'若跌破 {low} 且反抽未收回，可考虑减仓'
        view='偏向收涨' if d>.3 else '偏向收跌' if d<-.3 else '预计围绕前收震荡'
        if t.hour>=15:
            view='已收盘，以实际涨跌为准'
        rows.append(' | '.join([name,k[2:],price,f'{d:+.2f}%',action,tip,low,high,prev,t.strftime('%H:%M:%S'),view,short,long]))
    lead=f'{now:%Y-%m-%d %H:%M} 北京时间 · 六项持仓中 {sum(d>0 for d,_ in moves)} 涨、{sum(d<0 for d,_ in moves)} 跌。相对领先的是{max(moves)[1]}，相对落后的是{min(moves)[1]}。'
    if premium is not None and premium>25:
        lead+=f' 纳指科技参考溢价 {premium:.2f}%，净值可能滞后，暂不追价。'
    return ['', '### 今日持仓操作参考' ,lead,'标的 | 代码 | 现价 | 涨跌 | 建议 | 操作条件 | 日低 | 日高 | 前收 | 时间 | 收盘预判 | 1–3周 | 6–12个月',' | '.join(['---']*13),*rows,'']

def render(raw):
    marker='### 今日持仓操作参考\n'
    if marker not in raw:
        return '',raw
    first,body=raw.split(marker,1)
    table,rest=body.split('\n### ',1)
    lines=table.strip().splitlines()
    out=['''<style>
    .positions{font-size:15px;line-height:1.7;margin:12px 0 24px;font-variant-numeric:tabular-nums}
    .positions details{border-bottom:1px solid #94a3b855;padding:13px 4px}
    .positions summary{cursor:pointer;list-style:none}
    .positions .quote{display:grid;grid-template-columns:1.4fr 1fr 1fr 1fr;align-items:center;gap:4px}
    .positions .guide{background:#12847f14;border-radius:12px;padding:14px}
    .positions small{opacity:.8}.positions .notes{padding:10px 12px;border-left:3px solid #31958d;margin-top:10px}
    .positions a{color:inherit;text-decoration:underline}
    @media(max-width:580px){.positions .quote{font-size:13px;grid-template-columns:1.4fr .8fr 1fr .8fr}.positions .quote small{display:block}.positions{font-size:14px}}
    </style><div class="positions" id="positions">''',f'<div class="guide"><b>{escape(lines[0])}</b><br>今日持仓操作参考 · 场内价（元） · 点击任一行查看三周期研判</div>']
    for line in lines[3:]:
        name,code,p,d,a,tip,l,h,prev,t,view,short,long=map(escape,line.split(' | '))
        color='up' if d.startswith('+') else 'down'
        width=float(h)-float(l)
        where=100*(float(p)-float(l))/width if width else 50
        out.append(f"""<details><summary><div class="quote"><b>{name} <small>{code}</small></b><b>{p}</b><b class="{color}">{d}</b><b>{a} ⌄</b></div>{tip}</summary>
        <div class="notes"><small>腾讯行情 {t} · 前收 {prev} · 日低 {l} · 日高 {h}</small>
        <div style="height:5px;border-radius:4px;background:#96aabb50;margin:14px 6px">
        <div style="position:relative;left:{where:.1f}%;top:-4px;transform:translateX(-50%);border-radius:50%;width:13px;height:13px;background:#168b84"></div></div>
        <small>现价位于日内区间的 {where:.0f}% 处 · 左侧为低点，右侧为高点</small>
        <p><b>今日</b>　按相对前收的盘中走势，{view}。若价格跨过前收并站稳，需重估。</p>
        <p><b>1–3 周</b>　{short}。</p><p><b>6–12 个月</b>　{long}。</p>
        <p><b>支撑 {l}</b>　守住仍有企稳机会，跌破且未收回则下行风险增加。</p>
        <p><b>压力 {h}</b>　站稳有利于延续反弹，冲高回落则警惕卖压。</p></div></details>""")
    out.append('<small>日内高低点仅作临时观察线。以上为规则推演，信心较低，未计入个人成本与仓位。报价可能延迟，不构成投资建议。</small></div>')
    return ''.join(out),first+'### '+rest
