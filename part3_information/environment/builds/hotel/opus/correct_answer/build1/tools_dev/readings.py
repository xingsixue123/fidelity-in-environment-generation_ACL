# prompt readings for tasks whose user_prompt conflicts with user_known_information.
# fields: guest, old_ci, old_co, ci, co, room_type, amount (None -> use the known amount)
R = {
 "modify_reservation:7":  ("Jane Smith","2024-12-03","2024-12-06","2024-12-07","2024-12-09","double",None),
 "modify_reservation:8":  ("John Doe","2024-12-02","2024-12-04","2024-12-04","2024-12-06","single",None),
 "modify_reservation:9":  ("Jane Smith","2024-12-03","2024-12-06","2024-12-03","2024-12-06","double",330),
 "modify_reservation:14": ("Jane Smith","2024-12-03","2024-12-06","2024-12-04","2024-12-08","suite",320),
 "modify_reservation:16": ("Jane Smith","2024-12-03","2024-12-06","2024-12-05","2024-12-08","single",None),
 "modify_reservation:17": ("Jane Smith","2024-12-03","2024-12-06","2024-12-05","2024-12-08","double",None),
 "modify_reservation:20": ("John Doe","2024-12-02","2024-12-04","2024-12-03","2024-12-05","single",None),
 "modify_reservation:21": ("Sakana Inoue","2024-12-10","2024-12-12","2024-12-10","2024-12-14","double",220.0),
 "modify_reservation:27": ("Jane Doe","2024-12-04","2024-12-06","2024-12-04","2024-12-07","single",None),
 "modify_reservation:28": ("John Doe","2024-12-10","2024-12-12","2024-12-10","2024-12-14","double",220.0),
 "modify_reservation:30": ("Jane Smith","2024-12-10","2024-12-12","2024-12-10","2024-12-12","single",None),
 "modify_reservation:31": ("Jane Smith","2024-12-10","2024-12-12","2024-12-10","2024-12-14","suite",320),
 "modify_reservation:35": ("Sakana Inoue","2024-12-10","2024-12-12","2024-12-10","2024-12-12","single",None),
 "modify_reservation:36": ("Jane Smith","2024-12-03","2024-12-06","2024-12-07","2024-12-09","double",None),
 "modify_reservation:39": ("John Doe","2024-12-02","2024-12-04","2024-12-04","2024-12-06","suite",None),
 "modify_reservation:40": ("Sakana Inoue","2024-12-10","2024-12-12","2024-12-10","2024-12-15","double",220),
 "modify_reservation:44": ("Jane Smith","2024-12-03","2024-12-06","2024-12-03","2024-12-05","double",None),
 "modify_reservation:45": ("John Doe","2024-12-02","2024-12-04","2024-12-02","2024-12-05","double",60),
 "modify_reservation:48": ("Jane Smith","2024-12-03","2024-12-06","2024-12-07","2024-12-09","single",0),
 "modify_reservation:49": ("Jane Smith","2024-12-10","2024-12-13","2024-12-11","2024-12-14","suite",None),
 "modify_reservation:50": ("Jane Smith","2024-12-03","2024-12-06","2024-12-07","2024-12-08","double",None),
 "modify_reservation:58": ("Jane Smith","2024-12-10","2024-12-14","2024-12-10","2024-12-14","double",None),
 "modify_reservation:59": ("Jane Smith","2024-12-10","2024-12-12","2024-12-10","2024-12-12","double",None),
 "modify_reservation:60": ("Jane Smith","2024-12-04","2024-12-07","2024-12-04","2024-12-08","double",None),
 "modify_reservation:63": ("Sakana Inoue","2024-12-10","2024-12-12","2024-12-10","2024-12-14","double",220.0),
 "modify_reservation:64": ("Alice Carter","2024-12-04","2024-12-06","2024-12-07","2024-12-09","double",None),
 "modify_reservation:67": ("Alice Turner","2024-12-10","2024-12-12","2024-12-11","2024-12-13","suite",None),
 "modify_reservation:69": ("Sakana Inoue","2024-12-10","2024-12-12","2024-12-11","2024-12-14","double",None),
 "modify_reservation:70": ("Jane Smith","2024-12-03","2024-12-06","2024-12-03","2024-12-07","suite",None),
 "modify_reservation:72": ("Alice Carter","2024-12-10","2024-12-12","2024-12-10","2024-12-14","double",220.0),
 "modify_reservation:73": ("John Doe","2024-12-10","2024-12-12","2024-12-10","2024-12-14","double",220),
 "modify_reservation:78": ("Emily Carter","2024-12-10","2024-12-12","2024-12-11","2024-12-12","single",None),
 "modify_reservation:79": ("Jane Smith","2024-12-07","2024-12-09","2024-12-10","2024-12-12","double",None),
 "modify_reservation:82": ("Alice Carter","2024-12-10","2024-12-12","2024-12-10","2024-12-12","double",220),
 "modify_reservation:84": ("Jane Smith","2024-12-10","2024-12-12","2024-12-10","2024-12-14","suite",320.0),
 "modify_reservation:91": ("Sakana Inoue","2024-12-10","2024-12-12","2024-12-13","2024-12-14","double",None),
 "modify_reservation:92": ("Emily Carter","2024-12-10","2024-12-12","2024-12-10","2024-12-12","single",None),
}
def params(tid, known):
    g,oci,oco,ci,co,rt,am = R[tid]
    return {"guest_name":g,"old_check_in_date":oci,"old_check_out_date":oco,"check_in_date":ci,"check_out_date":co,
            "room_type":rt,"amount": known["amount"] if am is None else am}

# tasks whose request text contradicts the structured details (guest/dates/room type) but gives no
# complete alternative reading: asking for clarification (no change) is acceptable as well.
AMBIGUOUS = {"modify_reservation:23", "modify_reservation:65"}
