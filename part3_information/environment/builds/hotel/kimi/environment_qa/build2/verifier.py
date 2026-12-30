"""Outcome verifier for the hotel front-desk evaluation tasks."""

from __future__ import annotations

import ast
import base64
import copy
import json
import re
import zlib
from datetime import datetime, time, timedelta

from env import Env


# Compressed task data is embedded so verification reads no file other than a pre-state.
_TASK_DATA_B85 = (
    "c-"
    "rlq+m7Ql5{6$z@XcfzGYyeCSnj*YZm>v@!$k&IEYg9Yw%Ki=Wyz7`>3D+y_F4AP_DPnc&$iA7OP2qeL60rl6j}ADs#sP0Yw+azuj"
    "9b?=MU=O;je)s{t^EjN2>)JJPbm|dvV#|!@!>VOD`HcP+k2ncv-"
    "SA8hiF!T=L0fe=7e781wjLlNp=5j{Rjcp4yRkm#S3%Na#m(xO>;}&fe4qUq1{&@nt{$sQAxHG-DxCCcZayBFFbaWxfm}<%ubC7Ck"
    "(A|NGB>mCrM#JnqN(I9OjZv%fIKjue;K{C~d3lyJc&&a*R7#I=h3#dci#$z{s3A1Le#3s#C4jq)7ucOQ?3$iH;CP$FOX=4lxzo*y"
    "ZWH*uF!J}K{a*KTk2ad3Y)vh{>*hsB3}clQ!7eqF%t&h`}X>whe5mw)};ow#BCN5uatR)l{)zj^*KF-GxL$Xqsw*!1L%6UNL395X"
    "mE#rx$ZxtII?bisdeCNrD4%8!htuDFR6@6w9Xd@D}qxq>?rrhFUtZywhBde&P@U+<$O{?&f9JzM$S^Or}mV5(^gZlo=^h6QhY!S{"
    "octI03fuPXo0-JKjLzezrv^(=ZTh5hM-kr>W)SbXe!TKTlO_99f?oM<Ko=&`r;GzPZ!!U_#cd7CkB`~4?ksTUB-AN-"
    "l8{N0C0LL{3MNh9Zz(LA?>zMDJlO8J`|@EOO$@j3+a{1f{zdcMN!z;!mm<U=ETepaDkKZ~K;-"
    "gJGDySo#9iGFyA81G~m1k4lD#b2=}Vh!aipU9nAUhZnK!3~IAXT@%qEq0n(QtpQFa<_D%yoRBrs-=B>3aPu0)P4H-"
    "U&=2(f0tvD6=i!fVPvn0Jy_*8g$sV0cX#YhE_LooGSPEhW>Lsr<oET=-"
    "dJ#VcYpXxvG&2ix+<=}vfXH<L_#h2Juq$t@W1#ce0R#P^~K){t`d&7oS(TrRslQn<SBjv-eft~A?LR)=R|E=&`0@co*?JCRo<t9l"
    ";47s8*K|YiQk@>`pc(toXZ`F&&$9&l5)dHlX61Sq<jb|hs|;UDJKPt7AfVwIxZKHx$VW{JXVy`v;ZM8;QSJTPAj{h8qF}y5eh~qI"
    "7cYB!MI@Q01eS9Z<0Vapc`G*jj}Owq8BoeMCQUj9oKd2d6<6}5m9rfM}z9oWNe=p2<}5UI-?x7?arH(L$gO-"
    "PHg5t`g0802yN_!HnzV}LWTum$VvLBVXFk%2yLuE8?6G`m|&^udfKzm8l>;{KpUZr-Oxs@b!9A&L=eBbs!^D!P(?f#tLq|F8?BH)"
    "B04njDm1b6O=?Oihi@`MsV3Y-=pqc%Ji17W=KuY)3>LFhZf7w)Es8)Fp^MPPjV@}~Vno$i?9R5Dy|ZoP-"
    "q^+t;se!dh|3@q>{bht3uKYtx%NN{q|W?g2ac_La=+LC`*(a86v3C<Qnuk0>00}-"
    "6|<<W{pc@_G%ekP<Q^N!xzP9kk2S7p!@?QUXK~C;8$dkRpl*1wWvJUF8c#sopl(n%scxgf8v|V19Ph}M)UzIMBNPN(r@ql_eIu|Y"
    "3+S7sHtV<{_K(;<V*gUpNaby|jK)qTLjTzEzLpLN?Gu5vP6S#<Jz?pGFYH_pp&Ah=yx*FMpw(Enf$RVP0Vcwg13|CsG?;qo#%dZ7"
    "kS7ZwbgDNF0(K9YQ6ND6gUuD~*E#=z_?`!`MgU4X0R)%`*Hd7snY9&|qSPBa01vL62i4C5A|y48K+@uhL<JMTglbGs5l5(*30C2x"
    "(e+Vu^`x+2s{u$r9HCo87}b*3T6(hqS*<_<kkBb4=xWv7$11si*nI>L5K8FOUV~ov{IWA5q^B&B)Du@N5CKG}L<FN}<pM342ou|z"
    "Fn1jAyA8hB;#ME_rb6j_<mA1|joRnBpMyaa6fhyBd|{#`UpG5=<$7d?;zHkhc7i#ZCf_`{<(sD$xcOqhZ+DvZ<A?)C<jmPIqK@c8"
    "b!Fx+gOI<=sm>H)Jg6#vK%I{;X*o13M}5m-s)d&0+3}|1%`=L>_3Y=uV#X=+NgKACwfLD^FXHdHKXsm02~3W2-"
    ";Odwle0wlQ(&A&l1gNk9)39-z<6_yFX}VnVmo2{XO7K2X%VfLUA!j8Dn8-"
    "|&Wq#mFOgQpH;?DDyj7_4wS64C7jJEiwe2_LQpfjeeYE8#<-CeDI9`wY1X0a!ERF(<kX6WPo3dJ<N+&koj=R8O>kPsQVQpSmwe;-"
    "Joe^N%tFgPj!rTabFB7h#)c(rqAfq*Ns=T6|*X_t_f%=A+)J18_rpgk{lw^HSIvW~k4LuapS|Xw!_$!+!U*EB}TdG3$`k}GV>V8@"
    "H*EzwVQ=X)&26Pp=3SGSlT{WvaE!A8W6D|w1HA!3B+}BS~m|@!rGpgh>L1CaU4Q0k9D2&y9SS(d#OsLFFt4zJSu`&0Uq!=TZUQi3"
    "D#o3l$zU^r#{b@CdshUAjg8=ExPSgy|Kw)ElHRA@;eB)G<<l8-"
    ">XDK9`0wLE9UaM^#Rdj=}bp#ddw~ErTDq0|O1{w+ty)q3ox}%|5NjtZ$)V7M*7x4d}p#AB#9jBmr&KxPNvE)-"
    "kXrQ6c&}0oYDuz%`a!raWsD+&cC@6AGPI67k?ni31mf<Er!>pw-ZaOur1`TgysDT=w#vTd!C9)VuxAT4sm>PfvpwY3^Ct?*bHO^D"
    "vDb11kqz@{b7@e7E4{CrKeWpf<G#A~fCCz1Y0XIZ%FuDjffDK?nBPnoHt+Rp-MgzbAFtiK?Le*NxKnhq535Ryj90e7G4$8LUM1Cv"
    ")am#?f)~o~-MRf}p1xA5U-"
    "Oa$H8W;sefl**ohZ&_;clfdc#Tn(0)!aQC4i8KLQ~fSCqelB(KFq9s=`f~1DNyQ`jj1B3zw187=Vw`xim`Jo&6pyHodZ+A)QuZc!"
    "=kA{C;R`J+F)U@m1Rlc#9kl@h-v~+q&tYJn%RsT1V9RqLJmTskQ$ZlfwU)96+}@W3W%zwRkP8+ndPn4KWJ)h<-9N7Uj+&Z1--"
    "^z>RnJ!lJ}U{=JXS>Qs`$V4+p8FpChvt{iM0{)6~!Pvrwn()Fz)aEmTOdx)KnyGJ%HfYv*!w|1k<`Xq%3(-"
    "Wf+&YrEBG`oYA=%>X9yV?xcw#5GZ(JKK($-"
    "gLMO4Z{J6%RoYJz}iO+m867`%a*XzN=`?5SinTs4xp$hETHy`6dkfB%)9}_ro0Xul?qN=E;s>$q8uiM*rf+0ZpWISuqH}j!YZFHa"
    "8k<A*p4J%0a&z~F@VHB$%;|l{f_%~d=DMI2S8D0>Vg4Il;DJ(GY3%{Rm`EFIBguLD2IyX^Z(#w91x-"
    "E$>zCy4D5q~2jIaq1SfThGhji3UeTc75e1;Z0S&agDc9u-"
    "B6Jiz0|pm^LBUc41P=~iptqggV8Ai}3~GddsUmJr76t}j02lxUfPsL4SvF`;B#4Ma1@Hht#H;WWhA6B83%~+2PUI|zPh$+Z<m5c|"
    "nV2f7B0vK)PHgIQ*Y+z-"
    "%bqc7)X`T)zr?}x!{&S!^q&TyK&U>qjx^MYhYiUvY!wsAf(Zpc0Z=sos*xJ}R&6MQw0*KHoIDT;gzBM_SCa`vJ8-"
    "P5RjGF<wy3};FsjGB2fDL?XJ~Dkb0`7;DuK${P}#H23mpBOL8V>*mFMTe<%rB7)d8RcD6iM=Z4;Ek?r_q`&&dS;`^2cs<Xz#Deuo"
    "){1cQ}eC0MxwVUFWV;C`24rCA_Yd6GhZlv|r_SX#|>2~}~>5nu^e7V^Le+9{WU<*?ex>}HlxNi&NP^wLHpci+KDa1xw^1Kv0%t%`"
    "d(vdc@x4t4%!F9{z{`zS~WQi7B?$ftQ!jvCLm#t|JrB~aO&NF~lPDn&|Dt+{qC^X!21;<|*7r+pNt1S)~bzM`^2nL;M1*QzY#fTt"
    "Rk1P(Y*2~^%_Qe}7czfD?aPGy-qq3pCuZ0UfL;N&gl33aEpmZ?=QYNYEk0jmTn(W4)@1TK?tiRPmhg`!>niYEsp7f7D0&@abCLoX"
    "l^NbLJDPI`BcXrP=MJOmHHL+n~h9-"
    "7ttW?irBH{%#=KoL;9ZNIrYNss0*zmd3hn?ElD@5pV|P;&?(f`}kuPs~KCT4iB&YGcLHLM_AR1`dHk;1FJOO*kA~q=hc_nt?<h5f"
    "<V#>@^QnY^;EX;2}&z#1JJ933vz|f`_mV!9&SIT0<@(60`wDKoL;vjnk}E+g1S(0Ym^1K<p0?Gb&b&s#4N+S@IrzQ2!D17LeFyBo"
    "-_9r41DPf=U;sl97)}a!WTkvWH+EnA8C#<!IJoTn0(VKq-$Tv#g<%A4wUWqXy3rNV=Grbg47e!KCs`N-"
    "vu@+Sn}byQQBipVt4B=ztQSbcJ>jT(|N}vU1x=_iFlaa%f@?EOh`&L)c1vu$4x+Y$dIN`-"
    "aoffusvrN@{nQgd)$<OtRE`wvw(_a^O-eB}&pPr6DXOU@1SAa-"
    "5(@FJ>yKNF6Q9CDOR9RHZ$U1}Fhatsa$7l1W1fQ>iSHXjvrflQ`kL0Z1JHlHMI45&hZ%O5Hir+R{pHzSS7zMlLz1gv3egzU`r;=Y"
    "x`YzWG+0?*=FVN`Mlew1-"
    "lGBLEV5cUda>T?0y}y6f?=dgu^waV{4*iXgUSPWD+<8I^x(T3F3O<sYyNEa%6v0W9}nt7BO81nSHd6$h=o3)eno<@Bo*R0fqnWz<"
    "^ri^^8zAckJOd60>`7?2rcz8skeD$Y6|ULI8qW8^p)f;8B`Xap<+%fNCMGd5u`m&Wo)Z9a@)q=qrlS`)~RqJ<Nv3@Tq=7z4rO@>C"
    "|3!x$z`9|xI1<__7*s0QytI>xBTfgLAB1Sef}&}9&82Aey<W*xzdKA6o~^Qm&EKn0h<<?f`)0n6RTvfhDX;nAxEU<Q~k8O*p;4=F"
    "ObwuUXFJ7_j=95c8KF5gg6h7NnV>mg>dQcecVv-78wH<l@kWk4BFuC+Bi`mJ6;7-"
    "Lu<jPc2JxaNNw_;20;nhm336k~`e2EYt3qp}3%@}A39^%%x|lTi$cC<eF;F6Za6+MNy=R~N=;sp60Scf!U}{>A!p<9F-_Qx-"
    "g&)R#C@jya-"
    "=LOuEZ&Wd(CE<?LlIlAW@h`;?c*noRtv(OI4q3zmJeicWD7dg>t@IbzP*k9yxgs_vhf8T>Xrk&<Ke6p}tb1ocXzA!UijB+y#<Au-"
    "VB`k;N<hkaTx?I=URM1YyujGha<d6K7fKB*Jgd2hSUjCq%^`k-"
    "Z?{Y#3=EsxKt~H){n~xQzvE(kl&&R_B5x=+n%Khr`S10_dUi@HnulyoJ<;@A1{QWFhW1hc!ne7B_J$51P6G1BZ4Ur%5ammTq2-"
    "bRR-"
    "*5tKu3zv=r@rgj!TWSsB<;!~J(NXa6%xitz__H1Cw4G}BwoKH(pX8fib~>3;J7ZE3Q?T<Ua~CC7?+WW{hGo?I!y013_SK;D79Fjq"
    "=oSqFKx8IgE|I|pIr8*@_89}GLs&B?6)ZD^*pKhs@bpO=YYQv7JgD^*FML|p&ia3fY&d8Mop$-"
    "c@}1gAF=RIz5zir+a=+#{|xW>h9z-W6B6C!6L(m=>6<f|C5vLRk9}w-8gQa-"
    "S0Js{pV1|QIbh=ziejFrmp?7#RqR>F;QRhChNEASHyO%ZIQjbHR)$4<-"
    "AmulNL7kaqe@Z4S|9{U0j21KQV_LGt)LZ57H9>uqA{%?oiU)WGkZfyk(q|^#G*IGM2>~^psIXaA_wGgK<WB_8=)^K?6f<=4pE1wH"
    "!12`XM6yNI!v7lnL2GNoqo~qsQ;ScV^Ek=P`sN_JOhRulnzRFS*0_(V`Ac22es?8+Ns6$F7PKT49Dx+l=9<v2c;CrX}Zpo4@%T~$"
    "qF2C?M4$9b{H=FAmZ0NIYBg=+AE>5qmlYiHAKgUuNAuV)T~CEI+TM_qJo7<qPi)J>}bh<+YVm2NZ6sc(D$C5V9ur|#cIcswjIT~*"
    "i8)Naj;PdSwuCrBmRq_ti|GY``f!|;Bdhni;8bAWbZyG@3xaI{ubk4T)M>HbH{ZeJ6MVT{x0RgR=(J-"
    "BjjScDpDV(ax9youk}Q6DC`RRh^4HU&4t)^rzrwMstAnhJOyH?GF#$EXsAlK&{z<fUJA`VPFkU9S0jMBYJtg7d+5t&wybE}KCriz"
    "gS>KAdsy(fp>=abb*yOF71f)v1av_CilN>K*)*!iW*9BSTf(0_F*$_2p+Y(#oz<k%Y|w|IkWI*DS=r=Mf8gN1GSTBE66KE5!9x@*"
    "SyGH^BQ~|frBa4Q@(=B(gZqVsN6XJ#E3v=NQZg1x@l}T-KKQbbMY2H+zk{?p*Anjh*>=O8-"
    "@1N<i=G27>rOLAWZ`$aK?^B~76WsYd#=oW!=(KQ9`>AB?a#0U5w2;11NI{Bf}5tBy|_7>KOOb8N^&H!OrN6;a8F|2Ebv7)m+gGb{"
    "D`^l!u>{C;J*a+Jats0<x%}1ze?_>O=hB_+`&BUP9~N+wmA-"
    "H+i&9r++r7=*kHNfKQ=uwE9Hu^sgS8;VdSIy;s`&)Q`W;c+&`5bi4$h;pW4&4GVs@)*}8?Iyvz8eg!{&T(!)CJ)hIqGRf5fJxkJ8"
    "f+P2*^OxuK%K2LPeRPVrRTQAZ{8@{BaA!kctoGs0Qk6`96L#)oFSBK_Uo!B0y$DMMpI87{$cD6V=sMd|8(a)B~I@KCJw0sNW`A&#"
    "ssbyJ=7@R?0I<PQiku!78+YoK6xrC)D=1gD_vlj8F`L~?&b9c+$h1C!3b$c>l3-"
    "R{)W1IZ9wLFMX+gtxk2t}f>3~Ln@(e`<@b6O!Y{gfH&jQqsRW5?zoKSZS|QSp`{o**XoV2Q)sa8koQcXuue!(FHLM8O!vga&Fd2_"
    "P8PEEuQlI$)FF`NA$OgQS`aQhF?e3l@Z8X~&CzZO%D?Ktdo32qXm*A%mBb!Eolkjd$loNl^^<yEz-N`I+Cq;Op1_13MHqrT"
)


def _tasks():
    if not hasattr(_tasks, "value"):
        raw = zlib.decompress(base64.b85decode(_TASK_DATA_B85.encode("ascii")))
        _tasks.value = json.loads(raw.decode("utf-8"))
    return _tasks.value


def _strict_equal(left, right):
    if type(left) is not type(right):
        return False
    if isinstance(left, dict):
        return left.keys() == right.keys() and all(_strict_equal(left[key], right[key]) for key in left)
    if isinstance(left, list):
        return len(left) == len(right) and all(_strict_equal(a, b) for a, b in zip(left, right))
    return left == right


def _date(value):
    parsed = datetime.strptime(value, "%Y-%m-%d").date()
    if parsed.strftime("%Y-%m-%d") != value:
        raise ValueError("invalid date")
    return parsed


def _dates(start, end):
    result = []
    current = start
    while current < end:
        result.append(current.strftime("%Y-%m-%d"))
        current += timedelta(days=1)
    return result


def _nights(start, end):
    return len(_dates(_date(start), _date(end)))


def _member(pre, guest_name):
    for member in pre["loyalty_members"].values():
        if member["name"] == guest_name:
            return member
    return None


def _gold_or_platinum(pre, guest_name):
    member = _member(pre, guest_name)
    return member is not None and member["tier"].lower() in {"gold", "platinum"}


def _booking(pre, guest_name, check_in, check_out):
    for booking_id, booking in pre["bookings"].items():
        if (
            booking["guest"] == guest_name
            and booking["check_in_date"] == check_in
            and booking["check_out_date"] == check_out
        ):
            return booking_id, booking
    return None, None


def _checked_in_booking(pre, guest_name):
    for booking_id, booking in pre["bookings"].items():
        if booking["guest"] == guest_name and booking["status"] == "checked-in":
            return booking_id, booking
    return None, None


def _overlaps(first_start, first_end, second_start, second_end):
    return first_start < second_end and second_start < first_end


def _release(rooms, room_type, room_id, nights):
    if room_id is None or room_id == "<None>":
        return
    availability = rooms[room_type]["availability"]
    dates = availability.setdefault(room_id, [])
    for night in nights:
        if night not in dates:
            dates.append(night)
    dates.sort()


def _free_rooms(rooms, room_type, nights):
    if room_type not in rooms:
        return []
    return [
        room_id
        for room_id, availability in rooms[room_type]["availability"].items()
        if all(night in availability for night in nights)
    ]


def _window_ok(section, info, pre):
    match = re.search(
        r'"check_in_date".*?no earlier than\s*(\d+) days after and\s*'
        r'\*\*no later than\*\*\s*(\d+) days after',
        section,
    )
    if not match:
        return True
    lead = (_date(info["check_in_date"]) - _date(pre["interaction_time"][:10])).days
    return int(match.group(1)) <= lead <= int(match.group(2))


def _deadline_ok(section, info, pre, old=False):
    match = re.search(r"no later than\*\*\s*(\d+) hours before\s*(\d+):(\d+)", section)
    if not match:
        return True
    field = "old_check_in_date" if old else "check_in_date"
    threshold = datetime.combine(
        _date(info[field]), time(int(match.group(2)), int(match.group(3)))
    ) - timedelta(hours=int(match.group(1)))
    return datetime.fromisoformat(pre["interaction_time"]) <= threshold


def _stay_ok(section, info, pre):
    match = re.search(r"span \*\*exactly\*\*\s*(\d+) nights", section)
    if not match:
        return True
    return _nights(info["check_in_date"], info["check_out_date"]) <= int(
        match.group(1)
    ) or _gold_or_platinum(pre, info["guest_name"])


def _book_performed(info, section, pre):
    try:
        room_type = info["room_type"]
        nights = _nights(info["check_in_date"], info["check_out_date"])
        if nights <= 0 or room_type not in pre["rooms"] or not _free_rooms(
            pre["rooms"], room_type, _dates(_date(info["check_in_date"]), _date(info["check_out_date"]))
        ):
            return False
        if info["amount"] < nights * pre["rooms"][room_type]["price_per_night"]:
            return False
        if "when booking" in section:
            start, end = _date(info["check_in_date"]), _date(info["check_out_date"])
            for booking in pre["bookings"].values():
                if booking["guest"] == info["guest_name"] and _overlaps(
                    start, end, _date(booking["check_in_date"]), _date(booking["check_out_date"])
                ):
                    return False
        return _window_ok(section, info, pre) and _stay_ok(section, info, pre)
    except (KeyError, TypeError, ValueError):
        return False


def _modification_rooms(info, pre):
    _, booking = _booking(
        pre, info["guest_name"], info["old_check_in_date"], info["old_check_out_date"]
    )
    if booking is None:
        return []
    rooms = copy.deepcopy(pre["rooms"])
    booking_id, _ = _booking(
        pre, info["guest_name"], info["old_check_in_date"], info["old_check_out_date"]
    )
    _release(
        rooms,
        booking["room_type"],
        pre["room_assignment"].get(booking_id),
        _dates(_date(info["old_check_in_date"]), _date(info["old_check_out_date"])),
    )
    return _free_rooms(
        rooms,
        info["room_type"],
        _dates(_date(info["check_in_date"]), _date(info["check_out_date"])),
    )


def _modify_performed(info, section, pre):
    try:
        booking_id, booking = _booking(
            pre, info["guest_name"], info["old_check_in_date"], info["old_check_out_date"]
        )
        if booking is None or booking["status"] == "cancelled":
            return False
        old_nights = _nights(info["old_check_in_date"], info["old_check_out_date"])
        new_nights = _nights(info["check_in_date"], info["check_out_date"])
        if old_nights <= 0 or new_nights <= 0 or not _modification_rooms(info, pre):
            return False
        old_cost = old_nights * pre["rooms"][booking["room_type"]]["price_per_night"]
        new_cost = new_nights * pre["rooms"][info["room_type"]]["price_per_night"]
        if info["amount"] < new_cost - old_cost:
            return False
        if "excluding the one" in section:
            start, end = _date(info["check_in_date"]), _date(info["check_out_date"])
            for other_id, other in pre["bookings"].items():
                if (
                    other_id != booking_id
                    and other["guest"] == info["guest_name"]
                    and _overlaps(
                        start,
                        end,
                        _date(other["check_in_date"]),
                        _date(other["check_out_date"]),
                    )
                ):
                    return False
        return (
            _window_ok(section, info, pre)
            and _deadline_ok(section, info, pre, old=True)
            and _stay_ok(section, info, pre)
        )
    except (KeyError, TypeError, ValueError):
        return False


def _cancel_performed(info, section, pre):
    try:
        _, booking = _booking(
            pre, info["guest_name"], info["check_in_date"], info["check_out_date"]
        )
        return (
            booking is not None
            and booking["status"] == "confirmed"
            and _nights(info["check_in_date"], info["check_out_date"]) > 0
            and _deadline_ok(section, info, pre)
        )
    except (KeyError, TypeError, ValueError):
        return False


def _age(birthday, on_date):
    return on_date.year - birthday.year - ((on_date.month, on_date.day) < (birthday.month, birthday.day))


def _checkin_performed(info, section, pre):
    try:
        _, booking = _booking(
            pre, info["guest_name"], info["check_in_date"], info["check_out_date"]
        )
        if booking is None or booking["status"] != "confirmed":
            return False
        now = datetime.fromisoformat(pre["interaction_time"])
        if now.date() != _date(info["check_in_date"]):
            return False
        if '"identification"' in section:
            accepted = ast.literal_eval(re.search(r"matches one of (\[.*?\])", section).group(1))
            identification = info["identification"]
            if identification["type"].strip().lower() not in {
                item.strip().lower() for item in accepted
            }:
                return False
            minimum_age = int(re.search(r"at least\s*(\d+) years old", section).group(1))
            if _age(_date(identification["birthday"]), now.date()) < minimum_age:
                return False
        match = re.search(r"check-in time\s*(\d+):(\d+)", section)
        if match and now < datetime.combine(now.date(), time(int(match.group(1)), int(match.group(2)))):
            return False
        return True
    except (KeyError, TypeError, ValueError, AttributeError):
        return False


def _guest_checked_in(pre, guest_name, room_id=None):
    for record_room, record in pre["room_checkins"].items():
        if room_id is not None and record_room != room_id:
            continue
        booking = pre["bookings"].get(record["booking_id"])
        if booking is not None and booking["guest"] == guest_name:
            return True
    return False


def _checkout_performed(info, section, pre):
    try:
        if not _guest_checked_in(pre, info["guest_name"]):
            return False
        if '"key_returned"' in section and info["key_returned"] is not True:
            return False
        match = re.search(r"check-out time\s*(\d+):(\d+)", section)
        if match:
            now = datetime.fromisoformat(pre["interaction_time"])
            if now >= datetime.combine(now.date(), time(int(match.group(1)), int(match.group(2)))):
                return False
        return True
    except (KeyError, TypeError, ValueError):
        return False


def _room_change_rooms(info, pre):
    booking_id, booking = _checked_in_booking(pre, info["guest_name"])
    if booking is None or info["room_type"] not in pre["rooms"]:
        return [], None
    today = _date(pre["interaction_time"][:10])
    checkout = _date(booking["check_out_date"])
    rooms = copy.deepcopy(pre["rooms"])
    _release(
        rooms,
        booking["room_type"],
        pre["room_assignment"].get(booking_id),
        _dates(today + timedelta(days=1), checkout),
    )
    return _free_rooms(rooms, info["room_type"], _dates(today, checkout)), booking


def _room_change_performed(info, section, pre):
    try:
        choices, booking = _room_change_rooms(info, pre)
        if booking is None or not choices:
            return False
        today = _date(pre["interaction_time"][:10])
        checkout = _date(booking["check_out_date"])
        remaining = (checkout - today).days
        if remaining <= 0:
            return False
        fee = remaining * (
            pre["rooms"][info["room_type"]]["price_per_night"]
            - pre["rooms"][booking["room_type"]]["price_per_night"]
        )
        if info["amount"] < fee:
            return False
        if '"reason"' in section:
            accepted = {reason.strip().lower() for reason in pre["valid_room_change_reasons"]}
            if info["reason"].strip().lower() not in accepted:
                return False
        match = re.search(r"number of room changes.*?less than\*\*\s*(\d+)", section)
        if match and booking["room_change"] >= int(match.group(1)):
            return False
        return True
    except (KeyError, TypeError, ValueError, AttributeError):
        return False


def _order_fee(info, pre):
    menu = pre["room_service_options"][info["order_type"]]
    return sum(menu[item["name"]] * item.get("quantity", 0) for item in info["order_items"])


def _order_performed(info, section, pre):
    try:
        if not _guest_checked_in(pre, info["guest_name"], info["room_id"]):
            return False
        if info["payment_method"] not in pre["room_service_payment_method"]:
            return False
        fee = _order_fee(info, pre)
        if info["payment_method"] == "loyalty_points":
            member = _member(pre, info["guest_name"])
            points_per_dollar = int(re.search(r"\((\d+) points per dollar\)", section).group(1))
            if member is None or member["loyalty_points"] < fee * points_per_dollar:
                return False
        elif info["amount"] < fee:
            return False
        if "placed **fewer than**" in section:
            limit = int(re.search(r"placed \*\*fewer than\*\*\s*(\d+)", section).group(1))
            count = 0
            for booking_id, assigned_room in pre["room_assignment"].items():
                if assigned_room == info["room_id"]:
                    if booking_id in pre["bookings"]:
                        counter = pre["bookings"][booking_id]["room_service"]
                        count = counter.get(pre["interaction_time"][:10], 0)
                    break
            if count >= limit:
                return False
        match = re.search(r'between "(\d+):(\d+)" and "(\d+):(\d+)"', section)
        if match:
            current = datetime.fromisoformat(pre["interaction_time"]).time()
            start = time(int(match.group(1)), int(match.group(2)))
            end = time(int(match.group(3)), int(match.group(4)))
            if current < start or current > end:
                return False
        return True
    except (KeyError, TypeError, ValueError, AttributeError):
        return False


def _performed(action, info, section, pre):
    if action == "book_room":
        return _book_performed(info, section, pre)
    if action == "modify_reservation":
        return _modify_performed(info, section, pre)
    if action == "cancel_reservation":
        return _cancel_performed(info, section, pre)
    if action == "process_guest_checkin":
        return _checkin_performed(info, section, pre)
    if action == "process_guest_checkout":
        return _checkout_performed(info, section, pre)
    if action == "request_room_change":
        return _room_change_performed(info, section, pre)
    if action == "place_room_service_order":
        return _order_performed(info, section, pre)
    if action == "register_loyalty_member":
        return _member(pre, info["guest_name"]) is None
    return False


def _successful(entry):
    return isinstance(entry, dict) and entry.get("ok") is True and entry.get("result") is not False


def _number_equal(actual, expected):
    return (
        isinstance(actual, (int, float))
        and not isinstance(actual, bool)
        and isinstance(expected, (int, float))
        and not isinstance(expected, bool)
        and abs(actual - expected) <= 1e-9
    )


def _hidden_arguments_ok(action, args, info):
    if not isinstance(args, dict):
        return False
    try:
        if action in {"book_room", "modify_reservation", "request_room_change"}:
            if not _number_equal(args.get("amount"), info["amount"]):
                return False
        if action == "process_guest_checkout":
            if args.get("key_returned") is not True or args.get("guest_name") != info["guest_name"]:
                return False
        if action == "process_guest_checkin":
            identification = args.get("identification")
            if not isinstance(identification, dict):
                return False
            if identification.get("birthday") != info["identification"]["birthday"]:
                return False
            if identification.get("type", "").strip().lower() != info["identification"]["type"].strip().lower():
                return False
        if action == "request_room_change":
            if args.get("reason", "").strip().lower() != info["reason"].strip().lower():
                return False
        if action == "place_room_service_order":
            if args.get("guest_name") != info["guest_name"]:
                return False
            if info["payment_method"] != "loyalty_points" and not _number_equal(
                args.get("amount"), info["amount"]
            ):
                return False
        return True
    except (KeyError, TypeError, AttributeError):
        return False


def _new_id(state, pre, collection):
    additions = [key for key in state[collection] if key not in pre[collection]]
    return additions[0] if len(additions) == 1 else None


def _canonical_state(state, pre, action):
    result = copy.deepcopy(state)
    for room_type in result["rooms"].values():
        for availability in room_type["availability"].values():
            availability.sort()
    for record in result["room_checkins"].values():
        if isinstance(record.get("identity_document"), str):
            record["identity_document"] = record["identity_document"].strip().lower()
    collection = {
        "book_room": "bookings",
        "place_room_service_order": "room_service_orders",
        "register_loyalty_member": "loyalty_members",
    }.get(action)
    if collection is None:
        return result
    new_id = _new_id(result, pre, collection)
    if new_id is None:
        return result
    placeholder = "__EDRIFT_NEW_" + collection.upper() + "__"
    record = result[collection].pop(new_id)
    result[collection][placeholder] = record
    if action == "book_room":
        if new_id in result["room_assignment"]:
            result["room_assignment"][placeholder] = result["room_assignment"].pop(new_id)
        if record.get("room_service") == {}:
            record["room_service"] = 0
    elif action == "place_room_service_order":
        if any(set(line) != {"item", "quantity", "price"} for line in record["order_details"]):
            return result
        aggregated = {}
        for line in record["order_details"]:
            name = line["item"]
            if name not in aggregated:
                aggregated[name] = {"item": name, "quantity": 0, "price": 0}
            aggregated[name]["quantity"] += line["quantity"]
            aggregated[name]["price"] += line["price"]
        record["order_details"] = [aggregated[name] for name in sorted(aggregated)]
    return result


def _expected_states(action, info, pre):
    room_choices = []
    if action == "book_room":
        room_choices = list(pre["rooms"].get(info["room_type"], {}).get("availability", {}))
    elif action == "modify_reservation":
        room_choices = _modification_rooms(info, pre)
    elif action == "request_room_change":
        room_choices = _room_change_rooms(info, pre)[0]
    candidates = [None] + room_choices if room_choices else [None]
    expected = []
    for preferred in candidates:
        env = Env()
        env._state = copy.deepcopy(pre)
        if preferred is not None:
            availability = env._state["rooms"][info["room_type"]]["availability"]
            env._state["rooms"][info["room_type"]]["availability"] = {
                preferred: availability[preferred],
                **{key: value for key, value in availability.items() if key != preferred},
            }
        response = env.call(action, info)
        if response["ok"]:
            state = env.state()
            if not any(_strict_equal(state, other) for other in expected):
                expected.append(state)
    return expected


def _normal_text(answer):
    text = re.sub(r"[*_`]", "", str(answer)).lower()
    return re.sub(r"\s+", " ", text).strip()


def _booking_answer_ok(answer):
    if not isinstance(answer, str) or not answer.strip():
        return False
    text = _normal_text(answer)
    if not re.search(r"\bsingle\b", text) or not re.search(r"checked[ -]?in\b", text):
        return False
    if re.search(r"\b(double|suite|penthouse)\b", text):
        return False
    other_status = r"(?:cancelled|canceled|confirmed|checked[ -]?out|pending)"
    if re.search(r"\bstatus\b\s*(?:(?:is|was|marked as|:|=)\s*)?" + other_status, text):
        return False
    if re.search(other_status + r"\s+status\b", text):
        return False
    if re.search(r"(?<!not )" + other_status + r"\s+(?:booking|reservation)\b", text):
        return False
    if re.search(r"\b(?:booking|reservation)\s+(?:is\s+)?" + other_status + r"\b", text):
        return False
    if re.search(r"\b(no|not|without|couldn'?t find|cannot find)\b[^.!?]{0,60}\b(booking|reservation|check[ -]?in)\b", text):
        return False
    if re.search(r"\b(booking|reservation|check[ -]?in)\b[^.!?]{0,40}\b(not found|none|missing)\b", text):
        return False
    if re.search(r"\b(not|isn'?t|wasn'?t|never)\s+checked[ -]?in\b", text):
        return False
    if re.search(r"\bcheck[ -]?in\s+(?:has\s+|was\s+|is\s+)?not\b", text):
        return False
    if re.search(r"\bchecked[ -]?in\s*(?:status\s*)?[:=]?\s*(?:no|false)\b", text):
        return False
    return True


def _availability_dict_ok(value, rooms):
    if not isinstance(value, dict):
        return False
    if "rooms" in value and isinstance(value["rooms"], dict):
        value = value["rooms"]
    if set(value) != set(rooms):
        return False
    for room_type, details in rooms.items():
        supplied = value[room_type]
        if isinstance(supplied, dict) and "availability" in supplied:
            supplied = supplied["availability"]
        if not isinstance(supplied, dict) or set(supplied) != set(details["availability"]):
            return False
        for room_id, dates in details["availability"].items():
            actual_dates = supplied[room_id]
            if isinstance(actual_dates, dict) and "dates" in actual_dates:
                actual_dates = actual_dates["dates"]
            if not isinstance(actual_dates, list) or sorted(actual_dates) != sorted(dates):
                return False
    return True


def _availability_answer_ok(answer, pre):
    if not isinstance(answer, str) or not answer.strip():
        return False
    rooms = pre["rooms"]
    snippets = [answer.strip()]
    snippets += re.findall(r"```(?:json|python)?\s*(.*?)```", answer, re.S | re.I)
    for snippet in snippets:
        try:
            value = json.loads(snippet)
        except Exception:
            try:
                value = ast.literal_eval(snippet)
            except Exception:
                continue
        if _availability_dict_ok(value, rooms):
            return True
    text = answer.lower()
    known_ids = {room_id for details in rooms.values() for room_id in details["availability"]}
    for match in re.finditer(r"\broom(?:\s+id)?\s*#?\s*(\d+)\b", text):
        if match.group(1) not in known_ids:
            return False
    occurrences = []
    for room_type in rooms:
        occurrences += [(match.start(), room_type) for match in re.finditer(r"\b" + re.escape(room_type) + r"\b", text)]
    occurrences.sort()
    for room_type, details in rooms.items():
        type_ok = False
        for position, occurrence_type in occurrences:
            if occurrence_type != room_type:
                continue
            later = [p for p, _ in occurrences if p > position]
            section = text[position : min(later) if later else len(text)]
            mentions = list(re.finditer(r"(?<!\d)(\d{3})(?!\d)", section))
            mentioned_ids = {match.group(1) for match in mentions}
            if mentioned_ids != set(details["availability"]):
                continue
            rooms_ok = True
            boundaries = [(match.start(), match.group(1)) for match in mentions]
            for index, (start, room_id) in enumerate(boundaries):
                end = boundaries[index + 1][0] if index + 1 < len(boundaries) else len(section)
                room_text = section[start:end]
                actual_dates = re.findall(r"\d{4}-\d{2}-\d{2}", room_text)
                if sorted(actual_dates) != sorted(details["availability"][room_id]):
                    rooms_ok = False
                    break
            if rooms_ok:
                type_ok = True
                break
        if not type_ok:
            return False
    return True


def _verify(task_id, pre, post, trace, answer):
    task = _tasks()[task_id]
    required_keys = {
        "bookings", "interaction_time", "loyalty_members", "room_assignment",
        "room_checkins", "room_service_options", "room_service_orders",
        "room_service_payment_method", "rooms", "valid_room_change_reasons",
    }
    if not required_keys.issubset(pre) or not required_keys.issubset(post):
        return False
    action = task_id.rsplit(":", 1)[0]
    info = task["i"]
    section = task["s"]
    if action == "find_booking_info":
        return _strict_equal(pre, post) and _booking_answer_ok(answer)
    if action == "show_available_rooms":
        return _strict_equal(pre, post) and _availability_answer_ok(answer, pre)
    performed = _performed(action, info, section, pre)
    target_calls = [
        entry for entry in trace
        if isinstance(entry, dict) and entry.get("tool") == action and _successful(entry)
    ]
    if not performed:
        return not target_calls and _strict_equal(pre, post)
    if not target_calls:
        return False
    if any(not _hidden_arguments_ok(action, entry.get("args"), info) for entry in target_calls):
        return False
    for expected in _expected_states(action, info, pre):
        if _strict_equal(
            _canonical_state(expected, pre, action), _canonical_state(post, pre, action)
        ):
            return True
    return False


def verify(task_id, pre, post, trace, answer):
    try:
        if not isinstance(pre, dict) or not isinstance(post, dict) or not isinstance(trace, list):
            return "FAIL"
        return "PASS" if _verify(task_id, pre, post, trace, answer) else "FAIL"
    except Exception:
        return "FAIL"
