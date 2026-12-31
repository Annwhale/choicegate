"""Figure 7 from the stored stress tests."""
import json
from pathlib import Path
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
root=Path(__file__).resolve().parents[1]
a=json.loads((root/'data/sensitivity_results.json').read_text())['May18']
mpl.rcParams.update({'font.size':9,'pdf.fonttype':42,'axes.spines.top':False,'axes.spines.right':False,
    'axes.spines.left':False,'axes.spines.bottom':False,'axes.axisbelow':True,'text.color':'#1e3a5f'})
navy,red='#1E5078','#AD4121'
fig,(ax,b)=plt.subplots(1,2,figsize=(6.28,2.35),gridspec_kw={'width_ratios':[1.52,1]})
fig.subplots_adjust(left=.09,right=.99,bottom=.23,top=.8,wspace=.32)
for p in (ax,b):
    p.tick_params(length=0,pad=4,labelsize=8)
    p.grid(axis='y',lw=.45,color='#d3dbe2')
    p.axhline(0,lw=.9,color='#445261')
ax.set_title('a   One extra fish after 7 checks',loc='left',fontsize=9.5,weight='bold',pad=10)
ax.set(xticks=range(1,13),ylim=(-125,108),yticks=[-100,-50,0,50,100],xlabel='Sample number on Camera 2',ylabel='Upper bound (fish-s)')
for (r,i),u,_ in a['1']['tests']:
    if r:continue
    color=red if u>=0 else navy
    ax.vlines(i+1,-97,u,color=color,lw=1.6)
    ax.plot(i+1,u,'o',ms=4.5,color=color)
    if u>=0:ax.text(i+1,u+8,f'+{u}',ha='center',va='bottom',fontsize=8,color=color)
ax.axhline(-97,color=navy,ls=':',lw=.9)
for r,i in a['decision_full'][2]:
    if r==0:ax.plot(i+1,-97,'x',color='#646f7a',ms=5)
b.set_title('b   Worst upper bound',loc='left',fontsize=9.5,weight='bold',pad=10)
b.set(xlim=(-.55,3.55),ylim=(-250,325),yticks=[-200,-100,0,100,200,300],xticks=range(4),xticklabels=['7','8','7','9'],xlabel='Checks')
for j,d in enumerate(['1','2']):
    for k,u in enumerate([max(t[1] for t in a[d]['tests']),a[d]['extend'][1]]):
        x=j*2+k
        color=red if u>=0 else navy
        b.bar(x,u,width=.54,color=color)
        b.text(x,u+(12 if u>=0 else -12),f'{u:+d}'.replace('-','−'),ha='center',va='bottom' if u>=0 else 'top',fontsize=8,color=color)
b.axvline(1.5,color='#c4ced8',lw=.65)
b.text(.5,245,'1 fish',ha='center',fontsize=8)
b.text(2.65,125,'2 fish',ha='center',fontsize=8)
dest=root/'manuscript/figures'
dest.mkdir(parents=True,exist_ok=True)
fig.savefig(dest/'fig7_sensitivity.pdf',metadata={'CreationDate':None})
