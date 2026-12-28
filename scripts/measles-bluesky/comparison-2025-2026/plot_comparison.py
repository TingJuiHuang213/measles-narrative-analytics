"""Render descriptive within-window shape comparisons. No cross-year volume normalization."""
from pathlib import Path
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
P=Path(__file__).resolve().parent
a=pd.read_csv(P/'aligned_2025_weekly.csv',parse_dates=['week_start']); b=pd.read_csv(P/'aligned_2026_prior_weekly.csv',parse_dates=['week_start'])
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False})
colors={'literal_measles_posts':'#176B86','gt_us':'#D18A27','cdc_recovered':'#733E80','cdc_later_snapshot':'#733E80','cdc_us_cases':'#733E80'}
fig,axes=plt.subplots(2,1,figsize=(10.6,6.5),layout='constrained')
for ax,d,c,lab in [(axes[0],a,'cdc_recovered','2025 | 48 weeks (Jan 5–Nov 30)'),(axes[1],b,'cdc_us_cases','2026 | 14 weeks (Sep 6–Dec 6)')]:
    for k,n in [('literal_measles_posts','Bluesky literal matches'),('gt_us','US Google Trends'),(c,'US CDC weekly cases')]:
        ax.plot(d.week_start,100*d[k]/d[k].max(),color=colors[k],label=n,lw=2.2)
        ix=d[k].idxmax(); ax.scatter(d.loc[ix,'week_start'],100,color=colors[k],s=24,zorder=4)
    ax.set_title(lab,loc='left',fontweight='bold',color='#173048')
    ax.set_ylim(0,110); ax.set_yticks([0,25,50,75,100]); ax.grid(axis='y',alpha=.18)
    ax.set_ylabel('% of own window max');ax.xaxis.set_major_locator(mdates.AutoDateLocator(minticks=5,maxticks=9))
    ax.xaxis.set_major_formatter(mdates.DateFormatter('%b %d'))
    ax.tick_params(axis='x',labelsize=9)
axes[0].legend(loc='upper right',frameon=False,ncol=1,fontsize=9)
fig.savefig(P/'weekly_shape_comparison.png',dpi=180,bbox_inches='tight')
