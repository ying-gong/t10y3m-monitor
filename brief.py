"""Generate a dated, source-labelled snapshot using public feeds."""
import datetime as dt
import json, re, time, math
from urllib.request import Request, urlopen
from urllib.parse import urlsplit
from pathlib import Path

BJ = dt.timezone(dt.timedelta(hours=8))
now = dt.datetime.now(BJ)
day = now.strftime('%Y-%m-%d')
lines = [f"## {day}（周{'一二三四五六日'[now.weekday()]}）{now:%H:%M} 盘面简报"]
def section(title):
    lines.append('\n### '+title)
def item(s):
    lines.append('- '+s)
def get(url, encoding='utf8'):
    for i in range(3):
        try:
            req = Request(url, headers={'User-Agent':'Mozilla/5.0','Referer':'https://finance.sina.com.cn/'})
            with urlopen(req,timeout=12) as f:
                return f.read().decode(encoding)
        except Exception:
            if i == 2:
                raise
            time.sleep(i+1)

def quotes(url,sep):
    raw=get(url,'gbk')
    return {k:v.split(sep) for k,v in re.findall(r'(?:v_|hq_str_)([\w.]+)="([^"]+)"',raw)}

us=['us.IXIC','us.INX','us.DJI']
cn=['sh000001','sz399001','sz399006']
fund=['sz159509','sz159558','sh600030','sz002555','sh518850','sh512890']
q=quotes('https://qt.gtimg.cn/q='+','.join(us+cn+fund),'~')
def value(k,n=3):
    v=float(q[k][n])
    if not math.isfinite(v) or (n==3 and v<=0):
        raise ValueError(k)
    return v
def stamp(k):
    s=q[k][30]
    return dt.datetime.strptime(s,'%Y-%m-%d %H:%M:%S' if k in us else '%Y%m%d%H%M%S')
def today(k):
    return stamp(k).date()==now.date()
def rows(keys):
    for k in keys:
        t=stamp(k)
        item(f'{q[k][1]} {k[2:]} **{q[k][3]}**（{value(k,32):+.2f}%）· {t:%m-%d %H:%M}')
if not all(today(k) for k in cn):
    raise ValueError('Missing current trading session')
section('🌍 全球市场 · 隔夜外盘与 A 股')
rows(us)
rows(cn)
section('📰 财经新闻 · 北京时间')
news=[]
try:
    feed=json.loads(get('https://feed.mix.sina.com.cn/api/roll/get?pageid=153&lid=2516&num=100&page=1'))['result']['data']
    for a in feed:
        t=dt.datetime.fromtimestamp(int(a['ctime']),BJ)
        title=' '.join(a['title'].split()).replace('*','')[:90]
        u=a['url']
        host=urlsplit(u).hostname or ''
        if not host.endswith('.sina.com.cn') or not re.fullmatch(r'https?://[\w./-]+',u):
            continue
        if not dt.timedelta(0)<=now-t<dt.timedelta(hours=24) or any(title==x[1] for x in news):
            continue
        rank=2 if re.search('黄金|芯片|半导体|券商|中信证券|三七互娱|游戏|纳指',title) else int(bool(re.search('央行|美联储|利率|国债|人民币|沪指|创业板',title)))
        news.append((rank,title,t,u))
except Exception as exc:
    print('::warning::news feed',type(exc).__name__)
for _,title,t,u in sorted(news,key=lambda x:(x[0],x[2]),reverse=True)[:5]:
    impact = next((v for k,v in [
        ('芯片|半导体','关注设备订单和资本开支能否兑现，海外走势不能直接等同于国内设备需求'),
        ('黄金|美联储|利率|国债','利率上行可能压制黄金和成长股估值，回落则压力缓解'),
        ('证券|券商|成交','成交放大有利于券商经纪业务'),
        ('游戏|三七互娱','关注新品能否带来持续流水'),
        ('AI|科技|纳指','科技股波动可能传导至纳指科技 ETF，另需留意溢价')
    ] if re.search(k,title)), '与个别持仓的直接关联尚待核实')
    item(f'{t:%m-%d %H:%M} {title} · {impact} [原文]({u})')
if not news:
    item('新浪财经近24小时未取得可核验新闻。')
    print('::warning::no fresh headlines')
section('📉 沪深成交')
if today(cn[0]) and today(cn[1]):
    turnover=sum(value(k,37) for k in cn[:2])/1e8
    status=('缩量' if turnover<1.4 else '活跃' if turnover>=1.8 else '中间区间') if all(stamp(k).hour>=15 for k in cn[:2]) else '盘中累计，不与全天阈值比较'
    item(f'沪深合计 {turnover:.3f} 万亿元，{status}。全天参考线 1.4 / 1.8 万亿元。')
section('💱 金汇与基金估值')
premium=None
k=fund[0]
try:
    nav=value(k,78)
    p=100*(value(k)/nav-1)
    if not today(k) or nav<=0 or abs(p-value(k,77))>.15:
        raise ValueError
    premium=p
    item(f'159509 参考溢价 **{p:.2f}%**（参考净值 {nav:.4f}），{"高于" if p>25 else "不高于"} 25% 监测线，非最终净值。')
except (IndexError,ValueError,ZeroDivisionError):
    item('159509 溢价暂无法核验。')
if today(fund[-1]) and today(cn[-1]):
    diff=value(fund[-1],32)-value(cn[-1],32)
    item(f'512890 {"已达" if value(fund[-1])<=1.2 else "未达"} ≤1.20 参考线，较创业板指 {diff:+.2f} 个百分点。')
try:
    fx=quotes('https://hq.sinajs.cn/list=hf_XAU,fx_susdjpy',',')
except Exception:
    fx={}
for key,n,clock,label in [('hf_XAU',0,6,'现货黄金（美元/盎司）'),('fx_susdjpy',8,0,'USDJPY')]:
    try:
        a=fx[key]
        v=float(a[n])
        if day not in a or not 0<v<1e6:
            raise ValueError
        signal=('跌破 3700' if v<3700 else '未跌破 3700') if n==0 else ('二级预警 ≤148' if v<=148 else '一级预警 ≤155' if v<=155 else '高于 155')
        item(f'{label} **{v:.2f}** · {a[clock]}，{signal}。')
    except (KeyError,IndexError,ValueError):
        item(label+' 今日数据暂缺。')
from holdings import build
overview=build(q, fund, stamp, now, premium)
lines[1:1]=overview
section('🔭 指数表现')
if all(today(k) for k in cn):
    up=sum(value(k,32)>0 for k in cn)
    item(f'三大指数中 {up} 个上涨。收盘后复核成交额和创业板相对表现，盘中信号可能变化。')
else:
    item('指数日期不齐，暂不判断当日走势。')
section('📌 数据源')
item(f'采集于北京时间 {now:%Y-%m-%d %H:%M}。腾讯行情（美股为美东时间，A股为北京时间），新浪财经滚动新闻、现货金和美元兑日元。报价可能延迟，仅供信息参考，不构成投资建议。')
Path('daily_brief.md').write_text('\n'.join(lines)+'\n',encoding='utf8')
