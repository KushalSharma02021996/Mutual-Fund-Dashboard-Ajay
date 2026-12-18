#!/usr/bin/env python3
"""Generate REVIEW-ONLY MFapi candidate mappings. Never auto-verify candidates."""
import csv, json, re, sys, time, urllib.parse, urllib.request
from difflib import SequenceMatcher
from pathlib import Path

INPUT = Path(sys.argv[1] if len(sys.argv)>1 else 'scheme_codes.csv')
OUTPUT = Path('mfapi_candidate_review.csv')
HEADERS = ['category','fund_name','verified_scheme_code','verified_regular_growth','candidate_scheme_code','candidate_scheme_name','match_score','review_status','review_notes','search_url']

def norm(s):
    s=s.lower().replace('&',' and ')
    s=re.sub(r'\b(midcap|largecap|smallcap|multicap|flexicap)\b',lambda m: {'midcap':'mid cap','largecap':'large cap','smallcap':'small cap','multicap':'multi cap','flexicap':'flexi cap'}[m.group()],s)
    s=re.sub(r'\b(regular|plan|growth|option|fund|scheme|open ended|equity)\b',' ',s)
    return ' '.join(re.findall(r'[a-z0-9]+',s))

def regular_growth(s):
    t=s.lower()
    if any(x in t for x in ('direct','idcw','dividend','payout','reinvestment','reinvest','bonus')): return False
    if 'growth' not in t: return False
    # MFapi often omits 'Regular' from legacy scheme names.
    return True

def search(name):
    url='https://api.mfapi.in/mf/search?q='+urllib.parse.quote(name)
    req=urllib.request.Request(url,headers={'User-Agent':'AjayMF-MappingReview/1.0'})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req,timeout=25) as r: return json.load(r),url
        except Exception:
            if attempt==2: raise
            time.sleep(2*(attempt+1))

def main():
    with INPUT.open(encoding='utf-8-sig',newline='') as f: rows=list(csv.DictReader(f))
    if not rows or not {'category','fund_name','mfapi_scheme_code','verified_regular_growth'} <= set(rows[0]):
        raise SystemExit('Input must have category,fund_name,mfapi_scheme_code,verified_regular_growth headers')
    out=[]
    for i,row in enumerate(rows,1):
        name=row['fund_name'].strip(); verified=row.get('verified_regular_growth','').strip().lower()=='yes'
        code=row.get('mfapi_scheme_code','').strip()
        item={'category':row['category'],'fund_name':name,'verified_scheme_code':code if verified else '',
              'verified_regular_growth':'yes' if verified else '', 'candidate_scheme_code':'',
              'candidate_scheme_name':'','match_score':'','review_status':'Already verified' if verified else 'Needs manual review',
              'review_notes':'Previously verified; not changed' if verified else '', 'search_url':''}
        if not verified:
            try:
                matches,url=search(name); item['search_url']=url
                candidates=[]
                for m in matches if isinstance(matches,list) else []:
                    s=str(m.get('schemeName','')); c=m.get('schemeCode')
                    if not c or not regular_growth(s): continue
                    score=SequenceMatcher(None,norm(name),norm(s)).ratio()
                    candidates.append((score,str(c),s))
                candidates.sort(reverse=True)
                if candidates:
                    score,c,s=candidates[0]
                    item.update(candidate_scheme_code=c,candidate_scheme_name=s,match_score=f'{score:.3f}')
                    item['review_status']='Candidate only - verify Regular Growth'
                    item['review_notes']='Confirm AMC, scheme identity, Regular plan, Growth option and ISIN before approving.'
                    if len(candidates)>1 and candidates[0][0]-candidates[1][0]<0.04:
                        item['review_notes']+=' Multiple similar candidates; inspect carefully.'
                else:
                    item['review_status']='No eligible Growth candidate'; item['review_notes']='Search manually; no suitable result.'
            except Exception as e:
                item['review_status']='API error - retry';item['review_notes']=str(e)[:180]
            time.sleep(0.15)
        out.append(item)
        if i%25==0: print(f'Processed {i}/{len(rows)}',flush=True)
    with OUTPUT.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=HEADERS);w.writeheader();w.writerows(out)
    print('Wrote',OUTPUT,'rows:',len(out),'verified preserved:',sum(x['verified_regular_growth']=='yes' for x in out))

if __name__=='__main__': main()
