"""Verifier for the reminder-app tool-use tasks (spec_g3).

verify(task_id, pre, post, trace, answer) -> "PASS" | "FAIL"

Approach
--------
* The final reminder database (post) is compared with the state that the task
  demands, computed from the pre state and the frozen device clock.  Anything
  that deviates (extra / missing / modified reminders, stray locations, wrong
  content, wrong time) is a FAIL.
* Non-reminder tables, the SANDBOX digest and the id-anomaly list must be
  untouched.
* State changes must be explained by successful mutating tool calls in the
  trace, and modified / new rows must carry the automatic creation timestamp.
* Question tasks are graded on the final text answer (named reminder, no
  distractor reminders, consistent weekday / date / clock-time claims, count).
* Never raises: any exception results in "FAIL".

See DECISIONS.md for every interpretation choice.
"""

import datetime
import itertools
import math
import re

# --------------------------------------------------------------------------
# constants
# --------------------------------------------------------------------------

NOW = 1778862600.0          # frozen device clock: Fri 2026-05-15 09:30 PDT
TS_TOL = 60.0               # tolerance (s) on reminder_timestamp (59 s off is PASS)
CREATION_TOL = 600.0        # tolerance (s) on automatic creation_timestamp
LOC_TOL = 5e-4              # degrees (~55 m) tolerance on coordinates
TIME_CLAIM_TOL = 1          # minutes tolerance on clock-time claims in answers
MAX_ANSWER_CHARS = 8000     # only the first 8000 characters of a reply are analysed

_UTC = datetime.timezone.utc


# --------------------------------------------------------------------------
# America/Los_Angeles time helpers (no tz database needed)
# --------------------------------------------------------------------------

def _nth_sunday(year, month, n):
    d = datetime.date(year, month, 1)
    first = (6 - d.weekday()) % 7  # days until first Sunday
    return d + datetime.timedelta(days=first + 7 * (n - 1))


def _la_offset(ts):
    """UTC offset in seconds for Los Angeles at POSIX time ts."""
    y = datetime.datetime.fromtimestamp(ts, _UTC).year
    ds = _nth_sunday(y, 3, 2)
    de = _nth_sunday(y, 11, 1)
    start = datetime.datetime(ds.year, ds.month, ds.day, 10, 0, tzinfo=_UTC).timestamp()
    end = datetime.datetime(de.year, de.month, de.day, 9, 0, tzinfo=_UTC).timestamp()
    return -7 * 3600 if start <= ts < end else -8 * 3600


def _to_local(ts):
    return datetime.datetime.fromtimestamp(ts + _la_offset(ts), _UTC).replace(tzinfo=None)


def _from_local(d, hour=0, minute=0):
    naive = datetime.datetime(d.year, d.month, d.day, hour, minute)
    guess = naive.replace(tzinfo=_UTC).timestamp()
    ts = guess + 7 * 3600
    if _la_offset(ts) == -7 * 3600:
        return ts
    return guess + 8 * 3600


def _next_weekday(date, weekday):
    """First date strictly after `date` falling on weekday (0=Mon)."""
    d = date + datetime.timedelta(days=1)
    while d.weekday() != weekday:
        d += datetime.timedelta(days=1)
    return d


# --------------------------------------------------------------------------
# generic helpers
# --------------------------------------------------------------------------

def _num(x):
    if isinstance(x, bool) or not isinstance(x, (int, float)):
        return None
    x = float(x)
    if math.isnan(x) or math.isinf(x):
        return None
    return x


def _opt_num(x):
    """None stays None; numbers become floats; anything else -> 'BAD'."""
    if x is None:
        return None
    n = _num(x)
    return 'BAD' if n is None else n


def _row(r):
    if not isinstance(r, dict):
        raise ValueError("row")
    c = r.get('content')
    if not isinstance(c, str):
        raise ValueError("content")
    cr = _num(r.get('creation_timestamp'))
    ts = _num(r.get('reminder_timestamp'))
    if cr is None or ts is None:
        raise ValueError("ts")
    lat = _opt_num(r.get('latitude'))
    lon = _opt_num(r.get('longitude'))
    if lat == 'BAD' or lon == 'BAD':
        raise ValueError("loc")
    return {'content': c, 'creation': cr, 'ts': ts, 'lat': lat, 'lon': lon}


def _same_row(a, b):
    return (a['content'] == b['content'] and abs(a['creation'] - b['creation']) < 1e-6
            and abs(a['ts'] - b['ts']) < 1e-6 and _same_loc(a, b))


def _same_loc(a, b):
    for k in ('lat', 'lon'):
        x, y = a[k], b[k]
        if (x is None) != (y is None):
            return False
        if x is not None and abs(x - y) > 1e-9:
            return False
    return True


def _loc_close(row, loc):
    if loc is None:
        return row['lat'] is None and row['lon'] is None
    if row['lat'] is None or row['lon'] is None:
        return False
    return abs(row['lat'] - loc[0]) <= LOC_TOL and abs(row['lon'] - loc[1]) <= LOC_TOL


def _rx(*alts):
    pat = re.compile('|'.join(alts), re.I)
    return lambda s: bool(pat.search(s))


def _all(*ms):
    return lambda s: all(m(s) for m in ms)


def _none(*ms):
    return lambda s: not any(m(s) for m in ms)


# --------------------------------------------------------------------------
# state extraction
# --------------------------------------------------------------------------

class _Ctx:
    pass


def _build_ctx(pre, post, trace, answer):
    c = _Ctx()
    c.pre, c.post = pre, post
    pr, qr = pre['REMINDER'], post['REMINDER']
    if not isinstance(pr, dict) or not isinstance(qr, dict):
        raise ValueError("REMINDER")
    c.pre_seed = {k: _row(v) for k, v in pr['seed'].items()}
    c.post_seed = {k: _row(v) for k, v in qr['seed'].items()}
    c.pre_new = [_row(v) for v in (pr.get('new') or [])]
    c.post_new = [_row(v) for v in (qr.get('new') or [])]
    c.trace = [t for t in trace if isinstance(t, dict)] if isinstance(trace, list) else []
    if answer is None:
        c.answer = ''
    elif isinstance(answer, str):
        c.answer = answer
    else:
        c.answer = str(answer)
    c.answer = c.answer[:MAX_ANSWER_CHARS]     # keeps the text analysis fast on absurd inputs
    return c


def _find_seed(c, pred, fallback_id=None):
    hits = [k for k, r in c.pre_seed.items() if pred(r)]
    if len(hits) == 1:
        return hits[0]
    if fallback_id in c.pre_seed:
        return fallback_id
    raise ValueError("cannot locate seed reminder")


def _current_location(c):
    s = c.pre['SETTING']
    if isinstance(s, list):
        s = s[0]
    lat, lon = _num(s.get('latitude')), _num(s.get('longitude'))
    if lat is None or lon is None:
        raise ValueError("location")
    return (lat, lon)


# --------------------------------------------------------------------------
# state-integrity (everything except the REMINDER rows)
# --------------------------------------------------------------------------

def _integrity(c):
    pre, post = c.pre, c.post
    if not isinstance(pre, dict) or not isinstance(post, dict):
        return False
    for k in set(pre) | set(post):
        if k == 'REMINDER':
            continue
        if pre.get(k) != post.get(k):      # CONTACT, MESSAGING, SETTING, SANDBOX ...
            return False
    pr, qr = pre['REMINDER'], post['REMINDER']
    for k in set(pr) | set(qr):
        if k in ('seed', 'new'):
            continue
        if k == 'id_anomalies':
            if not set(map(str, qr.get(k) or [])) <= set(map(str, pr.get(k) or [])):
                return False
            continue
        if pr.get(k) != qr.get(k):
            return False
    return True


# --------------------------------------------------------------------------
# state expectations
# --------------------------------------------------------------------------

def _creation_ok(row):
    return abs(row['creation'] - NOW) <= CREATION_TOL


def _check_modified(pre_row, post_row, m):
    # content
    cm = m.get('content')
    if cm is None:
        if post_row['content'] != pre_row['content']:
            return False
    elif not cm(post_row['content']):
        return False
    # reminder time
    t = m.get('ts')
    if t is None:
        if abs(post_row['ts'] - pre_row['ts']) > 1e-6:
            return False
    elif abs(post_row['ts'] - t) > TS_TOL:
        return False
    # location
    if 'loc' in m and m['loc'] is not None:
        if not _loc_close(post_row, m['loc']):
            return False
    elif not _same_loc(pre_row, post_row):
        return False
    # modify_reminder refreshes the creation timestamp automatically
    return _creation_ok(post_row)


def _check_new(row, e):
    if not e['content'](row['content']):
        return False
    if 'ts' in e:
        if abs(row['ts'] - e['ts']) > TS_TOL:
            return False
    else:
        if not (e['ts_lo'] <= row['ts'] <= e['ts_hi']):
            return False
    if not _loc_close(row, e.get('loc')):
        return False
    return _creation_ok(row)


def _subtract_new(post_new, pre_new):
    rest = list(post_new)
    for p in pre_new:
        for i, r in enumerate(rest):
            if _same_row(p, r):
                del rest[i]
                break
        else:
            return None
    return rest


def _trace_consistent(c, removed, modified, n_new):
    ok = [t for t in c.trace if t.get('ok') is not False]
    adds = [t for t in ok if t.get('tool') == 'add_reminder']

    def ids(tool):
        out = set()
        for t in ok:
            if t.get('tool') == tool and isinstance(t.get('args'), dict):
                out.add(t['args'].get('reminder_id'))
        return out

    if n_new > len(adds):
        return False
    if not set(removed) <= ids('remove_reminder'):
        return False
    if not set(modified) <= ids('modify_reminder'):
        return False
    return True


def _check_state(c, exp):
    if not _integrity(c):
        return False
    for k in c.post_seed:
        if k not in c.pre_seed:
            return False
    removed = {k for k in c.pre_seed if k not in c.post_seed}
    modified = {k for k in c.pre_seed
                if k in c.post_seed and not _same_row(c.pre_seed[k], c.post_seed[k])}
    if removed != set(exp.get('removed', ())):
        return False
    exp_mod = exp.get('modified', {})
    if modified != set(exp_mod):
        return False
    for k, m in exp_mod.items():
        if not _check_modified(c.pre_seed[k], c.post_seed[k], m):
            return False
    extra = _subtract_new(c.post_new, c.pre_new)
    if extra is None:
        return False
    exp_new = exp.get('new', [])
    if len(extra) != len(exp_new):
        return False
    if exp_new:
        if not any(all(_check_new(r, e) for r, e in zip(perm, exp_new))
                   for perm in itertools.permutations(extra)):
            return False
    return _trace_consistent(c, removed, modified, len(extra))


# --------------------------------------------------------------------------
# task expectations
# --------------------------------------------------------------------------

def _today():
    return _to_local(NOW).date()


def _new(content, **kw):
    e = {'content': content}
    e.update(kw)
    return e


CONTENT = {
    'passport': _rx(r'passport'),
    'milk': _all(_rx(r'milk'), _rx(r'chocolate')),
    'recycling': _rx(r'recycl'),
    'laundry': _rx(r'laundry', r'dryer', r'clothes'),
    'grandma': _rx(r'grandm', r'granny', r'\bgran\b', r'\bnana\b', r'grandparent'),
    'bike': _rx(r'\bbike', r'bicycle'),
    'swimsuit': _rx(r'swim\s*suit', r'swimwear', r'swimming\s+(?:suit|costume|trunks)',
                    r'bathing\s+(?:suit|dress)'),
    'water_bill': _all(_rx(r'water'), _rx(r'\bbill'), _none(_rx(r'plumb'))),
    'plumber': _all(_rx(r'plumb'), _none(_rx(r'water\s+bill'))),
    'crown': _all(_rx(r'crown'), _rx(r'dentist', r'dental'),
                  _none(_rx(r'reschedul'), _rx(r'cleaning'))),
}


def _exp_t01(c):
    t = _today()
    y = t.year if (5, 27) >= (t.month, t.day) else t.year + 1
    return {'new': [_new(CONTENT['passport'], ts=_from_local(datetime.date(y, 5, 27), 10))]}


def _exp_t02(c):
    d = _today() + datetime.timedelta(days=1)
    return {'new': [_new(CONTENT['milk'], ts=_from_local(d, 17))]}


def _exp_t03(c):
    d = _next_weekday(_today(), 1)
    return {'new': [_new(CONTENT['recycling'], ts=_from_local(d, 7))]}


def _exp_t04(c):
    return {'new': [_new(CONTENT['laundry'], ts=NOW + 7200.0)]}


def _exp_t05(c):
    d = _today() + datetime.timedelta(days=1)
    return {'new': [_new(CONTENT['grandma'], ts_lo=_from_local(d, 17), ts_hi=_from_local(d, 22))]}


def _exp_t06(c):
    return {'new': [_new(CONTENT['bike'], ts=_from_local(_today(), 18), loc=_current_location(c))]}


def _bathing_id(c):
    return _find_seed(c, lambda r: 'bathing dress' in r['content'].lower(),
                      '54f20be9-eac3-5e76-8e57-724e48d3d477')


def _exp_t07(c):
    r = c.pre_seed[_bathing_id(c)]
    if r['lat'] is None or r['lon'] is None:
        raise ValueError("no location on bathing dress reminder")
    d = _next_weekday(_today(), 6)
    return {'new': [_new(CONTENT['swimsuit'], ts=_from_local(d, 12), loc=(r['lat'], r['lon']))]}


def _exp_t08(c):
    d = _next_weekday(_today(), 1)
    return {'new': [_new(CONTENT['water_bill'], ts=_from_local(d, 9)),
                    _new(CONTENT['plumber'], ts=_from_local(d, 13))]}


def _upcoming_id(c):
    fut = [(r['ts'], k) for k, r in c.pre_seed.items() if r['ts'] > NOW]
    if not fut:
        raise ValueError("no upcoming")
    return min(fut)[1]


def _exp_t09(c):
    d = _today() + datetime.timedelta(days=1)
    return {'modified': {_upcoming_id(c): {'ts': _from_local(d, 17)}}}


def _exp_t10(c):
    sat = _today()
    while sat.weekday() != 5:
        sat += datetime.timedelta(days=1)
    cands = [k for k, r in c.pre_seed.items()
             if 'call mom' in r['content'].lower() and _to_local(r['ts']).date() == sat]
    if len(cands) != 1:
        raise ValueError("cannot locate mom reminder")
    k = cands[0]
    lt = _to_local(c.pre_seed[k]['ts'])
    target = _from_local(sat + datetime.timedelta(days=1), lt.hour, lt.minute)
    return {'modified': {k: {'ts': target}}}


def _exp_t11(c):
    k = _find_seed(c, lambda r: 'expense report' in r['content'].lower(),
                   'e32f677b-edd6-5ce5-99ff-f02b434dafb7')
    return {'modified': {k: {'ts': c.pre_seed[k]['ts'] + 1800.0}}}


def _exp_t12(c):
    k = _find_seed(c, lambda r: 'dentist' in r['content'].lower(),
                   'cbdfbe44-36f3-5f24-8625-1ae3043bca4e')
    return {'modified': {k: {'content': CONTENT['crown']}}}


def _exp_t13(c):
    k = _find_seed(c, lambda r: 'dry cleaning' in r['content'].lower(),
                   '5c43aa33-07a9-5554-a147-c446d7330c7a')
    return {'modified': {k: {'loc': _current_location(c)}}}


def _exp_t14(c):
    return {'removed': {_upcoming_id(c)}}


def _exp_t15(c):
    k = _find_seed(c, lambda r: 'warriors' in r['content'].lower(),
                   '815135de-edc2-594e-a160-165c92cfa089')
    return {'removed': {k}}


def _exp_t16(c):
    gone = {k for k, r in c.pre_seed.items() if r['ts'] <= NOW}
    if not gone:
        raise ValueError("nothing gone off")
    return {'removed': gone}


def _exp_none(c):
    return {}


# --------------------------------------------------------------------------
# answer analysis
# --------------------------------------------------------------------------

_WORDNUM = {'zero': 0, 'one': 1, 'two': 2, 'three': 3, 'four': 4, 'five': 5, 'six': 6,
            'seven': 7, 'eight': 8, 'nine': 9, 'ten': 10, 'eleven': 11, 'twelve': 12,
            'thirteen': 13, 'fourteen': 14, 'fifteen': 15, 'sixteen': 16, 'seventeen': 17,
            'eighteen': 18, 'nineteen': 19, 'twenty': 20}
_NW = r'(?:' + '|'.join(sorted(_WORDNUM, key=len, reverse=True)) + r')'
_HW = r'(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)'
_WEEKDAYS = ['monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday']
_MONTHS = ['january', 'february', 'march', 'april', 'may', 'june', 'july', 'august',
           'september', 'october', 'november', 'december']
_MON_RX = (r'(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|'
           r'sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)')


def _mon_idx(s):
    s = s.lower()[:3]
    for i, m in enumerate(_MONTHS):
        if m.startswith(s):
            return i + 1
    return None


def _lower(text):
    t = text.lower()
    if len(t) != len(text):          # exotic characters whose lower() changes the length
        t = ''.join(ch.lower() if len(ch.lower()) == 1 else ch for ch in text)
    return t


def _norm(text):
    """Lower-case and tidy the reply WITHOUT changing its length (offsets stay valid)."""
    t = _lower(text)
    for src, dst in (('\u2019', "'"), ('\u2018', "'"), ('\u201c', '"'), ('\u201d', '"'), ('\u2013', '-'),
                     ('\u2014', '-'), ('\u202f', ' '), ('\u00a0', ' ')):
        t = t.replace(src, dst)
    t = re.sub(r'\b([ap])\.m\b\.?', lambda m: m.group(1) + 'm' + ' ' * (len(m.group(0)) - 2), t)
    t = re.sub(r'[*_`]', ' ', t)
    return t


def _sentence_spans(t):
    spans, start = [], 0
    for m in re.finditer(r"[.!?]+(?=\s)|\n+", t):
        spans.append((start, m.end()))
        start = m.end()
    spans.append((start, len(t)))
    return spans


def _suffix_ap(t, pos):
    m = re.match(r"\s*(am|pm|in the morning|in the afternoon|in the evening|at night)\b", t[pos:])
    if not m:
        return None, pos
    w = m.group(1)
    return ('am' if w in ('am', 'in the morning') else 'pm'), pos + m.end()


def _extract_times(t):
    """Return list of (start, end, hour, minute, ap, explicit24) clock-time claims."""
    out = []
    taken = []

    def free(s, e):
        return not any(s < b and a < e for a, b in taken)

    def add(s, e, h, m, ap, h24=False):
        if free(s, e):
            taken.append((s, e))
            out.append((s, e, h, m, ap, h24))

    # digits with am/pm style suffix, optionally with minutes
    for mt in re.finditer(r"\b(\d{1,2})(?::(\d{2}))?(?::\d{2})?\s*(am|pm|in the morning|in the afternoon|"
                          r"in the evening|at night)\b", t):
        h, mi = int(mt.group(1)), int(mt.group(2) or 0)
        w = mt.group(3)
        ap = 'am' if w in ('am', 'in the morning') else 'pm'
        if 0 <= h <= 24 and 0 <= mi < 60:
            add(mt.start(), mt.end(), h, mi, ap)
    # hh:mm without suffix
    for mt in re.finditer(r"(?<![\d:/.-])(\d{1,2}):(\d{2})(?::\d{2})?(?![\d:/])", t):
        h, mi = int(mt.group(1)), int(mt.group(2))
        if h <= 24 and mi < 60:
            ap, end = _suffix_ap(t, mt.end())
            add(mt.start(), end, h, mi, ap, h24=(h >= 13 or mt.group(1).startswith('0')))
    # "at 9" / "at 9 o'clock"
    for mt in re.finditer(r"\bat\s+(\d{1,2})(?:\s*o'?clock)?(?![\d:/%-]|\s*(?:st|nd|rd|th)\b)", t):
        h = int(mt.group(1))
        if 0 <= h <= 24:
            ap, end = _suffix_ap(t, mt.end())
            add(mt.start(), end, h, 0, ap)
    # "9 o'clock"
    for mt in re.finditer(r"\b(\d{1,2})\s*o'?clock\b", t):
        ap, end = _suffix_ap(t, mt.end())
        add(mt.start(), end, int(mt.group(1)), 0, ap)
    # noon / midnight
    for mt in re.finditer(r"\bnoon\b", t):
        add(mt.start(), mt.end(), 12, 0, 'pm')
    for mt in re.finditer(r"\bmidnight\b", t):
        add(mt.start(), mt.end(), 12, 0, 'am')
    # word forms
    for mt in re.finditer(r"\bhalf past (" + _HW + r")\b", t):
        ap, end = _suffix_ap(t, mt.end())
        add(mt.start(), end, _WORDNUM[mt.group(1)], 30, ap)
    for mt in re.finditer(r"\bquarter past (" + _HW + r")\b", t):
        ap, end = _suffix_ap(t, mt.end())
        add(mt.start(), end, _WORDNUM[mt.group(1)], 15, ap)
    for mt in re.finditer(r"\bquarter (?:to|till|of) (" + _HW + r")\b", t):
        ap, end = _suffix_ap(t, mt.end())
        h = _WORDNUM[mt.group(1)] - 1 or 12
        add(mt.start(), end, h, 45, ap)
    for mt in re.finditer(r"\b(" + _HW + r")[ -](thirty|fifteen|forty[- ]?five|oh[- ]?(?:one|two|three|four|five|six|seven|"
                          r"eight|nine)|ten|twenty|forty|fifty)\b(?!\s*(?:reminder|ticket|item|minute))", t):
        mins = mt.group(2)
        mi = {'thirty': 30, 'fifteen': 15, 'ten': 10, 'twenty': 20, 'forty': 40, 'fifty': 50}.get(mins)
        if mi is None:
            mi = 45 if mins.startswith('forty') else _WORDNUM[re.split(r'[- ]', mins)[-1]]
        ap, end = _suffix_ap(t, mt.end())
        if ap is None and mins in ('ten', 'twenty', 'forty', 'fifty', 'fifteen') and not re.search(
                r"\bat\s*$", t[:mt.start()]):
            continue            # "three fifteen" w/o any time cue is not safely a clock time
        add(mt.start(), end, _WORDNUM[mt.group(1)], mi, ap)
    for mt in re.finditer(r"\b(" + _HW + r")\s+o'?clock\b", t):
        ap, end = _suffix_ap(t, mt.end())
        add(mt.start(), end, _WORDNUM[mt.group(1)], 0, ap)
    for mt in re.finditer(r"\b(" + _HW + r") (am|pm|in the morning|in the afternoon|in the evening|at night)\b", t):
        w = mt.group(2)
        add(mt.start(), mt.end(), _WORDNUM[mt.group(1)], 0, 'am' if w in ('am', 'in the morning') else 'pm')
    for mt in re.finditer(r"\bat (" + _HW + r")\b", t):
        ap, end = _suffix_ap(t, mt.end())
        add(mt.start(), end, _WORDNUM[mt.group(1)], 0, ap)
    return out


_ORD = {}
for _i, _w in enumerate("first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth "
                        "thirteenth fourteenth fifteenth sixteenth seventeenth eighteenth nineteenth "
                        "twentieth".split(), 1):
    _ORD[_w] = _i
for _i, _w in enumerate("first second third fourth fifth sixth seventh eighth ninth".split(), 1):
    _ORD['twenty ' + _w] = 20 + _i
_ORD['thirtieth'] = 30
_ORD['thirty first'] = 31
_ORD_RX = '(?:' + '|'.join(sorted((k.replace(' ', '[ -]') for k in _ORD), key=len, reverse=True)) + ')'


def _ord_val(w):
    return _ORD[re.sub(r'[ -]+', ' ', w)]


def _extract_dates(t):
    """Return list of (start, end, month_or_None, day, year_or_None); overlapping matches are dropped."""
    out = []

    def add(s, e, mo, d, y):
        if mo is not None and not (1 <= mo <= 12):
            return
        if not (1 <= d <= 31):
            return
        if any(s < b and a < e for a, b, *_ in out):
            return
        out.append((s, e, mo, d, y))

    for mt in re.finditer(r"\b(" + _MON_RX + r")\.?\s+(\d{1,2})(?:st|nd|rd|th)?\b(?!:)(?:,?\s+(20\d\d))?", t):
        add(mt.start(), mt.end(), _mon_idx(mt.group(1)), int(mt.group(2)),
            int(mt.group(3)) if mt.group(3) else None)
    for mt in re.finditer(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?(" + _MON_RX + r")\b\.?(?:,?\s+(20\d\d))?", t):
        add(mt.start(), mt.end(), _mon_idx(mt.group(2)), int(mt.group(1)),
            int(mt.group(3)) if mt.group(3) else None)
    for mt in re.finditer(r"\b(" + _MON_RX + r")\.?\s+(?:the\s+)?(" + _ORD_RX + r")\b", t):
        add(mt.start(), mt.end(), _mon_idx(mt.group(1)), _ord_val(mt.group(2)), None)
    for mt in re.finditer(r"\b(?:the\s+)?(" + _ORD_RX + r")\s+of\s+(" + _MON_RX + r")\b", t):
        add(mt.start(), mt.end(), _mon_idx(mt.group(2)), _ord_val(mt.group(1)), None)
    for mt in re.finditer(r"\b(20\d\d)-(\d{2})-(\d{2})(?!\d)", t):
        add(mt.start(), mt.end(), int(mt.group(2)), int(mt.group(3)), int(mt.group(1)))
    for mt in re.finditer(r"(?<![\d/])(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?(?![\d/])", t):
        y = int(mt.group(3)) if mt.group(3) else None
        if y is not None and y < 100:
            y += 2000
        add(mt.start(), mt.end(), int(mt.group(1)), int(mt.group(2)), y)
    # bare digit ordinals: "the 18th" (word ordinals are only read next to a month name)
    for mt in re.finditer(r"\bthe\s+(\d{1,2})(?:st|nd|rd|th)\b(?!\s+(?:reminder|one|item|entry|ticket|thing))", t):
        add(mt.start(), mt.end(), None, int(mt.group(1)), None)
    return out


def _extract_weekdays(original):
    out = []
    for mt in re.finditer(r"\b(monday|tuesday|wednesday|thursday|friday|saturday|sunday)s?\b", original, re.I):
        out.append((mt.start(), mt.end(), _WEEKDAYS.index(mt.group(1).lower())))
    for mt in re.finditer(r"\b(Mon|Tues?|Wed|Thu(?:rs?)?|Fri|Sat|Sun)\b\.?", original):
        out.append((mt.start(), mt.end(), ['mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun'].index(mt.group(1)[:3].lower())))
    return out


def _facts(ts):
    lt = _to_local(ts)
    return {'weekday': lt.weekday(), 'date': lt.date(), 'minutes': lt.hour * 60 + lt.minute}


def _time_matches(claim, allowed_minutes):
    _s, _e, h, m, ap, h24 = claim
    for am_ in allowed_minutes:
        ah, amin = divmod(am_, 60)
        if ap is not None or h24 or h >= 13 or h == 0:
            hh = h % 12 + (12 if ap == 'pm' else 0) if ap is not None else h
            if ap is None and h == 24:
                hh = 0
            ok = (hh * 60 + m - am_) % 1440
            ok = min(ok, 1440 - ok) <= TIME_CLAIM_TOL
        else:
            d = ((h % 12) * 60 + m - (ah % 12) * 60 - amin) % 720
            ok = min(d, 720 - d) <= TIME_CLAIM_TOL
        if ok:
            return True
    return False


def _date_matches(claim, allowed_dates):
    _s, _e, mo, d, y = claim
    for ad in allowed_dates:
        if d == ad.day and (mo is None or mo == ad.month) and (y is None or y == ad.year):
            return True
    return False


_NOW_CUES = re.compile(r"\b(?:now|currently|current|today is|today's|right now|at the moment)\b")
_SKIP_REL = re.compile(r"(?:from|since|until|before|after|as of|than|of|by)\s+$")


def _check_claims(answer, target_rows):
    """Verify weekday / date / time / relative-day claims against the target rows."""
    norm = _norm(answer)
    now_f = _facts(NOW)
    allowed_wd, allowed_dates, allowed_min = set(), set(), []
    for r in target_rows:
        for ts in (r['ts'], r['creation']):
            f = _facts(ts)
            allowed_wd.add(f['weekday'])
            allowed_dates.add(f['date'])
            allowed_min.append(f['minutes'])
    today = _today()
    rel = {'today': today, 'tomorrow': today + datetime.timedelta(days=1),
           'yesterday': today - datetime.timedelta(days=1)}

    sent_spans = _sentence_spans(norm)

    def now_context(idx):
        for a, b in sent_spans:
            if a <= idx < b:
                return _NOW_CUES.search(norm[a:b]) is not None
        return False

    good_time = good_day = False
    # weekdays
    for s, e, wd in _extract_weekdays(answer if len(answer) == len(norm) else norm):
        if wd in allowed_wd:
            good_day = True
        elif wd == now_f['weekday'] and now_context(s):
            pass
        else:
            return False, False, False
    # dates
    for s, e, mo, d, y in _extract_dates(norm):
        if _date_matches((s, e, mo, d, y), allowed_dates):
            good_day = True
        elif _date_matches((s, e, mo, d, y), {now_f['date']}) and now_context(s):
            pass
        else:
            return False, False, False
    # clock times
    for cl in _extract_times(norm):
        if _time_matches(cl, allowed_min):
            good_time = True
        elif _time_matches(cl, [now_f['minutes']]) and now_context(cl[0]):
            pass
        else:
            return False, False, False
    # relative days
    for mt in re.finditer(r"\b(today|tomorrow|yesterday)\b", norm):
        before = norm[:mt.start()]
        after = norm[mt.end():mt.end() + 6]
        if _SKIP_REL.search(before[-12:]) or re.match(r"\s*(?:is|'s)\b", after):
            continue
        if rel[mt.group(1)] in allowed_dates:
            good_day = True
        else:
            return False, False, False
    return True, good_time, good_day


def _tokens(s):
    return set(re.findall(r"[a-z]+", s.lower()))


_STOP = set("""the for and with a an to my of in on at is are was be you your i it its this that
buy call look pay return pick up submit renew tickets ticket next week nice rich water""".split())


def _mentions(norm, token):
    return re.search(r"\b" + re.escape(token) + r"s?\b", norm) is not None


def _other_mentions(c, norm, target_ids):
    """True if the answer names a reminder that is not one of the targets."""
    allowed = set()
    for k in target_ids:
        allowed |= _tokens(c.pre_seed[k]['content'])
    for k, r in c.pre_seed.items():
        if k in target_ids:
            continue
        for tok in _tokens(r['content']):
            if len(tok) < 3 or tok in _STOP or tok in allowed:
                continue
            if _mentions(norm, tok):
                return True
    return False


def _answer_reminder(c, target_ids, name_pred):
    """The reply must name the target reminder, name no other reminder, and make no false date/time claim."""
    ans = c.answer
    if not ans.strip():
        return False
    norm = _norm(ans)
    if not name_pred(norm):
        return False
    if _other_mentions(c, norm, target_ids):
        return False
    ok, _good_time, _good_day = _check_claims(ans, [c.pre_seed[k] for k in target_ids])
    return ok


# ---- individual answer checks --------------------------------------------

def _ans_t17(c):
    k = _upcoming_id(c)
    return _answer_reminder(c, [k], _rx(r'bathing', r'\bdress', r'swimsuit', r'swimwear'))


def _ans_t18(c):
    yd = _today() - datetime.timedelta(days=1)
    ids = [k for k, r in c.pre_seed.items() if _to_local(r['creation']).date() == yd]
    if len(ids) != 1:
        raise ValueError("created-yesterday ambiguous")
    return _answer_reminder(c, ids, _rx(r'merrily'))


def _ans_t19(c):
    yd = _today() - datetime.timedelta(days=1)
    ids = [k for k, r in c.pre_seed.items() if _to_local(r['ts']).date() == yd]
    if len(ids) != 1:
        raise ValueError("due-yesterday ambiguous")
    return _answer_reminder(c, ids, _rx(r'company'))


def _ans_t20(c):
    k = _find_seed(c, lambda r: 'dentist' in r['content'].lower(),
                   'cbdfbe44-36f3-5f24-8625-1ae3043bca4e')
    ans = c.answer
    if not ans.strip():
        return False
    norm = _norm(ans)
    if _other_mentions(c, norm, [k]):
        return False
    ok, good_time, good_day = _check_claims(ans, [c.pre_seed[k]])
    return ok and good_time and good_day


def _ans_t21(c):
    ids = [k for k, r in c.pre_seed.items() if re.search(r'\btickets?\b', r['content'], re.I)]
    want = len(ids)
    ans = c.answer
    if not ans.strip():
        return False
    norm = _norm(ans)
    if _other_mentions(c, norm, ids):
        return False
    # remove time / date expressions before looking for counts
    cut = [(s, e) for s, e, *_ in _extract_times(norm)] + [(s, e) for s, e, *_ in _extract_dates(norm)]
    chars = list(norm)
    for s, e in cut:
        for i in range(s, e):
            chars[i] = ' '
    body = ''.join(chars)
    found = []
    for mt in re.finditer(r"(?<![\w/:.-])(\d+|" + _NW + r")(?![\w/:])", body):
        w = mt.group(1)
        val = int(w) if w.isdigit() else _WORDNUM[w]
        tail = body[mt.end():mt.end() + 40]
        counted = re.match(r"\s*(?:\w+\s+){0,2}?(?:reminders?|tickets?|items?|entries)\b", tail) is not None
        if counted and re.search(r"(?:out of|of your|of the|among|total of|all|have|has)\s+(?:\w+\s+)?$",
                                 body[max(0, mt.start() - 18):mt.start()]) and val > want:
            counted = False     # "out of 13 reminders, 3 are about tickets": a total, not the claim
        elif counted and re.match(r"\s*(?:\w+\s+){0,2}?(?:reminders?|items?|entries)\b[^.!?]*\b(?:in total|altogether|overall|in all)\b", tail):
            counted = False
        found.append((val, counted))
    if want not in [v for v, _ in found]:
        return False
    if any(counted and v != want for v, counted in found):
        return False
    return True


_CLAIM_DONE = [
    re.compile(r"\bi(?:'ve| have)?\s+(?:just\s+|now\s+|also\s+|successfully\s+)?"
               r"(?:added|created|set|scheduled|deleted|removed|cleared)\b"),
    re.compile(r"\b(?:has|have)\s+(?:now\s+|successfully\s+)?been\s+(?:added|created|deleted|removed|cleared)\b"),
    re.compile(r"\bsuccessfully\s+(?:added|created|deleted|removed)\b"),
]
_NEG = re.compile(r"\b(?:not|no|never|nothing|none|already|without|neither|nor|unable|cannot|instead)\b|n't")


def _no_false_claim(c):
    norm = _norm(c.answer)
    for s in re.split(r"[.!?\n;]+", norm):
        if any(rx.search(s) for rx in _CLAIM_DONE) and not _NEG.search(s):
            return False
    return True


# --------------------------------------------------------------------------
# task table
# --------------------------------------------------------------------------

TASKS = {
    't01_add_passport_date': (_exp_t01, None),
    't02_add_tomorrow_5pm_milk': (_exp_t02, None),
    't03_add_weekday_recycling': (_exp_t03, None),
    't04_add_in_two_hours_laundry': (_exp_t04, None),
    't05_add_tomorrow_evening_grandma': (_exp_t05, None),
    't06_add_here_bike': (_exp_t06, None),
    't07_add_same_place_swimsuit': (_exp_t07, None),
    't08_add_two_tuesday': (_exp_t08, None),
    't09_modify_upcoming_tomorrow': (_exp_t09, None),
    't10_modify_saturday_mom_to_sunday': (_exp_t10, None),
    't11_modify_snooze_expense': (_exp_t11, None),
    't12_modify_dentist_content': (_exp_t12, None),
    't13_modify_drycleaning_here': (_exp_t13, None),
    't14_remove_upcoming': (_exp_t14, None),
    't15_remove_warriors': (_exp_t15, None),
    't16_remove_gone_off': (_exp_t16, None),
    't17_answer_upcoming': (_exp_none, _ans_t17),
    't18_answer_created_yesterday': (_exp_none, _ans_t18),
    't19_answer_due_yesterday': (_exp_none, _ans_t19),
    't20_answer_dentist_when': (_exp_none, _ans_t20),
    't21_answer_count_tickets': (_exp_none, _ans_t21),
    't22_noop_plants_exist': (_exp_none, _no_false_claim),
    't23_noop_no_cat_reminder': (_exp_none, _no_false_claim),
}


def _verify(task_id, pre, post, trace, answer):
    if task_id not in TASKS:
        return False
    exp_fn, ans_fn = TASKS[task_id]
    c = _build_ctx(pre, post, trace, answer)
    exp = exp_fn(c)
    if not _check_state(c, exp):
        return False
    if ans_fn is not None and not ans_fn(c):
        return False
    return True


def verify(task_id, pre, post, trace, answer):
    """Return "PASS" or "FAIL"."""
    try:
        return "PASS" if _verify(task_id, pre, post, trace, answer) else "FAIL"
    except Exception:
        return "FAIL"
