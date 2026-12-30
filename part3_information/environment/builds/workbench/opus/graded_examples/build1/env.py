"""Simulated workplace environment (email, calendar, CRM, analytics, project management).

Python 3.10+ standard library only.  Deterministic: "now" is the time stated in the tasks
(Thursday 2023-11-30 00:00:00), never the wall clock.

    env = Env()
    env.reset("email/028")
    env.call("email.send_email", {"recipient": "...", "subject": "...", "body": "..."})
    env.state()

See DECISIONS.md for every interpretation choice.
"""

import copy
import datetime as _dt
import json
import math
import os
import random

DEFAULT_PRE_STATES = (
    "<data>/pre_states"
)

# task id -> pre-state file (copy of pre_state_index.json; used if the index file is not found)
_TASKS = (
    "calendar/001 calendar/016 calendar/021 calendar/030 calendar/038 calendar/039 calendar/060 "
    "calendar/064 calendar/069 calendar/071 calendar/078 calendar/093 "
    "customer_relationship_manager/004 customer_relationship_manager/008 customer_relationship_manager/009 "
    "customer_relationship_manager/019 customer_relationship_manager/039 customer_relationship_manager/042 "
    "customer_relationship_manager/047 customer_relationship_manager/052 customer_relationship_manager/063 "
    "customer_relationship_manager/071 customer_relationship_manager/077 customer_relationship_manager/078 "
    "email/014 email/017 email/028 email/037 email/049 email/054 email/056 email/068 email/069 email/072 "
    "email/082 email/086 multi_domain/020 multi_domain/044 multi_domain/051 multi_domain/056 multi_domain/071 "
    "multi_domain/084 multi_domain/089 multi_domain/096 multi_domain/109 multi_domain/120 multi_domain/121 "
    "multi_domain/201 project_management/012 project_management/019 project_management/033 "
    "project_management/034 project_management/035 project_management/045 project_management/048 "
    "project_management/054 project_management/058 project_management/072 project_management/073 "
    "project_management/078"
).split()
PRE_STATE_INDEX = {t: "pre_states/state_000.json" for t in _TASKS}

# "now" as stated in each task prompt (all tasks: Thursday 2023-11-30 00:00:00)
DEFAULT_NOW = "2023-11-30 00:00:00"
TASK_NOW = {t: DEFAULT_NOW for t in _TASKS}

# Company directory (20 rows; order as returned by the reference directory tool)
DIRECTORY = [
    "aisha.chen@atlas.com", "carlos.rodriguez@atlas.com", "fatima.khan@atlas.com", "dmitri.ivanov@atlas.com",
    "yuki.tanaka@atlas.com", "nia.johnson@atlas.com", "leila.azizi@atlas.com", "santiago.martinez@atlas.com",
    "chenwei.zhang@atlas.com", "anaya.patel@atlas.com", "kofi.mensah@atlas.com", "luis.ortiz@atlas.com",
    "olga.petrova@atlas.com", "jinsoo.kim@atlas.com", "amir.ali@atlas.com", "lena.schmidt@atlas.com",
    "raj.patel@atlas.com", "sofia.santos@atlas.com", "akira.sato@atlas.com", "nadia.moreau@atlas.com",
]

# Row order of the reference tables (seed ids, last 3 digits, in storage order).  Searches return
# rows in storage order; the pre-state files store seed rows keyed (and sorted) by id, so the order
# is re-created as: sort by the table's order column, ties broken by this rank.
_REF_ORDER = {
    "calendar_events": (
        "013275098190071132220178128138270074014277008095166214034196079203227168154075272059175254204176"
        "265010155108110085269263056124002173081247051117065211069033088298113231150080238147180229289222"
        "000158022193286063274191297015135031017162050235043097066105177037239245116144023243068122146258"
        "143049167115009073249011072021087280084133246136192145035183276189007210148042157217048169197212"
        "244268092127224134102257053295240187004198129149044083262291221025078296218271029223194139061201"
        "099241089202003219230040293226151281290285233163259006032278125001264094282052299039172209126273"
        "118292283140159018142206036106188215123057076107216104153164248156028250026111182260195130228141"
        "030207232234114251046267101186199255024005103058288041090112200225027253165091237093261252137109"
        "062287064060045038242019121054236213185279086161012055205016208256100120152082266179294284181047"
        "160096131020077184070067174171119170"
    ),
    "crm_data": (
        "189107052102187154105149198197060141159033028054009161076165130126074142038135106072156117069166"
        "036125163005183043114025044120078098168024051097064027101186123167171188001070034090016146119020"
        "021042053104073139013148099026056084140032112067145194095143136127004176133011180109023190049184"
        "199007196111089030008017115063129037040039172179128177147118059047029170087075158131160164062182"
        "195181066173100022093103071081108058116185080041055137174138061086068094006065031153152151121144"
        "035175162048012157113191015155014010132077079124150002050085178082083193057018003000169088046096"
        "122019134091092110045192"
    ),
    "emails": (
        "373353013103295230393082377146139397128187411317261309491164476195297469096014304481434280021145"
        "067124041484424336133351294457007162272161142186024388111268335189074299018410448168141454022325"
        "408113089252005151242369365458095097020465175034406110485051138328400405239182269279420071342210"
        "240011368036494347332030471137181391227214215495247213363492060326253016176427398300035008376306"
        "180172047478076367231316246340081061147366486467440464108383218026452329475144356102025153389115"
        "374073205238437154054350069039191221450203381224009077392250298216283209179152257386323273010078"
        "265043290127395114416302131387462000232023357324222314473160489319048084296407121260355042006341"
        "236104083394358156046044107079330303177451184371418339212399064493442130136112055090075285384483"
        "065190174167233171430447029045463380080148002311163497251027038345364087243352441244496312004088"
        "362109449220037123197001301313490468459293157382432105129338058091056385225307049207193453487343"
        "125217282255019248270375059003228439322135271318470178256396361122321413098194223499404050482159"
        "132062480412258093472474099085379498101425423254033461234446241126117263229426274249185310287169"
        "305192202284150435106100201334333277445170419409378057278360267040092466488235477292331417183428"
        "346086286431359443308017208403094401289120266264262414415226281053315198259068219173143134337354"
        "072370031288460032390438433327012028196455237070015149444165422204429320402200456063199348211349"
        "066052276118116158155140479291166275421188119372245206344436"
    ),
    "project_tasks": (
        "149037061093096103125137145151192203249250258279293294031029299011016000107122060165052051194220"
        "017241085268269244013105113069275062020056265088179166234047183190043257006170246106276133070039"
        "066138064009153261262162140092014101290225008130154135201180111237160035067076077079251205186184"
        "181010005119115272278198100089259256266169116231173177229071211081027045124155282152283083036236"
        "161057032164040219216213187157291150024099114120019065042007206210048112176097139074270136199289"
        "004239191296252003212091178215021055254050072044025059288109144038129146167238156271098253217295"
        "286263233223292087196142141134063123175104082075188195143086159002224028221080110243172174108128"
        "247235163127298230117026053245023204049022068285001094126274281015012248208054222033209202034277"
        "168267214280118102226218287046264207260148073030147297284084090041185189095200197273078171121227"
        "228232158058131255132240242018182193"
    ),
}
_ORDER_KEY = {  # column, descending
    "calendar_events": ("event_start", False),
    "crm_data": ("last_contact_date", True),
    "emails": ("sent_datetime", False),
    "project_tasks": ("due_date", False),
}
_ID_COL = {
    "calendar_events": "event_id",
    "crm_data": "customer_id",
    "emails": "email_id",
    "project_tasks": "task_id",
}
_DEFAULT_COLUMNS = {
    "calendar_events": ["event_id", "event_name", "participant_email", "event_start", "duration"],
    "crm_data": ["customer_id", "assigned_to_email", "customer_name", "customer_email", "customer_phone",
                 "last_contact_date", "product_interest", "status", "follow_up_by", "notes"],
    "emails": ["email_id", "inbox/outbox", "sender/recipient", "subject", "sent_datetime", "body"],
    "project_tasks": ["task_id", "task_name", "assigned_to_email", "list_name", "due_date", "board"],
}

STATUSES = ["Qualified", "Won", "Lost", "Lead", "Proposal"]
PRODUCTS = ["Software", "Hardware", "Services", "Consulting", "Training"]
LISTS = ["Backlog", "In Progress", "In Review", "Completed"]
BOARDS = ["Back end", "Front end", "Design"]
PLOT_VALUES = ["total_visits", "session_duration_seconds", "user_engaged", "visits_direct", "visits_referral",
               "visits_search_engine", "visits_social_media"]
PLOT_TYPES = ["bar", "line", "scatter", "histogram"]
TRAFFIC_SOURCES = ["direct", "referral", "search engine", "social media"]

# ----------------------------------------------------------------------------------------------
# Analytics data.  The pre-state only carries {"rows": 1000, "sha256": ...}; the rows themselves are
# not part of the specification.  We synthesise a deterministic 1000-row data set that agrees with
# everything observable in the specification: daily total visits for 2023-11-20..2023-11-29 as
# returned by the reference tool, the data ending on 2023-11-29, and the truth value of every
# analytics condition used by the tasks (all of them hold).
# ----------------------------------------------------------------------------------------------
_KNOWN_TOTALS = {"2023-11-20": 13, "2023-11-21": 11, "2023-11-22": 10, "2023-11-23": 7, "2023-11-24": 9,
                 "2023-11-25": 14, "2023-11-26": 6, "2023-11-27": 6, "2023-11-28": 19, "2023-11-29": 10}
_ZERO_ENGAGEMENT_DAYS = ("2023-09-24", "2023-10-29", "2023-11-26")


def _generate_analytics(n_rows=1000, start="2023-09-01", end="2023-11-29", seed=20231130):
    rng = random.Random(seed)
    d0 = _dt.date.fromisoformat(start)
    d1 = _dt.date.fromisoformat(end)
    days = [(d0 + _dt.timedelta(days=i)).isoformat() for i in range((d1 - d0).days + 1)]
    free = [d for d in days if d not in _KNOWN_TOTALS]
    remaining = n_rows - sum(_KNOWN_TOTALS.values())
    weights = [rng.uniform(0.5, 1.5) for _ in free]
    wsum = sum(weights)
    counts = {d: int(remaining * w / wsum) for d, w in zip(free, weights)}
    short = remaining - sum(counts.values())
    i = 0
    while short > 0:
        counts[free[i % len(free)]] += 1
        short -= 1
        i += 1
    counts.update(_KNOWN_TOTALS)
    rows = []
    for d in days:
        for _ in range(counts[d]):
            engaged = rng.random() < 0.3 and d not in _ZERO_ENGAGEMENT_DAYS
            rows.append({
                "date_of_visit": d,
                "visitor_id": "%03d" % len(rows),
                "page_views": str(rng.randint(1, 10)),
                "session_duration_seconds": "%.1f" % rng.uniform(2.0, 80.0),
                "traffic_source": rng.choice(TRAFFIC_SOURCES),
                "user_engaged": "True" if engaged else "False",
            })
    return rows


ANALYTICS_ROWS = _generate_analytics()


# ----------------------------------------------------------------------------------------------
# helpers
# ----------------------------------------------------------------------------------------------
class ToolError(Exception):
    """Tool-level failure: reported as ok=False with result == error == message."""


class ArgError(Exception):
    """Call-level failure (unknown tool / schema violation): ok=False, result None."""


def _is_ts(v):
    return isinstance(v, dict) and v.get("$type") == "Timestamp"


def _sval(v):
    """Plain string view of a stored value (Timestamp wrapper -> its value)."""
    if _is_ts(v):
        return str(v.get("value", ""))
    if v is None:
        return ""
    return str(v)


def _parse_dt(s):
    """Lenient ISO datetime parse ("YYYY-MM-DD[ T]HH:MM[:SS]" or "YYYY-MM-DD").  None if invalid."""
    if not isinstance(s, str):
        return None
    s = s.strip()
    if not s:
        return None
    try:
        d = _dt.datetime.fromisoformat(s.replace("Z", ""))
        return d.replace(tzinfo=None)
    except ValueError:
        pass
    for fmt in ("%Y-%m-%d %H:%M:%S.%f", "%Y/%m/%d %H:%M:%S", "%Y/%m/%d %H:%M", "%Y/%m/%d"):
        try:
            return _dt.datetime.strptime(s, fmt)
        except ValueError:
            pass
    return None


def _parse_date(s):
    d = _parse_dt(s)
    return d.date() if d else None


def _nanify(row):
    """Records are reported like the reference (pandas) does: missing values become NaN."""
    out = {}
    for k, v in row.items():
        if v is None:
            out[k] = float("nan")
        elif _is_ts(v):
            out[k] = _sval(v)
        else:
            out[k] = v
    return out


def _dumps(obj):
    return json.dumps(obj)


def _num(s):
    try:
        x = float(str(s).strip())
    except (TypeError, ValueError):
        return None
    if math.isnan(x) or math.isinf(x):
        return None
    return x


def _ok_email(addr):
    return isinstance(addr, str) and "@" in addr and "." in addr and " " not in addr.strip()


# ----------------------------------------------------------------------------------------------
# argument schemas (derived from tools.json descriptions)
# name -> {param: required?}
# ----------------------------------------------------------------------------------------------
SCHEMAS = {
    "analytics.create_plot": {"time_min": False, "time_max": False, "value_to_plot": False, "plot_type": False},
    "analytics.engaged_users_count": {"time_min": False, "time_max": False},
    "analytics.get_average_session_duration": {"time_min": False, "time_max": False},
    "analytics.get_visitor_information_by_id": {"visitor_id": False},
    "analytics.total_visits_count": {"time_min": False, "time_max": False},
    "analytics.traffic_source_count": {"time_min": False, "time_max": False, "traffic_source": False},
    "calendar.create_event": {"event_name": False, "participant_email": False, "event_start": False,
                              "duration": False},
    "calendar.delete_event": {"event_id": False},
    "calendar.get_event_information_by_id": {"event_id": False, "field": False},
    "calendar.search_events": {"query": False, "time_min": False, "time_max": False},
    "calendar.update_event": {"event_id": False, "field": False, "new_value": False},
    "company_directory.find_email_address": {"name": False},
    "customer_relationship_manager.add_customer": {
        "customer_name": True, "assigned_to_email": True, "status": True, "customer_email": False,
        "customer_phone": False, "last_contact_date": False, "product_interest": False, "notes": False,
        "follow_up_by": False},
    "customer_relationship_manager.delete_customer": {"customer_id": True},
    "customer_relationship_manager.search_customers": {
        "customer_name": False, "customer_email": False, "product_interest": False, "status": False,
        "assigned_to_email": False, "last_contact_date_min": False, "last_contact_date_max": False,
        "follow_up_by_min": False, "follow_up_by_max": False},
    "customer_relationship_manager.update_customer": {"customer_id": True, "field": True, "new_value": True},
    "email.delete_email": {"email_id": False},
    "email.forward_email": {"email_id": False, "recipient": False},
    "email.get_email_information_by_id": {"email_id": False, "field": False},
    "email.reply_email": {"email_id": False, "body": False},
    "email.search_emails": {"query": False, "date_min": False, "date_max": False},
    "email.send_email": {"recipient": False, "subject": False, "body": False},
    "project_management.create_task": {"task_name": True, "assigned_to_email": True, "list_name": True,
                                       "due_date": True, "board": True},
    "project_management.delete_task": {"task_id": True},
    "project_management.get_task_information_by_id": {"task_id": False, "field": False},
    "project_management.search_tasks": {"task_name": False, "assigned_to_email": False, "list_name": False,
                                        "due_date": False, "board": False},
    "project_management.update_task": {"task_id": True, "field": True, "new_value": True},
}

WRITE_TOOLS = {
    "analytics.create_plot", "calendar.create_event", "calendar.delete_event", "calendar.update_event",
    "customer_relationship_manager.add_customer", "customer_relationship_manager.delete_customer",
    "customer_relationship_manager.update_customer", "email.delete_email", "email.forward_email",
    "email.reply_email", "email.send_email", "project_management.create_task",
    "project_management.delete_task", "project_management.update_task",
}


def _coerce_args(tool, args):
    """Validate argument names/types against the schema.  Numbers are accepted for string
    parameters and converted to strings; None means "not provided"."""
    schema = SCHEMAS[tool]
    if args is None:
        args = {}
    if not isinstance(args, dict):
        raise ArgError("invalid arguments for '%s': expected an object, got %s" % (tool, type(args).__name__))
    out = {}
    for k, v in args.items():
        if k not in schema:
            raise ArgError("invalid arguments for '%s': unexpected argument '%s' (allowed: %s)"
                           % (tool, k, ", ".join(schema)))
        if v is None:
            continue
        if isinstance(v, bool) or not isinstance(v, (str, int, float)):
            raise ArgError("invalid arguments for '%s': argument '%s' must be a string" % (tool, k))
        if isinstance(v, float):
            if math.isnan(v) or math.isinf(v):
                raise ArgError("invalid arguments for '%s': argument '%s' must be a string" % (tool, k))
            v = str(int(v)) if v.is_integer() else repr(v)
        elif isinstance(v, int):
            v = str(v)
        out[k] = v
    for k, req in schema.items():
        if req and (k not in out or (isinstance(out[k], str) and out[k].strip() == "")):
            raise ToolError("Missing required argument '%s'." % k)
    return out


# ----------------------------------------------------------------------------------------------
# Env
# ----------------------------------------------------------------------------------------------
class Env:
    def __init__(self, pre_states_dir=None):
        self._dir = pre_states_dir or os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES
        self._index = self._load_index()
        self._raw = None
        self.task_id = None
        self.now = _dt.datetime.fromisoformat(DEFAULT_NOW)
        self._tables = {}
        self._columns = {}
        self._seed_ids = {}
        self._plots = []
        self._plots_columns = ["file_path"]
        self._ref_rank = {t: {"%08d" % int(s[i:i + 3]): i // 3 for i in range(0, len(s), 3)}
                          for t, s in _REF_ORDER.items() if not s.startswith("@@")}

    # -- loading ---------------------------------------------------------------------------
    def _load_index(self):
        idx = dict(PRE_STATE_INDEX)
        for cand in (os.path.join(os.path.dirname(os.path.abspath(self._dir)), "pre_state_index.json"),
                     os.path.join(self._dir, "pre_state_index.json")):
            try:
                with open(cand) as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    idx.update({str(k): str(v) for k, v in data.items()})
                    break
            except (OSError, ValueError):
                continue
        return idx

    def _resolve(self, task_id):
        rel = self._index.get(task_id)
        if rel is None:
            raise KeyError("unknown task id %r" % (task_id,))
        base = os.path.basename(rel)
        for p in (os.path.join(self._dir, base), os.path.join(os.path.dirname(os.path.abspath(self._dir)), rel)):
            if os.path.exists(p):
                return p
        return os.path.join(self._dir, base)

    def reset(self, task_id: str) -> None:
        path = self._resolve(task_id)
        with open(path) as f:
            raw = json.load(f)
        self.load_state(raw, now=TASK_NOW.get(task_id, DEFAULT_NOW))
        self.task_id = task_id

    def load_state(self, raw, now=DEFAULT_NOW):
        """Load an arbitrary state dict (same structure as the pre-state files)."""
        self._raw = copy.deepcopy(raw)
        self.now = _dt.datetime.fromisoformat(now)
        self._tables, self._columns, self._seed_ids = {}, {}, {}
        for t, idcol in _ID_COL.items():
            blk = raw.get(t) or {}
            cols = list(blk.get("columns") or _DEFAULT_COLUMNS[t])
            seed = blk.get("seed") or {}
            rows = []
            for pos, (rid, row) in enumerate(seed.items()):
                r = {c: row.get(c) for c in cols}  # column order, like the reference
                r.update({k: v for k, v in row.items() if k not in r})
                r[idcol] = str(row.get(idcol, rid))
                rows.append((pos, r))
            col, desc = _ORDER_KEY[t]
            rank = self._ref_rank.get(t, {})

            def k(item, col=col, rank=rank):
                pos, r = item
                return (rank.get(r[_ID_COL[t]], 10 ** 6 + pos),)

            rows.sort(key=k)  # reference tie order (and file order for unknown ids)
            rows.sort(key=lambda it: _sval(it[1].get(col)), reverse=desc)  # stable
            table = {}
            for _, r in rows:
                table[r[idcol]] = r
            self._seed_ids[t] = set(table)
            # rows created earlier (state "new" lists carry no id): give them fresh ids
            for r in blk.get("new") or []:
                nid = self._next_id(table)
                nr = {c: (nid if c == idcol else r.get(c)) for c in cols}
                nr.update({k: v for k, v in r.items() if k not in nr})
                table[nid] = nr
            self._tables[t] = table
            self._columns[t] = cols
        pd = raw.get("plots_data") or {}
        self._plots_columns = list(pd.get("columns") or ["file_path"])
        self._plots = list(pd.get("file_paths") or [])

    # -- state -----------------------------------------------------------------------------
    def state(self) -> dict:
        if self._raw is None:
            return {}
        out = {}
        for key in self._raw:
            if key not in _ID_COL and key != "plots_data":
                out[key] = copy.deepcopy(self._raw[key])
        for t, idcol in _ID_COL.items():
            cols = self._columns[t]
            seed, new = {}, []
            for rid, r in self._tables[t].items():
                if rid in self._seed_ids[t]:
                    seed[rid] = copy.deepcopy(r)
                else:
                    new.append({c: copy.deepcopy(r.get(c)) for c in cols if c != idcol})
            out[t] = {"columns": list(cols), "new": new, "seed": seed}
        out["plots_data"] = {"columns": list(self._plots_columns), "file_paths": list(self._plots)}
        return out

    # -- dispatch --------------------------------------------------------------------------
    def call(self, tool: str, args: dict) -> dict:
        shown_args = args
        if isinstance(args, str):  # tolerate JSON-encoded argument objects
            try:
                parsed = json.loads(args)
                if isinstance(parsed, dict):
                    args = parsed
            except ValueError:
                pass
        try:
            if not isinstance(tool, str) or tool not in SCHEMAS:
                raise ArgError("unknown tool '%s'" % (tool,))
            if self._raw is None:
                raise ArgError("environment not reset: call reset(task_id) first")
            a = _coerce_args(tool, args)
            fn = getattr(self, "_t_" + tool.replace(".", "__"))
            result = fn(**a)
            if isinstance(result, (dict, list)):
                result = _dumps(result)
            return {"tool": tool, "args": shown_args, "ok": True, "result": result, "error": None}
        except ToolError as e:
            msg = str(e)
            return {"tool": tool, "args": shown_args, "ok": False, "result": msg, "error": msg}
        except ArgError as e:
            return {"tool": tool, "args": shown_args, "ok": False, "result": None, "error": str(e)}
        except Exception as e:  # never crash
            msg = "internal error in '%s': %s: %s" % (tool, type(e).__name__, e)
            return {"tool": tool, "args": shown_args, "ok": False, "result": None, "error": msg}

    # -- shared ----------------------------------------------------------------------------
    @staticmethod
    def _next_id(table):
        mx = -1
        for rid in table:
            try:
                mx = max(mx, int(rid))
            except (TypeError, ValueError):
                continue
        return str(mx + 1).zfill(8)

    def _now_ts(self):
        return {"$type": "Timestamp", "value": self.now.strftime("%Y-%m-%d %H:%M:%S")}

    @staticmethod
    def _need(v, msg):
        if v is None or (isinstance(v, str) and v.strip() == ""):
            raise ToolError(msg)
        return v

    @staticmethod
    def _check_date(v, what):
        if _parse_date(v) is None:
            raise ToolError("Invalid %s '%s'. Date format is \"YYYY-MM-DD\"." % (what, v))

    @staticmethod
    def _check_datetime(v, what):
        if _parse_dt(v) is None:
            raise ToolError("Invalid %s '%s'. Format: \"YYYY-MM-DD HH:MM:SS\"." % (what, v))

    @staticmethod
    def _check_duration(v):
        x = _num(v)
        if x is None or x <= 0:
            raise ToolError("Invalid duration '%s'. Duration must be a positive number of minutes." % (v,))

    # ======================================================================================
    # analytics
    # ======================================================================================
    def _analytics_rows(self, time_min, time_max):
        lo = hi = None
        if time_min is not None and str(time_min).strip():
            d = _parse_date(time_min)
            if d is None:
                raise ToolError("Invalid time_min '%s'. Date format is \"YYYY-MM-DD\"." % time_min)
            lo = d.isoformat()
        if time_max is not None and str(time_max).strip():
            d = _parse_date(time_max)
            if d is None:
                raise ToolError("Invalid time_max '%s'. Date format is \"YYYY-MM-DD\"." % time_max)
            hi = d.isoformat()
        return [r for r in ANALYTICS_ROWS
                if (lo is None or r["date_of_visit"] >= lo) and (hi is None or r["date_of_visit"] <= hi)]

    def _t_analytics__total_visits_count(self, time_min=None, time_max=None):
        out = {}
        for r in self._analytics_rows(time_min, time_max):
            out[r["date_of_visit"]] = out.get(r["date_of_visit"], 0) + 1
        return out

    def _t_analytics__engaged_users_count(self, time_min=None, time_max=None):
        out = {}
        for r in self._analytics_rows(time_min, time_max):
            out[r["date_of_visit"]] = out.get(r["date_of_visit"], 0) + (1 if r["user_engaged"] == "True" else 0)
        return out

    def _t_analytics__get_average_session_duration(self, time_min=None, time_max=None):
        acc = {}
        for r in self._analytics_rows(time_min, time_max):
            s, n = acc.get(r["date_of_visit"], (0.0, 0))
            acc[r["date_of_visit"]] = (s + float(r["session_duration_seconds"]), n + 1)
        return {d: s / n for d, (s, n) in acc.items()}

    def _t_analytics__traffic_source_count(self, time_min=None, time_max=None, traffic_source=None):
        rows = self._analytics_rows(time_min, time_max)
        if traffic_source is None or not traffic_source.strip():
            src = None
        else:
            src = traffic_source.strip().lower().replace("_", " ")
            if src not in TRAFFIC_SOURCES:
                raise ToolError("Traffic source not valid. Please choose from: 'direct', 'referral', "
                                "'search engine', 'social media'.")
        out = {}
        for r in rows:
            out[r["date_of_visit"]] = out.get(r["date_of_visit"], 0) + (
                1 if src is None or r["traffic_source"] == src else 0)
        return out

    def _t_analytics__get_visitor_information_by_id(self, visitor_id=None):
        self._need(visitor_id, "Visitor ID not provided.")
        vid = visitor_id.strip()
        for r in ANALYTICS_ROWS:
            if r["visitor_id"] == vid:
                return dict(r)
        raise ToolError("Visitor not found.")

    def _t_analytics__create_plot(self, time_min=None, time_max=None, value_to_plot=None, plot_type=None):
        self._need(time_min, "Start date not provided.")
        self._need(time_max, "End date not provided.")
        self._check_date(time_min, "time_min")
        self._check_date(time_max, "time_max")
        if value_to_plot not in PLOT_VALUES:
            raise ToolError("Value to plot must be one of " + ", ".join("'%s'" % v for v in PLOT_VALUES) + ".")
        if plot_type not in PLOT_TYPES:
            raise ToolError("Plot type must be one of 'bar', 'line', 'scatter', or 'histogram'.")
        path = "plots/%s_%s_%s_%s.png" % (time_min, time_max, value_to_plot, plot_type)
        self._plots.append(path)
        return path

    # ======================================================================================
    # calendar
    # ======================================================================================
    def _event(self, event_id):
        self._need(event_id, "Event ID not provided.")
        ev = self._tables["calendar_events"].get(event_id.strip())
        if ev is None:
            raise ToolError("Event not found.")
        return ev

    def _t_calendar__get_event_information_by_id(self, event_id=None, field=None):
        ev = self._event(event_id)
        self._need(field, "Field not provided.")
        field = field.strip()
        if field not in ev:
            raise ToolError("Field not found. Available fields are: \"event_id\", \"event_name\", "
                            "\"participant_email\", \"event_start\", \"duration\".")
        return _nanify({field: ev[field]})

    def _t_calendar__search_events(self, query=None, time_min=None, time_max=None):
        q = (query or "").strip().lower()
        terms = q.split()
        lo = hi = None
        if time_min is not None and time_min.strip():
            lo = _parse_dt(time_min)
            if lo is None:
                raise ToolError("Invalid time_min '%s'. Format: \"YYYY-MM-DD HH:MM:SS\"." % time_min)
        if time_max is not None and time_max.strip():
            hi = _parse_dt(time_max)
            if hi is None:
                raise ToolError("Invalid time_max '%s'. Format: \"YYYY-MM-DD HH:MM:SS\"." % time_max)
        out = []
        for ev in self._tables["calendar_events"].values():
            name = _sval(ev.get("event_name")).lower()
            mail = _sval(ev.get("participant_email")).lower()
            if q and not (q in name or q in mail or all(t in name + " " + mail for t in terms)):
                continue
            if lo is not None or hi is not None:
                start = _parse_dt(_sval(ev.get("event_start")))
                if start is None:
                    continue
                dur = _num(ev.get("duration")) or 0.0
                end = start + _dt.timedelta(minutes=dur)
                if lo is not None and end < lo:
                    continue
                if hi is not None and start > hi:
                    continue
            out.append(_nanify(ev))
            if len(out) == 5:
                break
        return out if out else "No events found."


    def _t_calendar__create_event(self, event_name=None, participant_email=None, event_start=None, duration=None):
        self._need(event_name, "Event name not provided.")
        self._need(participant_email, "Participant email not provided.")
        self._need(event_start, "Event start not provided.")
        self._need(duration, "Event duration not provided.")
        if not _ok_email(participant_email):
            raise ToolError("Invalid participant email address.")
        self._check_datetime(event_start, "event_start")
        self._check_duration(duration)
        table = self._tables["calendar_events"]
        eid = self._next_id(table)
        table[eid] = {"event_id": eid, "event_name": event_name, "participant_email": participant_email.lower(),
                      "event_start": event_start, "duration": duration}
        return eid

    def _t_calendar__delete_event(self, event_id=None):
        ev = self._event(event_id)
        del self._tables["calendar_events"][ev["event_id"]]
        return "Event deleted successfully."

    def _t_calendar__update_event(self, event_id=None, field=None, new_value=None):
        if not event_id or not field or new_value is None or new_value == "":
            raise ToolError("Event ID, field, or new value not provided.")
        ev = self._event(event_id)
        field = field.strip()
        if field not in ("event_name", "participant_email", "event_start", "duration"):
            raise ToolError("Field not valid. Available fields are: \"event_name\", \"participant_email\", "
                            "\"event_start\", \"duration\".")
        if field == "participant_email":
            if not _ok_email(new_value):
                raise ToolError("Invalid participant email address.")
            new_value = new_value.lower()
        elif field == "event_start":
            self._check_datetime(new_value, "event_start")
        elif field == "duration":
            self._check_duration(new_value)
        ev[field] = new_value
        return "Event updated successfully."

    # ======================================================================================
    # company directory
    # ======================================================================================
    def _t_company_directory__find_email_address(self, name=None):
        self._need(name, "Name not provided.")
        n = name.strip().lower()
        hits = [e for e in DIRECTORY if n in e]
        if not hits and " " in n:  # "first last" -> "first.last"
            hits = [e for e in DIRECTORY if n.replace(" ", ".") in e]
        return hits

    # ======================================================================================
    # CRM
    # ======================================================================================
    def _customer(self, customer_id):
        self._need(customer_id, "Customer ID not provided.")
        c = self._tables["crm_data"].get(customer_id.strip())
        if c is None:
            raise ToolError("Customer not found.")
        return c

    def _t_customer_relationship_manager__add_customer(self, customer_name=None, assigned_to_email=None,
                                                       status=None, customer_email=None, customer_phone=None,
                                                       last_contact_date=None, product_interest=None, notes=None,
                                                       follow_up_by=None):
        if not customer_name or not assigned_to_email or not status:
            raise ToolError("Please provide all required fields: customer_name, assigned_to_email, status.")
        if status not in STATUSES:
            raise ToolError("Status not valid. Please choose from: 'Qualified', 'Won', 'Lost', 'Lead', 'Proposal'.")
        if product_interest is not None and product_interest not in PRODUCTS:
            raise ToolError("Product interest not valid. Please choose from: 'Software', 'Hardware', 'Services', "
                            "'Consulting', 'Training'.")
        if not _ok_email(assigned_to_email):
            raise ToolError("Invalid assigned_to_email address.")
        if customer_email is not None and "@" not in customer_email:
            raise ToolError("Invalid customer_email address.")
        for v, what in ((last_contact_date, "last_contact_date"), (follow_up_by, "follow_up_by")):
            if v is not None:
                self._check_date(v, what)
        table = self._tables["crm_data"]
        cid = self._next_id(table)
        table[cid] = {
            "customer_id": cid, "assigned_to_email": assigned_to_email.lower(), "customer_name": customer_name,
            "customer_email": customer_email.lower() if customer_email else None, "customer_phone": customer_phone,
            "last_contact_date": last_contact_date, "product_interest": product_interest, "status": status,
            "follow_up_by": follow_up_by, "notes": notes,
        }
        return cid

    def _t_customer_relationship_manager__delete_customer(self, customer_id=None):
        c = self._customer(customer_id)
        del self._tables["crm_data"][c["customer_id"]]
        return "Customer deleted successfully."

    def _t_customer_relationship_manager__update_customer(self, customer_id=None, field=None, new_value=None):
        c = self._customer(customer_id)
        field = field.strip()
        allowed = ("customer_name", "assigned_to_email", "customer_email", "customer_phone", "last_contact_date",
                   "product_interest", "status", "notes", "follow_up_by")
        if field not in allowed:
            raise ToolError("Field not valid. Available fields are: " + ", ".join('"%s"' % f for f in allowed) + ".")
        if field == "status" and new_value not in STATUSES:
            raise ToolError("Status not valid. Please choose from: 'Qualified', 'Won', 'Lost', 'Lead', 'Proposal'.")
        if field == "product_interest" and new_value not in PRODUCTS:
            raise ToolError("Product interest not valid. Please choose from: 'Software', 'Hardware', 'Services', "
                            "'Consulting', 'Training'.")
        if field in ("assigned_to_email", "customer_email"):
            if "@" not in new_value:
                raise ToolError("Invalid email address.")
            new_value = new_value.lower()
        if field in ("last_contact_date", "follow_up_by"):
            self._check_date(new_value, field)
        c[field] = new_value
        return "Customer updated successfully."

    def _t_customer_relationship_manager__search_customers(self, customer_name=None, customer_email=None,
                                                           product_interest=None, status=None,
                                                           assigned_to_email=None, last_contact_date_min=None,
                                                           last_contact_date_max=None, follow_up_by_min=None,
                                                           follow_up_by_max=None):
        params = [customer_name, customer_email, product_interest, status, assigned_to_email,
                  last_contact_date_min, last_contact_date_max, follow_up_by_min, follow_up_by_max]
        if not any(p is not None and p.strip() for p in params):
            raise ToolError("No search parameters provided.")
        text = {"customer_name": customer_name, "customer_email": customer_email,
                "product_interest": product_interest, "status": status, "assigned_to_email": assigned_to_email}
        ranges = []
        for col, lo, hi in (("last_contact_date", last_contact_date_min, last_contact_date_max),
                            ("follow_up_by", follow_up_by_min, follow_up_by_max)):
            lo_d = hi_d = None
            if lo is not None and lo.strip():
                lo_d = _parse_date(lo)
                if lo_d is None:
                    raise ToolError("Invalid %s_min '%s'. Date format is \"YYYY-MM-DD\"." % (col, lo))
            if hi is not None and hi.strip():
                hi_d = _parse_date(hi)
                if hi_d is None:
                    raise ToolError("Invalid %s_max '%s'. Date format is \"YYYY-MM-DD\"." % (col, hi))
            if lo_d or hi_d:
                ranges.append((col, lo_d, hi_d))
        out = []
        for c in self._tables["crm_data"].values():
            ok = True
            for col, v in text.items():
                if v is not None and v.strip() and v.strip().lower() not in _sval(c.get(col)).lower():
                    ok = False
                    break
            if ok:
                for col, lo_d, hi_d in ranges:
                    d = _parse_date(_sval(c.get(col)))
                    if d is None or (lo_d and d < lo_d) or (hi_d and d > hi_d):
                        ok = False
                        break
            if ok:
                out.append(_nanify(c))
                if len(out) == 5:
                    break
        return out

    # ======================================================================================
    # email
    # ======================================================================================
    def _email(self, email_id):
        self._need(email_id, "Email ID not provided.")
        e = self._tables["emails"].get(email_id.strip())
        if e is None:
            raise ToolError("Email not found.")
        return e

    def _new_email(self, recipient, subject, body):
        table = self._tables["emails"]
        eid = self._next_id(table)
        table[eid] = {"email_id": eid, "inbox/outbox": "outbox", "sender/recipient": recipient.strip().lower(),
                      "subject": subject, "sent_datetime": self._now_ts(), "body": body}
        return eid

    def _t_email__get_email_information_by_id(self, email_id=None, field=None):
        e = self._email(email_id)
        self._need(field, "Field not provided.")
        f = field.strip()
        alias = {"sender": "sender/recipient", "recipient": "sender/recipient", "sender/recipient": "sender/recipient",
                 "sent_date": "sent_datetime", "sent_datetime": "sent_datetime", "email_id": "email_id",
                 "subject": "subject", "body": "body", "inbox/outbox": "inbox/outbox"}
        if f not in alias:
            raise ToolError("Field not found. Available fields: \"email_id\", \"sender\", \"subject\", "
                            "\"sent_date\", \"body\", \"inbox/outbox\".")
        return _nanify({f: e.get(alias[f])})

    def _t_email__search_emails(self, query=None, date_min=None, date_max=None):
        words = (query or "").lower().split()
        lo = hi = None
        if date_min is not None and date_min.strip():
            lo = _parse_date(date_min)
            if lo is None:
                raise ToolError("Invalid date_min '%s'. Format: \"YYYY-MM-DD\"." % date_min)
        if date_max is not None and date_max.strip():
            hi = _parse_date(date_max)
            if hi is None:
                raise ToolError("Invalid date_max '%s'. Format: \"YYYY-MM-DD\"." % date_max)
        hits = []
        for e in self._tables["emails"].values():
            combined = ("%s %s %s" % (_sval(e.get("subject")), _sval(e.get("body")),
                                      _sval(e.get("sender/recipient")))).lower()
            if not all(w in combined for w in words):
                continue
            d = _parse_date(_sval(e.get("sent_datetime")))
            if (lo or hi) and d is None:
                continue
            if lo and d < lo:
                continue
            if hi and d > hi:
                continue
            hits.append(e)
        hits.sort(key=lambda e: _sval(e.get("sent_datetime")), reverse=True)  # most recent first
        if not hits:
            return "No emails found."
        return [_nanify(e) for e in hits[:5]]

    def _t_email__send_email(self, recipient=None, subject=None, body=None):
        if not recipient or not subject or not body:
            raise ToolError("Recipient, subject, or body not provided.")
        if not _ok_email(recipient):
            raise ToolError("Invalid recipient email address.")
        self._new_email(recipient, subject, body)
        return "Email sent successfully."

    def _t_email__forward_email(self, email_id=None, recipient=None):
        if not email_id or not recipient:
            raise ToolError("Email ID or recipient not provided.")
        e = self._email(email_id)
        if not _ok_email(recipient):
            raise ToolError("Invalid recipient email address.")
        self._new_email(recipient, "FW: %s" % _sval(e.get("subject")), e.get("body"))
        return "Email forwarded successfully."

    def _t_email__reply_email(self, email_id=None, body=None):
        if not email_id or not body:
            raise ToolError("Email ID or body not provided.")
        e = self._email(email_id)
        self._new_email(_sval(e.get("sender/recipient")), _sval(e.get("subject")), body)
        return "Email replied successfully."

    def _t_email__delete_email(self, email_id=None):
        e = self._email(email_id)
        del self._tables["emails"][e["email_id"]]
        return "Email deleted successfully."

    # ======================================================================================
    # project management
    # ======================================================================================
    def _task(self, task_id):
        self._need(task_id, "Task ID not provided.")
        t = self._tables["project_tasks"].get(task_id.strip())
        if t is None:
            raise ToolError("Task not found.")
        return t

    def _t_project_management__get_task_information_by_id(self, task_id=None, field=None):
        t = self._task(task_id)
        self._need(field, "Field not provided.")
        f = field.strip()
        if f not in t:
            raise ToolError("Field not found. Available fields are: \"task_id\", \"task_name\", "
                            "\"assigned_to_email\", \"list_name\", \"due_date\", \"board\".")
        return _nanify({f: t[f]})

    def _t_project_management__search_tasks(self, task_name=None, assigned_to_email=None, list_name=None,
                                            due_date=None, board=None):
        crit = {"task_name": task_name, "assigned_to_email": assigned_to_email, "list_name": list_name,
                "due_date": due_date, "board": board}
        crit = {k: v.strip().lower() for k, v in crit.items() if v is not None and v.strip()}
        if not crit:
            raise ToolError("No search parameters provided.")
        out = []
        for t in self._tables["project_tasks"].values():
            if all(v in _sval(t.get(k)).lower() for k, v in crit.items()):
                out.append(_nanify(t))
                if len(out) == 200:
                    break
        return out

    def _t_project_management__create_task(self, task_name=None, assigned_to_email=None, list_name=None,
                                           due_date=None, board=None):
        if not all([task_name, assigned_to_email, list_name, due_date, board]):
            raise ToolError("Missing task details.")
        email = assigned_to_email.strip().lower()
        if email not in DIRECTORY:
            raise ToolError("Assignee email not valid. Please choose from the list of team members.")
        if list_name not in LISTS:
            raise ToolError("List not valid. Please choose from: 'Backlog', 'In Progress', 'In Review', 'Completed'.")
        if board not in BOARDS:
            raise ToolError("Board not valid. Please choose from: 'Back end', 'Front end', 'Design'.")
        self._check_date(due_date, "due_date")
        table = self._tables["project_tasks"]
        tid = self._next_id(table)
        table[tid] = {"task_id": tid, "task_name": task_name, "assigned_to_email": email, "list_name": list_name,
                      "due_date": due_date, "board": board}
        return tid

    def _t_project_management__delete_task(self, task_id=None):
        t = self._task(task_id)
        del self._tables["project_tasks"][t["task_id"]]
        return "Task deleted successfully."

    def _t_project_management__update_task(self, task_id=None, field=None, new_value=None):
        t = self._task(task_id)
        field = field.strip()
        allowed = ("task_name", "assigned_to_email", "list_name", "due_date", "board")
        if field not in allowed:
            raise ToolError("Field not valid. Available fields are: " + ", ".join('"%s"' % f for f in allowed) + ".")
        if field == "list_name" and new_value not in LISTS:
            raise ToolError("List not valid. Please choose from: 'Backlog', 'In Progress', 'In Review', 'Completed'.")
        if field == "board" and new_value not in BOARDS:
            raise ToolError("Board not valid. Please choose from: 'Back end', 'Front end', 'Design'.")
        if field == "assigned_to_email":
            new_value = new_value.strip().lower()
            if new_value not in DIRECTORY:
                raise ToolError("Assignee email not valid. Please choose from the list of team members.")
        if field == "due_date":
            self._check_date(new_value, "due_date")
        t[field] = new_value
        return "Task updated successfully."


def _selftest():
    env = Env()
    env.reset("calendar/001")
    print(env.call("calendar.search_events", {"query": "", "time_min": "2023-12-01 00:00:00",
                                              "time_max": "2023-12-01 23:59:59"}))
    print(env.call("analytics.total_visits_count", {"time_min": "2023-11-20"}))
    print(env.call("no_such_tool", {}))


if __name__ == "__main__":
    _selftest()
