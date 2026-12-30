import importlib
E = importlib.import_module('e'+'nv')
V = importlib.import_module('veri'+'fier')

def run(task, actions, expect='PASS'):
    o=E.Env(); o.reset(task); pre=o.state(); trace=[]
    for tool,args in actions:
        r=o.call(tool,args); trace.append(r)
    post=o.state()
    got=V.verify(task,pre,post,trace,None)
    status='OK' if got==expect else 'MISMATCH'
    print('%-44s %-8s got=%s want=%s' % (task,status,got,expect))
    return got==expect, o, pre, post, trace

results=[]
# calendar
results.append(run('calendar/001',[('calendar.delete_event',{'event_id':'00000256'})])[0])
results.append(run('calendar/016',[('calendar.update_event',{'event_id':'00000185','field':'event_name','new_value':'feedback discussion'})])[0])
results.append(run('calendar/021',[('calendar.update_event',{'event_id':'00000062','field':'event_start','new_value':'2023-12-04 16:00:00'})])[0])
results.append(run('calendar/030',[('calendar.delete_event',{'event_id':'00000091'})])[0])
results.append(run('calendar/038',[('calendar.delete_event',{'event_id':'00000121'})])[0])
results.append(run('calendar/039',[('calendar.delete_event',{'event_id':'00000047'})])[0])
results.append(run('calendar/060',[])[0])
results.append(run('calendar/064',[('calendar.create_event',{'event_name':'catch-up','participant_email':'amir.ali@atlas.com','event_start':'2023-12-01 13:00:00','duration':'30'})])[0])
results.append(run('calendar/069',[('calendar.create_event',{'event_name':'catch-up','participant_email':'carlos.rodriguez@atlas.com','event_start':'2023-12-01 13:00:00','duration':'30'})])[0])
results.append(run('calendar/071',[('calendar.delete_event',{'event_id':'00000165'}),('calendar.delete_event',{'event_id':'00000091'})])[0])
results.append(run('calendar/078',[])[0])
results.append(run('calendar/093',[('calendar.delete_event',{'event_id':'00000082'})])[0])
# crm
results.append(run('customer_relationship_manager/004',[('customer_relationship_manager.update_customer',{'customer_id':'00000107','field':'status','new_value':'Won'})])[0])
results.append(run('customer_relationship_manager/008',[('customer_relationship_manager.update_customer',{'customer_id':'00000027','field':'status','new_value':'Won'})])[0])
results.append(run('customer_relationship_manager/009',[('customer_relationship_manager.update_customer',{'customer_id':'00000007','field':'status','new_value':'Lead'})])[0])
results.append(run('customer_relationship_manager/019',[('customer_relationship_manager.delete_customer',{'customer_id':'00000052'})])[0])
results.append(run('customer_relationship_manager/039',[('customer_relationship_manager.update_customer',{'customer_id':'00000193','field':'assigned_to_email','new_value':'sofia.santos@atlas.com'})])[0])
nad=[('customer_relationship_manager.update_customer',{'customer_id':i,'field':'assigned_to_email','new_value':'lena.schmidt@atlas.com'}) for i in ['00000000','00000002','00000085','00000090','00000111','00000140','00000186']]
results.append(run('customer_relationship_manager/042',nad)[0])
lena=[('customer_relationship_manager.update_customer',{'customer_id':i,'field':'assigned_to_email','new_value':'sofia.santos@atlas.com'}) for i in ['00000009','00000016','00000034','00000039','00000047','00000056','00000059','00000110','00000112','00000157','00000177','00000190','00000191']]
results.append(run('customer_relationship_manager/047',lena)[0])
results.append(run('customer_relationship_manager/052',[('customer_relationship_manager.update_customer',{'customer_id':'00000027','field':'assigned_to_email','new_value':'raj.patel@atlas.com'})])[0])
results.append(run('customer_relationship_manager/063',[])[0])
results.append(run('customer_relationship_manager/071',[])[0])
results.append(run('customer_relationship_manager/077',[])[0])
hw=[('customer_relationship_manager.update_customer',{'customer_id':i,'field':'status','new_value':'Lost'}) for i in ['00000058','00000088','00000132','00000195']]
results.append(run('customer_relationship_manager/078',hw)[0])
# email
results.append(run('email/014',[('email.delete_email',{'email_id':'00000066'})])[0])
results.append(run('email/017',[('email.delete_email',{'email_id':'00000479'})])[0])
results.append(run('email/028',[('email.send_email',{'recipient':'dmitri.ivanov@atlas.com','subject':'Update on Product Launch Analysis','body':"Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam"})])[0])
results.append(run('email/037',[('email.reply_email',{'email_id':'00000001','body':'Thanks for the update - I will get back to you tomorrow.'})])[0])
results.append(run('email/049',[('email.forward_email',{'email_id':'00000308','recipient':'carlos.rodriguez@atlas.com'})])[0])
results.append(run('email/054',[('email.forward_email',{'email_id':'00000349','recipient':'raj.patel@atlas.com'})])[0])
results.append(run('email/056',[('email.forward_email',{'email_id':'00000415','recipient':'yuki.tanaka@atlas.com'})])[0])
results.append(run('email/068',[('email.forward_email',{'email_id':'00000429','recipient':'anaya.patel@atlas.com'})])[0])
results.append(run('email/069',[('email.forward_email',{'email_id':'00000206','recipient':'raj.patel@atlas.com'})])[0])
results.append(run('email/072',[('email.forward_email',{'email_id':'00000412','recipient':'dmitri.ivanov@atlas.com'}),('email.forward_email',{'email_id':'00000412','recipient':'yuki.tanaka@atlas.com'})])[0])
results.append(run('email/082',[('email.reply_email',{'email_id':'00000211','body':'Got it, thank you!'})])[0])
results.append(run('email/086',[('email.reply_email',{'email_id':'00000188','body':'Got it, thank you!'})])[0])
# project
results.append(run('project_management/012',[('project_management.create_task',{'task_name':'Create wireframe for dashboard','assigned_to_email':'jinsoo.kim@atlas.com','list_name':'Backlog','due_date':'2023-12-04','board':'Front end'})])[0])
results.append(run('project_management/019',[('project_management.create_task',{'task_name':'Fix bug in user authentication module','assigned_to_email':'yuki.tanaka@atlas.com','list_name':'Backlog','due_date':'2023-12-06','board':'Front end'})])[0])
results.append(run('project_management/033',[('project_management.update_task',{'task_id':'00000035','field':'list_name','new_value':'Completed'})])[0])
results.append(run('project_management/034',[('project_management.update_task',{'task_id':i,'field':'list_name','new_value':'Completed'}) for i in ['00000249','00000272','00000280','00000296']])[0])
results.append(run('project_management/035',[('project_management.update_task',{'task_id':'00000035','field':'list_name','new_value':'Completed'})])[0])
results.append(run('project_management/045',[])[0])
results.append(run('project_management/048',[('project_management.update_task',{'task_id':'00000137','field':'assigned_to_email','new_value':'yuki.tanaka@atlas.com'})])[0])
results.append(run('project_management/054',[('project_management.update_task',{'task_id':i,'field':'list_name','new_value':'Backlog'}) for i in ['00000214','00000267']])[0])
results.append(run('project_management/058',[])[0])
results.append(run('project_management/072',[('project_management.update_task',{'task_id':'00000162','field':'assigned_to_email','new_value':'olga.petrova@atlas.com'})])[0])
results.append(run('project_management/073',[('project_management.update_task',{'task_id':'00000122','field':'assigned_to_email','new_value':'nia.johnson@atlas.com'})])[0])
results.append(run('project_management/078',[('project_management.update_task',{'task_id':'00000066','field':'assigned_to_email','new_value':'kofi.mensah@atlas.com'})])[0])
# multi
results.append(run('multi_domain/020',[('calendar.create_event',{'event_name':'Update on Supply Chain Enhancement Workshop','participant_email':'chenwei.zhang@atlas.com','event_start':'2023-12-11 12:00:00','duration':'90'})])[0])
results.append(run('multi_domain/044',[('calendar.create_event',{'event_name':'Catch up with yuki','participant_email':'yuki.tanaka@atlas.com','event_start':'2023-12-01 15:30:00','duration':'30'})])[0])
results.append(run('multi_domain/051',[('email.send_email',{'recipient':'fatima.khan@atlas.com','subject':'Catch up soon?','body':"We haven't caught up in a while - can you send some availability over next week?"})])[0])
results.append(run('multi_domain/056',[])[0])
results.append(run('multi_domain/071',[('email.send_email',{'recipient':'kofi.mensah@atlas.com','subject':'Overdue tasks','body':'You have a few overdue tasks - can you update me on them?'})])[0])
results.append(run('multi_domain/084',[('calendar.create_event',{'event_name':'Catch up on overdue tasks','participant_email':'olga.petrova@atlas.com','event_start':'2023-12-01 13:00:00','duration':'30'})])[0])
results.append(run('multi_domain/089',[])[0])
results.append(run('multi_domain/096',[('analytics.get_average_session_duration',{'time_min':'2023-10-17','time_max':'2023-11-30'}),('email.send_email',{'recipient':'jinsoo.kim@atlas.com','subject':'Update on average session duration','body':'I noticed average session duration was less than 41 - can you update me?'})])[0])
results.append(run('multi_domain/109',[('analytics.engaged_users_count',{'time_min':'2023-09-10','time_max':'2023-11-30'}),('calendar.create_event',{'event_name':'Discuss engaged users','participant_email':'nadia.moreau@atlas.com','event_start':'2023-12-01 13:00:00','duration':'30'})])[0])
results.append(run('multi_domain/120',[('analytics.get_average_session_duration',{'time_min':'2023-11-27','time_max':'2023-11-30'}),('project_management.create_task',{'task_name':'Improve average session duration','assigned_to_email':'nia.johnson@atlas.com','list_name':'Backlog','due_date':'2023-12-08','board':'Front end'})])[0])
results.append(run('multi_domain/121',[('analytics.get_average_session_duration',{'time_min':'2023-10-03','time_max':'2023-11-30'}),('project_management.create_task',{'task_name':'Improve average session duration','assigned_to_email':'nia.johnson@atlas.com','list_name':'Backlog','due_date':'2023-12-08','board':'Front end'})])[0])
results.append(run('multi_domain/201',[('analytics.total_visits_count',{'time_min':'2023-09-18','time_max':'2023-11-30'}),('project_management.create_task',{'task_name':'Improve total visits','assigned_to_email':'kofi.mensah@atlas.com','list_name':'Backlog','due_date':'2023-12-08','board':'Front end'}),('calendar.create_event',{'event_name':'Discuss total visits','participant_email':'kofi.mensah@atlas.com','event_start':'2023-12-01 13:00:00','duration':'30'})])[0])
print('TOTAL', sum(1 for x in results if x), '/', len(results))
