"""Check whether both mainland exchanges have published today's index ticks."""
import datetime as dt
import os
import re
from urllib.request import Request, urlopen

def trading_day(day, data):
    if day.weekday() >= 5:
        return False
    stamps = []
    for symbol in ('sh000001', 'sz399001'):
        row = re.search(r'v_'+symbol+r'="([^"]+)"', data)
        if not row:
            raise ValueError('Missing market status: '+symbol)
        stamps.append(dt.datetime.strptime(row[1].split('~')[30], '%Y%m%d%H%M%S').date())
    if stamps[0] != stamps[1] or stamps[0] > day:
        raise ValueError('Inconsistent market dates')
    return stamps[0] == day

if __name__ == '__main__':
    day = dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).date()
    req = Request('https://qt.gtimg.cn/q=sh000001,sz399001', headers={'User-Agent':'Mozilla/5.0'})
    with urlopen(req, timeout=15) as response:
        active = trading_day(day,response.read().decode('gbk'))
    print(day, 'market open' if active else 'skip: no trading today')
    if 'GITHUB_OUTPUT' in os.environ:
        with open(os.environ['GITHUB_OUTPUT'],'a') as out:
            print('active='+str(active).lower(),file=out)
