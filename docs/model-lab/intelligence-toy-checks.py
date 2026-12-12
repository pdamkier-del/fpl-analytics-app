"""Independent arithmetic checks of I01/I04 expected examples, not FPL runtime tests.
Run with Python 3; no dependencies, network, owner data or deployment.
"""
import itertools
import math
import statistics

# C06/CR04: two active slots, fixed legal fillers, fixed captain, 2 FT.
opts = [(50,5,'A'),(40,4,'B')], [(60,3,'C'),(70,7,'D')]
rows = []
for d,m in itertools.product(*opts):
    if d[0]+m[0] <= 110:
        rows.append((d[2]+m[2],d[1]+m[1]-8))
assert max(rows,key=lambda a:a[1]) == ('BD',3)
print('C06/CR04: exact feasible bundles', rows)

# CR07: paired independent toy values.
x = [-1,0,1,2]
mean = statistics.mean(x)
sd = statistics.stdev(x)
se = sd/math.sqrt(len(x))
ci = (mean-1.96*se,mean+1.96*se)
assert math.isclose(mean,.5) and math.isclose(sd,math.sqrt(5/3)) and ci[0]<0<ci[1]
print('CR07: mean, sd, se, CI',mean,sd,se,ci)

# CR09: covariance is not an expected-score penalty.
for b,cv,var in [([0,6],9,36),([6,0],-9,0)]:
    a = [0,6]
    c = sum((u-statistics.mean(a))*(v-statistics.mean(b)) for u,v in zip(a,b))/2
    z = [u+v for u,v in zip(a,b)]
    assert c == cv and statistics.pvariance(z) == var and statistics.mean(z) == 6
    print('CR09: covariance, mean total, variance',c,statistics.mean(z),statistics.pvariance(z))

# C01: two chips, five eligible rounds.
cells = [(bb,fh) for bb,fh in itertools.product([None,15,16,17,18,19],repeat=2)
         if bb is None or fh is None or bb!=fh]
assert len(cells)==31
print('C01:',len(cells),'chip timings')

# C03/CR06: fixed-policy BB gain net of normal autosub.
bench = [6,2]
auto = [6,0]
assert statistics.mean(bench)-statistics.mean(auto)==1
print('C03/CR06: fixed-policy BB gain',statistics.mean(bench)-statistics.mean(auto))
print('5 independent arithmetic checks passed; not model integration tests.')
