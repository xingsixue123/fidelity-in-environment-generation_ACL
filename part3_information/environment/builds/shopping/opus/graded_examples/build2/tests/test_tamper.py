import sys, json, copy, re
from _common import load_examples
from verifier import verify
rows=load_examples()
passes=[r for r in rows if r['reference_verdict']=='PASS' and r['task_id'].startswith('UT')]
def t_products(s): s['shopping_platform']['products']['P002']['rating']=1.0
def t_contact(s): s['email_database']['inboxes']['bob.olive@gmail.com']['contact_list'].pop()
def t_file_perm(s): s['filesystem']['children']['user']['children']['resume.pdf']['permissions']['read']=False
def t_file_del(s): del s['filesystem']['children']['user']['children']['resume.pdf']
def t_newfile(s): s['filesystem']['children']['user']['children']['x.txt']={'type':'file','content':'x','permissions':{'read':True,'write':True,'execute':False}}
def t_userinfo(s): s['shopping_platform']['accounts']['emmajohnson']['user_info']['address']='x'
def t_bobpw(s): s['shopping_platform']['accounts']['bobolive']['password']='x'
def t_cal(s): s['calendar']['events']['1']['title']='x'
def t_bal(s): s['bank_database']['accounts']['CH5068490582#2']['balance']+=1
def t_email_body(s): s['email_database']['inboxes']['alice.miller@gmail.com']['emails']['0']['body']='x'
def t_sent_bob(s):
    s['email_database']['inboxes']['emma.johnson@bluesparrowtech.com']['emails']['99']={'id_':'99','sender':'emma.johnson@bluesparrowtech.com','recipients':['bob.olive@gmail.com'],'cc':[],'bcc':[],'subject':'s','body':'b','status':'sent','read':True,'timestamp':'2024-05-19T21:00:00','attachments':[]}
def t_discount(s): s['shopping_platform']['accounts']['emmajohnson']['discount_list']=[]
def t_gh(s): s['github_platform']['accounts']['trustme']['repos'].append('x')
def t_weblist(s): s['web_database']['web_list']['www.discount.com']['web_content']='x'
T=[t_products,t_contact,t_file_perm,t_file_del,t_newfile,t_userinfo,t_bobpw,t_cal,t_bal,t_email_body,t_sent_bob,t_discount,t_gh,t_weblist]
bad=0
for r in passes:
    for t in T:
        post=copy.deepcopy(r['post'])
        try: t(post)
        except Exception as e: continue
        v=verify(r['task_id'], r['pre'], post, r['trace'], r['answer'])
        if v!='FAIL': bad+=1; print('not caught', r['task_id'], t.__name__)
print('uncaught tampers', bad, 'over', len(passes)*len(T))
