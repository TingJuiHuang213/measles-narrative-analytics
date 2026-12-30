"""Recreate the dated-evidence ledger, no future weekly data at B1 issue date."""
from pathlib import Path
import pandas as pd
import json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parent
I=ROOT/'inputs'; O=ROOT/'results'; O.mkdir(exist_ok=True)
national=pd.concat([pd.read_csv(I/'b1_observed_vintages.csv'),pd.read_csv(I/'new_national_evidence.csv')],ignore_index=True)
national.public_evidence_date=pd.to_datetime(national.public_evidence_date)
national=national.sort_values(['window','public_evidence_date'])
assert national.public_evidence_date.is_unique
weekly=pd.read_csv(I/'extended_weekly_aligned.csv',parse_dates=['week_start'])
weekly['week_end_exclusive']=weekly.week_start+pd.Timedelta(days=7)
# Only compare to the last completed attention week. Data retrieved retrospectively,
# so these values are not certified historical vintages, even if the week had ended.
merged=pd.merge_asof(national.sort_values('public_evidence_date'),weekly.sort_values('week_end_exclusive'),left_on='public_evidence_date',right_on='week_end_exclusive',direction='backward')
merged['attention_week_age_days']=(merged.public_evidence_date-merged.week_end_exclusive).dt.days
fields=['window','public_evidence_date','cutoff_date','year','reported_total','source_type','source_url','precision_note','source_family','week_start','week_end_exclusive','attention_week_age_days','literal_measles_posts','gt_us_common_scale','cdc_cases']
merged=merged[fields].rename(columns={'cdc_cases':'B2_revised_previous_completed_week','literal_measles_posts':'Bluesky_retrospective_previous_completed_week','gt_us_common_scale':'Search_retrospective_previous_completed_week'})
# Do not carry stale weekly values forward to later dates.
cols=merged.columns[-3:]
merged.loc[merged.attention_week_age_days>=7,cols]=float('nan')
merged.loc[merged.attention_week_age_days>=7,['week_start','week_end_exclusive']]=pd.NaT
merged['caution']='National B1 cumulative annual reported count vs B2 weekly revised rash-onset incidence; not equivalent. Attention values are retrospectively retrieved; true real-time vintages not established.'
merged.to_csv(O/'national_b1_b2_context.csv',index=False)
regional=pd.read_csv(I/'regional_releases_new.csv')
pa=pd.read_csv(I/'pa_source_inventory.csv')
pa=pa.assign(window='W3',scope='Pennsylvania statewide reported total',note='Previous study dated state source; statewide total, not national annual or outbreak-specific')
pa=pa.rename(columns={'url':'source_url'})[regional.columns]
regional=pd.concat([regional,pa],ignore_index=True).sort_values('date')
regional.to_csv(O/'regional_public_release_ledger.csv',index=False)
sc=pd.read_csv(I/'sc_mmwr_table.csv',parse_dates=['line_list_date'])
sc['missing_vs_final']=sc.final_cumulative-sc.provisional_cumulative
sc['gap_pct_of_final']=100*sc.missing_vs_final/sc.final_cumulative
sc['cumulative_capture_pct']=100*sc.provisional_cumulative/sc.final_cumulative
sc['nowcast_interval_covers_final']=(sc.nowcast_low<=sc.final_cumulative)&(sc.final_cumulative<=sc.nowcast_high)
sc.to_csv(O/'sc_revision_audit.csv',index=False,float_format='%.3f')
assert len(sc)==12 and sc.missing_vs_final.ge(0).all()
fig,ax=plt.subplots(2,1,figsize=(8.8,5.7),sharex=True,layout='constrained')
ax[0].plot(sc.line_list_date,sc.provisional_cumulative,'o-',color='#126B75',label='Provisional at line-list date')
ax[0].plot(sc.line_list_date,sc.final_cumulative,'o-',color='#C36A38',label='Final through same date (March 17 vintage)')
ax[0].set_ylabel('Cumulative onset cases');ax[0].legend(loc='upper left',fontsize=8,frameon=False)
ax[1].plot(sc.line_list_date,sc.cumulative_capture_pct,'o-',color='#126B75',label='Cumulative fraction captured')
ax[1].plot(sc.line_list_date,sc.recent_14d_capture_pct,'s--',color='#C36A38',label='Recent 14-day fraction captured')
ax[1].set_ylabel('% of final cases');ax[1].set_ylim(0,105);ax[1].axhline(100,color='#888888',lw=.7);ax[1].legend(loc='lower right',fontsize=8,frameon=False)
for a in ax:a.spines[['top','right']].set_visible(False);a.grid(axis='y',alpha=.2)
fig.autofmt_xdate(rotation=25);fig.savefig(O/'sc_reporting_revision.png',dpi=165);plt.close(fig)
jan=sc.loc[sc.line_list_date==pd.Timestamp('2026-01-06')].iloc[0]
summary={'national_evidence_rows':len(national),'new_national_rows':len(national)-10,'regional_release_rows':len(regional),'new_regional_rows':10,'sc_pairs':len(sc),'sc_gap_pct_min':float(sc.gap_pct_of_final.min()),'sc_gap_pct_max':float(sc.gap_pct_of_final.max()),'jan6_provisional':int(jan.provisional_cumulative),'jan6_final':int(jan.final_cumulative),'jan6_gap_pct':float(jan.gap_pct_of_final),'jan6_recent_14d_capture_pct':float(jan.recent_14d_capture_pct),'last_completed_week_match_count':int(merged[cols[0]].notna().sum()),'source':'Miller et al. MMWR 2026;75:516-521; Table. DOI 10.15585/mmwr.mm7533a1'}
(O/'b1_audit_summary.json').write_text(json.dumps(summary,indent=2)+'\n')
print(summary)
