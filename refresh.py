#!/usr/bin/env python3
"""Scheduled NAV refresh. Only manually verified Regular Growth codes are used."""
import csv,json,datetime,urllib.request,time,math,pathlib
BASE=pathlib.Path(__file__).resolve().parent
old=json.loads((BASE/'nav_updates.json').read_text()); updates=dict(old.get('funds',{})); latest=[]; success=0; failed=[]
def get(code):
 req=urllib.request.Request('https://api.mfapi.in/mf/'+str(code),headers={'User-Agent':'AjayMFResearchDashboard/1.0'})
 with urllib.request.urlopen(req,timeout=35) as r:return json.load(r)
def dt(x):return datetime.datetime.strptime(x,'%d-%m-%Y').date()
def annual(a,b,days):return (a/b)**(365.25/days)*100-100 if a>0 and b>0 and days>0 else None
def compute(rows):
 points=sorted([(dt(x['date']),float(x['nav'])) for x in rows if x.get('nav') and float(x['nav'])>0],reverse=True)
 if len(points)<2:return None,None
 now,nav=points[0]; output=[]
 for years in (1,3,5,10):
  target=now-datetime.timedelta(days=round(years*365.25))
  # use first available NAV on or before target, no more than 10 days stale
  prev=next(((d,v) for d,v in points if d<=target),None)
  output.append(round(annual(nav,prev[1],(now-prev[0]).days),5) if prev and (target-prev[0]).days<=10 else None)
 first,initial=points[-1];output.append(round(annual(nav,initial,(now-first).days),5) if (now-first).days>=365 else None)
 return output,now.isoformat()
with (BASE/'scheme_codes.csv').open(newline='') as f:
 for r in csv.DictReader(f):
  code=r['mfapi_scheme_code'].strip(); verified=r['verified_regular_growth'].strip().lower()
  if not code or verified!='yes':continue
  key=r['category']+'|'+r['fund_name']
  try:
   obj=get(code);name=obj.get('meta',{}).get('scheme_name','').lower()
   if 'regular' not in name or 'growth' not in name or 'direct' in name:raise ValueError('Not verified Regular Growth in API metadata: '+name)
   values,date=compute(obj.get('data',[]))
   if not values or all(x is None for x in values):raise ValueError('Insufficient NAV history')
   updates[key]={'returns':values,'nav_date':date,'scheme_code':code};latest.append(date);success+=1
  except Exception as e:failed.append(key+': '+str(e))
  time.sleep(0.15)
if success:
 out={'generated_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'latest_nav_date':max(latest),'funds':updates}
 (BASE/'nav_updates.json').write_text(json.dumps(out,indent=2,ensure_ascii=False)+'\n')
print('Updated',success,'funds; failed',len(failed),'verified mappings; unmapped funds remain historical')
for item in failed:print('WARN:',item)
if failed:raise SystemExit(1)
