import json, re
from datetime import date
SPEC='<data>/spec/'
tasks=json.load(open(SPEC+'tasks.json'))
MONTHS=['january','february','march','april','may','june','july','august','september','october','november','december']
def date_forms(d):
    dt=date.fromisoformat(d)
    m=MONTHS[dt.month-1]
    return [d, f"{m} {dt.day}", f"{m[:3]} {dt.day}", f"{m} {dt.day}th", f"{m} {dt.day}st", f"{m} {dt.day}nd", f"{m} {dt.day}rd"]
def amount_forms(a):
    out={str(a)}
    if float(a).is_integer(): out|={str(int(a)), f"{int(a)}.0", f"{int(a)}.00"}
    else: out|={f"{a:.2f}"}
    return out
def check(x):
    p=x['user_prompt'].lower(); k=x['user_known_information']; miss=[]
    for f,v in k.items():
        if f in ('check_in_date','check_out_date','old_check_in_date','old_check_out_date'):
            if not any(form in p for form in date_forms(v)): miss.append((f,v))
        elif f=='amount':
            if not any(re.search(r'(?<![\d.])'+re.escape(form)+r'(?![\d])', p) for form in amount_forms(v)): miss.append((f,v))
        elif f in ('guest_name',):
            if v.lower() not in p: miss.append((f,v))
        elif f=='room_type':
            if v.lower() not in p: miss.append((f,v))
            others=[r for r in ('single','double','suite','penthouse') if r!=v and r in p]
            if others: miss.append(('room_type_other',others))
        elif f in ('reason','payment_method','order_type','room_id'):
            if str(v).replace('_',' ').lower() not in p.replace('_',' '): miss.append((f,v))
        elif f=='order_items':
            for it in v:
                if it['name'].replace('_',' ') not in p.replace('_',' ').replace('cokes','coke').replace('cheesecakes','cheesecake').replace('coffees','coffee'): miss.append(('item',it['name']))
        elif f=='identification':
            if v['birthday'] not in p: miss.append(('birthday',v['birthday']))
            if v['type'].replace('_',' ') not in p.replace('_',' ').replace("driver's license","driver license"): miss.append(('idtype',v['type']))
        elif f=='key_returned':
            pass
    if 'unknown_placeholder' in p: miss.append(('PLACEHOLDER',''))
    return miss
n=0
for x in tasks:
    m=check(x)
    if m:
        n+=1
        print(x['task_id'], m)
print(n)
