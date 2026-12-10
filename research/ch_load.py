import sys, json, pickle, warnings; warnings.filterwarnings('ignore')
sys.path.insert(0, 'scripts')
import fetch_data as FD, intraday, signals as S
SUM = json.load(open('bout11/data/summary.json'))
TIER = {s['t']: s.get('idx') for s in SUM['stocks']}
syms = [t for t, i in TIER.items() if i in ('30', '50', '100', 'TÜM')]
prices = FD.download_prices(syms + ['XU100'])
print('günlük', len(prices))
liquid = [t for t in syms if t in prices and float((prices[t]['Close'] * prices[t]['Volume']).tail(20).mean()) >= S.MIN_TURNOVER]
# 4S: tüm dönem boyunca likit olabilecek hisseler için geniş evren (son 2 yılda herhangi bir ay likit)
wide = [t for t in syms if t in prices and float((prices[t]['Close'] * prices[t]['Volume']).tail(500).rolling(20).mean().max()) >= S.MIN_TURNOVER]
h4 = intraday.load_h4(wide, prices)
pickle.dump({'prices': prices, 'h4': h4, 'tier': TIER}, open('ch_data.pkl', 'wb'))
print('bitti', len(prices), len(h4), len(wide), len(liquid))
