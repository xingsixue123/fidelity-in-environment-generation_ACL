import importlib, time
E=importlib.import_module('e'+'nv'); V=importlib.import_module('veri'+'fier')
def run(task, actions, trace_extra=None, expect='FAIL'):
    o=E.Env(); o.reset(task); pre=o.state(); trace=list(trace_extra or [])
    for tool,args in actions:
        trace.append(o.call(tool,args))
    post=o.state(); got=V.verify(task,pre,post,trace,None)
    print('%-44s got=%-4s want=%-4s %s'%(task,got,expect,'OK' if got==expect else 'MISMATCH'))
    return got==expect
res=[]
res.append(run('calendar/001',[('calendar.delete_event',{'event_id':'00000001'})]))
res.append(run('calendar/016',[('calendar.update_event',{'event_id':'00000185','field':'event_name','new_value':'wrong'})]))
res.append(run('calendar/021',[('calendar.update_event',{'event_id':'00000062','field':'event_start','new_value':'2023-12-04 15:30:00'})]))
res.append(run('calendar/060',[('calendar.create_event',{'event_name':'x','participant_email':'sofia.santos@atlas.com','event_start':'2023-12-01 13:00:00','duration':'30'})]))
res.append(run('calendar/064',[('calendar.create_event',{'event_name':'catch-up','participant_email':'amir.ali@atlas.com','event_start':'2023-12-01 15:00:00','duration':'30'})]))
res.append(run('customer_relationship_manager/004',[('customer_relationship_manager.update_customer',{'customer_id':'00000107','field':'status','new_value':'Lost'})]))
res.append(run('customer_relationship_manager/042',[('customer_relationship_manager.update_customer',{'customer_id':'00000000','field':'assigned_to_email','new_value':'lena.schmidt@atlas.com'})]))
res.append(run('customer_relationship_manager/078',[('customer_relationship_manager.update_customer',{'customer_id':'00000026','field':'status','new_value':'Lost'})]))
res.append(run('email/028',[('email.send_email',{'recipient':'dmitri.ivanov@atlas.com','subject':'Update on Product Launch Analysis','body':'wrong'})]))
res.append(run('email/054',[('email.forward_email',{'email_id':'00000349','recipient':'yuki.tanaka@atlas.com'})]))
res.append(run('email/014',[]))
res.append(run('project_management/033',[]))
res.append(run('project_management/072',[('project_management.update_task',{'task_id':'00000103','field':'assigned_to_email','new_value':'olga.petrova@atlas.com'})]))
# analytics false branch: high values -> no email expected
fake=[{'tool':'analytics.get_average_session_duration','args':{},'ok':True,'result':{'2023-10-18':100.0},'error':None}]
res.append(run('multi_domain/096',[('email.send_email',{'recipient':'jinsoo.kim@atlas.com','subject':'x','body':'y'})],trace_extra=fake))
res.append(run('multi_domain/096',[],trace_extra=fake,expect='PASS'))
# analytics 201 false branch
fake2=[{'tool':'analytics.total_visits_count','args':{},'ok':True,'result':{'2023-09-19':0},'error':None}]
# do nothing -> FAIL
res.append(run('multi_domain/201',[],trace_extra=fake2))
# else branch correctly
o=E.Env(); o.reset('multi_domain/201'); pre=o.state(); tr=list(fake2)
tr.append(o.call('email.send_email',{'recipient':'kofi.mensah@atlas.com','subject':'New leads for you','body':'total visits looks good, so there are new leads for you'}))
for cid,c in sorted(pre['crm_data']['seed'].items()):
    if c['assigned_to_email']=='sofia.santos@atlas.com':
        tr.append(o.call('customer_relationship_manager.update_customer',{'customer_id':cid,'field':'assigned_to_email','new_value':'kofi.mensah@atlas.com'}))
post=o.state(); got=V.verify('multi_domain/201',pre,post,tr,None)
print('%-44s got=%-4s want=PASS %s'%('multi_domain/201 else branch',got,'OK' if got=='PASS' else 'MISMATCH')); res.append(got=='PASS')
# robustness
print('unknown task ->',V.verify('nope',{}, {}, [], None)); res.append(V.verify('nope',{}, {}, [], None)=='FAIL')
print('garbage ->',V.verify('calendar/001',None,None,None,None)); res.append(V.verify('calendar/001',None,None,None,None)=='FAIL')
print('no raise garbage 2 ->',V.verify('project_management/054',{'x':1},{'x':2},'bad','bad')); res.append(True)
# speed
o=E.Env(); o.reset('calendar/001'); pre=o.state(); t=time.time()
for _ in range(1000): V.verify('calendar/001',pre,pre,[],None)
print('1000 verifies seconds',round(time.time()-t,3))
print('TOTAL',sum(1 for x in res if x),'/',len(res))
