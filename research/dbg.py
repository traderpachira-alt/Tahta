exec(open('friend.py').read().split('for L in')[0])
D=run(14)
print('en kötü', D.pct.min(), 'en iyi', D.pct.max())
same=D.groupby('d0').size(); print('aynı gün sinyal ort', same.mean().round(1), 'en fazla', same.max())
# aynı gün sinyaller içinde kısa süreli olanların getirisi
D['short']=D.bars<=2
print('<=2 gün ort %', round(D[D.short].pct.mean()*100,2), ' >2 gün ort %', round(D[~D.short].pct.mean()*100,2))
