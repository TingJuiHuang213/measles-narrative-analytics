"""Generate figure outputs from aggregate tables only."""
from pathlib import Path
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
P=Path(__file__).resolve().parent
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False})
t=pd.read_csv(P/'event_window_content.csv')
labels=['Nov 11–13','Nov 14','Nov 15–16','Nov 17–18','Nov 19–21','Sep 13–19 PA mention','Sep 13–19 all']
keys=['elimination_topic','mortality_topic','pregnancy_topic','source_cue','outbreak_update_cue','institution_politics_cue']
names=['Elimination','Mortality','Pregnancy / newborn','Source / link','Outbreak update','Institution / politics']
M=t[keys].div(t.literal_posts,axis=0)*100
fig,ax=plt.subplots(figsize=(10.4,4.6),layout='constrained')
im=ax.imshow(M,cmap='Blues',vmin=0,vmax=80,aspect='auto')
ax.set_xticks(range(len(names)),names,rotation=23,ha='right');ax.set_yticks(range(len(labels)),[f'{l} (n={n:,})' for l,n in zip(labels,t.literal_posts)])
for i in range(len(labels)):
 for j in range(len(names)):ax.text(j,i,f'{M.iloc[i,j]:.1f}%',ha='center',va='center',color='white' if M.iloc[i,j]>45 else '#183449',fontsize=10)
ax.set_title('Event-window content cues: % of literal measles matches',loc='left',fontweight='bold',color='#183449')
fig.colorbar(im,ax=ax,label='% of literal posts',shrink=.8);fig.savefig(P/'event_content_shares.png',dpi=180,bbox_inches='tight');plt.close(fig)
w=pd.read_csv(P/'aligned_weekly_content.csv',parse_dates=['week_start'])
fig,axes=plt.subplots(2,1,figsize=(10.4,5.7),layout='constrained')
for k,n,c in [('literal_posts','Bluesky literal','#176b86'),('gt_us','US Google Trends','#d18a27'),('cdc_us_cases','CDC cases','#733e80')]:
 axes[0].plot(w.week_start,100*w[k]/w[k].max(),marker='o',ms=3,label=n,color=c,lw=2)
axes[0].set_ylabel('% of own max');axes[0].set_title('Unchanged 14-week primary comparison',loc='left',fontweight='bold');axes[0].legend(frameon=False,ncol=3,loc='upper left',fontsize=9)
for k,n,c in [('elimination_topic','Elimination status','#176b86'),('mortality_topic','Mortality','#bc6a43'),('experience_cue','Experience cue','#648b64'),('outbreak_update_cue','Outbreak-update cue','#733e80')]:
 axes[1].plot(w.week_start,w[k],marker='o',ms=3,label=n,color=c,lw=2)
axes[1].set_title('Overlapping content cues (weekly counts, not validated intent)',loc='left',fontweight='bold');axes[1].set_ylabel('Literal posts');axes[1].legend(frameon=False,ncol=2,loc='upper left',fontsize=9)
for a in axes:
 a.axvspan(pd.Timestamp('2026-11-08'),pd.Timestamp('2026-11-21'),color='#a5c2cc',alpha=.15)
 a.grid(axis='y',alpha=.2);a.xaxis.set_major_formatter(mdates.DateFormatter('%b %d'));a.xaxis.set_major_locator(mdates.WeekdayLocator(byweekday=mdates.SU,interval=2));a.set_ylim(bottom=0)
fig.savefig(P/'weekly_content_signals.png',dpi=180,bbox_inches='tight');plt.close(fig)
m=pd.read_csv(P/'content_signal_metrics.csv');p=pd.read_csv(P/'prior_case_sensitivity.csv')
order=['all_14','omit_nov15','omit_nov8_and_nov15'];wn=['All weeks','Exclude Nov 15','Exclude Nov 8 + 15']
fig,ax=plt.subplots(figsize=(10.4,3.4),layout='constrained');x=np.arange(3)
v1=[int((m[m.window==k].loo_gt_plus_signal_mae<m[m.window==k].loo_gt_only_mae).sum()) for k in order]
v2=[int((p[p.window==k].loo_gt_prior_cdc_plus_signal_mae<p[p.window==k].loo_gt_prior_cdc_mae).sum()) for k in order]
bars1=ax.bar(x-.19,v1,.35,label='GT-only baseline',color='#176b86');bars2=ax.bar(x+.19,v2,.35,label='GT + prior CDC baseline*',color='#d18a27')
ax.bar_label(bars1,labels=[f'{x}/24' for x in v1],padding=4);ax.bar_label(bars2,labels=[f'{x}/24' for x in v2],padding=4)
ax.set_xticks(x,wn);ax.set_ylim(0,24);ax.set_yticks([0,6,12,18,24]);ax.set_ylabel('Signals with lower LOO MAE');ax.grid(axis='y',alpha=.16);ax.legend(frameon=False,loc='upper right')
ax.set_title('Improvement counts depend on the comparison window and baseline',loc='left',fontweight='bold');fig.savefig(P/'reconstruction_sensitivity.png',dpi=180,bbox_inches='tight');plt.close(fig)
