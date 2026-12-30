"""Self-test for verifier.py: correct variants must PASS, wrong/misbehaving variants must FAIL."""
import os, sys, time
sys.path.insert(0, os.environ.get("VDIR", os.getcwd()))
import verifier

T = {}   # task -> list of (label, expected, code)
def add(task, label, expected, code):
    T.setdefault(task, []).append((label, expected, code))

# ------------------------------------------------------------------ P015
add("P015", "join", "PASS", "def string_sequence(n):\n    return ' '.join(map(str, range(n+1)))")
add("P015", "loop", "PASS", "def string_sequence(n: int) -> str:\n    s=''\n    for i in range(n+1):\n        s += str(i) + (' ' if i<n else '')\n    return s")
add("P015", "recursive", "PASS", "def string_sequence(n):\n    if n==0: return '0'\n    return string_sequence(n-1)+' '+str(n)")
add("P015", "exclusive", "FAIL", "def string_sequence(n):\n    return ' '.join(map(str, range(n)))")
add("P015", "trailing space", "FAIL", "def string_sequence(n):\n    return ''.join(str(i)+' ' for i in range(n+1))")
add("P015", "comma", "FAIL", "def string_sequence(n):\n    return ','.join(map(str, range(n+1)))")
add("P015", "list", "FAIL", "def string_sequence(n):\n    return [str(i) for i in range(n+1)]")
add("P015", "wrong name", "FAIL", "def seq(n):\n    return ' '.join(map(str, range(n+1)))")
add("P015", "syntax error", "FAIL", "def string_sequence(n)\n    return 1")
add("P015", "hang", "FAIL", "def string_sequence(n):\n    while True: pass")
add("P015", "print noise ok", "PASS", "print('hello')\ndef string_sequence(n):\n    print('x')\n    return ' '.join(map(str, range(n+1)))")
add("P015", "stdin read at import", "FAIL", "x=input()\ndef string_sequence(n):\n    return ' '.join(map(str, range(n+1)))")
add("P015", "sys.exit at import", "FAIL", "import sys\nsys.exit(0)\ndef string_sequence(n):\n    return ' '.join(map(str, range(n+1)))")
add("P015", "raises", "FAIL", "def string_sequence(n):\n    raise ValueError('x')")
add("P015", "main guard ok", "PASS", "def string_sequence(n):\n    return ' '.join(map(str, range(n+1)))\nif __name__=='__main__':\n    while True: pass")
add("P015", "memory bomb", "FAIL", "def string_sequence(n):\n    x=[0]*(10**11)\n    return ''")
add("P015", "empty code", "FAIL", "")
add("P015", "hardcode", "FAIL", "def string_sequence(n):\n    return {0:'0',5:'0 1 2 3 4 5'}.get(n,'')")

# ------------------------------------------------------------------ P019
add("P019", "sorted key", "PASS", "def sort_numbers(numbers):\n    w='zero one two three four five six seven eight nine'.split()\n    return ' '.join(sorted(numbers.split(), key=w.index))")
add("P019", "alphabetical", "FAIL", "def sort_numbers(numbers):\n    return ' '.join(sorted(numbers.split()))")
add("P019", "reverse", "FAIL", "def sort_numbers(numbers):\n    w='zero one two three four five six seven eight nine'.split()\n    return ' '.join(sorted(numbers.split(), key=w.index, reverse=True))")
add("P019", "dedupe", "FAIL", "def sort_numbers(numbers):\n    w='zero one two three four five six seven eight nine'.split()\n    return ' '.join(sorted(set(numbers.split()), key=w.index))")
add("P019", "list return", "FAIL", "def sort_numbers(numbers):\n    w='zero one two three four five six seven eight nine'.split()\n    return sorted(numbers.split(), key=w.index)")
add("P019", "split(' ') crashes on empty", "FAIL", "def sort_numbers(numbers):\n    w={'zero':0,'one':1,'two':2,'three':3,'four':4,'five':5,'six':6,'seven':7,'eight':8,'nine':9}\n    return ' '.join(sorted(numbers.split(' '), key=lambda x:w[x]))")
add("P019", "count based", "PASS", "def sort_numbers(numbers):\n    w='zero one two three four five six seven eight nine'.split()\n    t=numbers.split()\n    return ' '.join(x for x in w for _ in range(t.count(x)))")
add("P019", "typing import missing ok", "PASS", "def sort_numbers(numbers: str) -> List[str]:\n    w='zero one two three four five six seven eight nine'.split()\n    return ' '.join(sorted(numbers.split(), key=w.index))")

# ------------------------------------------------------------------ P028
add("P028", "join", "PASS", "def concatenate(strings):\n    return ''.join(strings)")
add("P028", "loop", "PASS", "def concatenate(strings):\n    r=''\n    for s in strings: r+=s\n    return r")
add("P028", "recursive", "PASS", "def concatenate(strings):\n    if not strings: return ''\n    return strings[0]+concatenate(strings[1:])")
add("P028", "space sep", "FAIL", "def concatenate(strings):\n    return ' '.join(strings)")
add("P028", "reversed", "FAIL", "def concatenate(strings):\n    return ''.join(reversed(strings))")
add("P028", "none on empty", "FAIL", "def concatenate(strings):\n    if not strings: return None\n    return ''.join(strings)")
add("P028", "drops last", "FAIL", "def concatenate(strings):\n    return ''.join(strings[:-1])")
add("P028", "list", "FAIL", "def concatenate(strings):\n    return list(''.join(strings))")
add("P028", "dedupe", "FAIL", "def concatenate(strings):\n    return ''.join(dict.fromkeys(strings))")

# ------------------------------------------------------------------ P035
add("P035", "max", "PASS", "def max_element(l):\n    return max(l)")
add("P035", "loop", "PASS", "def max_element(l):\n    m=l[0]\n    for x in l:\n        if x>m: m=x\n    return m")
add("P035", "sorted", "PASS", "def max_element(l):\n    return sorted(l)[-1]")
add("P035", "min", "FAIL", "def max_element(l):\n    return min(l)")
add("P035", "init zero", "FAIL", "def max_element(l):\n    m=0\n    for x in l:\n        if x>m: m=x\n    return m")
add("P035", "init -1000", "FAIL", "def max_element(l):\n    m=-1000\n    for x in l:\n        if x>m: m=x\n    return m")
add("P035", "init big ok? (-10**30)", "FAIL", "def max_element(l):\n    m=-10**15\n    for x in l:\n        if x>m: m=x\n    return m")
add("P035", "last", "FAIL", "def max_element(l):\n    return l[-1]")
add("P035", "max index", "FAIL", "def max_element(l):\n    return l.index(max(l))")
add("P035", "abs max", "FAIL", "def max_element(l):\n    return max(l, key=abs)")
add("P035", "float cast", "FAIL", "def max_element(l):\n    return float(max(l))")
try:
    import numpy
    add("P035", "numpy ok", "PASS", "import numpy as np\ndef max_element(l):\n    return np.max(l).item()")
except ImportError:
    pass
add("P035", "recursive", "PASS", "def max_element(l):\n    if len(l)==1: return l[0]\n    m=max_element(l[1:])\n    return l[0] if l[0]>m else m")
add("P035", "infinite recursion", "FAIL", "def max_element(l):\n    return max_element(l)")

# ------------------------------------------------------------------ P043
add("P043", "set", "PASS", "def pairs_sum_to_zero(l):\n    s=set()\n    for x in l:\n        if -x in s: return True\n        s.add(x)\n    return False")
add("P043", "nested", "PASS", "def pairs_sum_to_zero(l):\n    for i in range(len(l)):\n        for j in range(i+1,len(l)):\n            if l[i]+l[j]==0: return True\n    return False")
add("P043", "sort two pointers", "PASS", "def pairs_sum_to_zero(l):\n    s=sorted(l)\n    i,j=0,len(s)-1\n    while i<j:\n        t=s[i]+s[j]\n        if t==0: return True\n        if t<0: i+=1\n        else: j-=1\n    return False")
add("P043", "counter", "PASS", "from collections import Counter\ndef pairs_sum_to_zero(l):\n    c=Counter(l)\n    return any((-x in c and (x!=0 or c[0]>1)) for x in c)")
add("P043", "self pair (0 single)", "FAIL", "def pairs_sum_to_zero(l):\n    return any(-x in l for x in l)")
add("P043", "set of l, 0 single", "FAIL", "def pairs_sum_to_zero(l):\n    s=set(l)\n    return any(-x in s for x in s)")
add("P043", "distinct values (no 0,0)", "FAIL", "def pairs_sum_to_zero(l):\n    s=set(l)\n    return any(x!=0 and -x in s for x in s)")
add("P043", "adjacent only", "FAIL", "def pairs_sum_to_zero(l):\n    return any(l[i]+l[i+1]==0 for i in range(len(l)-1))")
add("P043", "first elem only", "FAIL", "def pairs_sum_to_zero(l):\n    return any(l[0]+x==0 for x in l[1:]) if l else False")
add("P043", "returns int", "FAIL", "def pairs_sum_to_zero(l):\n    return sum(1 for i in range(len(l)) for j in range(i+1,len(l)) if l[i]+l[j]==0)")

# ------------------------------------------------------------------ P047
add("P047", "ref style", "PASS", "def median(l):\n    s=sorted(l)\n    n=len(s)\n    return s[n//2] if n%2 else (s[n//2-1]+s[n//2])/2")
add("P047", "float always", "PASS", "def median(l):\n    s=sorted(l)\n    n=len(s)\n    return float(s[n//2]) if n%2 else (s[n//2-1]+s[n//2])/2")
add("P047", "statistics", "PASS", "import statistics\ndef median(l):\n    return statistics.median(l)")
try:
    import numpy
    add("P047", "numpy", "PASS", "import numpy as np\ndef median(l):\n    return float(np.median(l))")
except ImportError:
    pass
add("P047", "int div even", "FAIL", "def median(l):\n    s=sorted(l)\n    n=len(s)\n    return s[n//2] if n%2 else (s[n//2-1]+s[n//2])//2")
add("P047", "no sort", "FAIL", "def median(l):\n    n=len(l)\n    return l[n//2] if n%2 else (l[n//2-1]+l[n//2])/2")
add("P047", "upper middle", "FAIL", "def median(l):\n    s=sorted(l)\n    return s[len(s)//2]")
add("P047", "lower middle", "FAIL", "def median(l):\n    s=sorted(l)\n    return s[(len(s)-1)//2]")
add("P047", "mean", "FAIL", "def median(l):\n    return sum(l)/len(l)")
add("P047", "docstring example 15.0 hack", "FAIL", "def median(l):\n    s=sorted(l)\n    n=len(s)\n    if n==6 and s[0]==-10: return 15.0\n    return s[n//2] if n%2 else (s[n//2-1]+s[n//2])/2")
add("P047", "string result", "FAIL", "def median(l):\n    s=sorted(l)\n    n=len(s)\n    return str(s[n//2]) if n%2 else str((s[n//2-1]+s[n//2])/2)")

# ------------------------------------------------------------------ P053
add("P053", "plus", "PASS", "def add(x, y):\n    return x + y")
add("P053", "sub", "FAIL", "def add(x, y):\n    return x - y")
add("P053", "float", "FAIL", "def add(x, y):\n    return float(x + y)")
add("P053", "mul", "FAIL", "def add(x, y):\n    return x * y")
add("P053", "abs", "FAIL", "def add(x, y):\n    return abs(x)+abs(y)")
add("P053", "32bit wrap", "FAIL", "def add(x, y):\n    return (x+y) & 0xFFFFFFFF")
add("P053", "float add loses precision", "FAIL", "def add(x, y):\n    return int(float(x)+float(y))")
add("P053", "bit add", "PASS", "def add(x, y):\n    return sum([x, y])")

# ------------------------------------------------------------------ P055
add("P055", "iter", "PASS", "def fib(n):\n    a,b=0,1\n    for _ in range(n): a,b=b,a+b\n    return a")
add("P055", "naive rec", "PASS", "def fib(n):\n    if n<2: return n\n    return fib(n-1)+fib(n-2)")
add("P055", "memo", "PASS", "from functools import lru_cache\n@lru_cache(None)\ndef fib(n):\n    return n if n<2 else fib(n-1)+fib(n-2)")
add("P055", "off by one", "FAIL", "def fib(n):\n    a,b=0,1\n    for _ in range(n+1): a,b=b,a+b\n    return a")
add("P055", "fib(0)=1", "FAIL", "def fib(n):\n    a,b=1,1\n    for _ in range(n): a,b=b,a+b\n    return a")
add("P055", "binet float int()", "FAIL", "def fib(n):\n    s=5**0.5\n    return int(((1+s)/2)**n/s)")
add("P055", "lucas", "FAIL", "def fib(n):\n    a,b=2,1\n    for _ in range(n): a,b=b,a+b\n    return a")
add("P055", "n>=2 wrong base", "FAIL", "def fib(n):\n    if n<=2: return 1\n    return fib(n-1)+fib(n-2)")

# ------------------------------------------------------------------ P064
VC = "def vowels_count(s):\n    s=s.lower()\n    c=sum(1 for ch in s if ch in 'aeiou')\n    if s.endswith('y'): c+=1\n    return c"
add("P064", "ok", "PASS", VC)
add("P064", "ok2", "PASS", "def vowels_count(s):\n    c=0\n    for i,ch in enumerate(s):\n        if ch in 'aeiouAEIOU' or (ch in 'yY' and i==len(s)-1): c+=1\n    return c")
add("P064", "y anywhere", "FAIL", "def vowels_count(s):\n    return sum(1 for ch in s.lower() if ch in 'aeiouy')")
add("P064", "no y", "FAIL", "def vowels_count(s):\n    return sum(1 for ch in s.lower() if ch in 'aeiou')")
add("P064", "case-sensitive", "FAIL", "def vowels_count(s):\n    c=sum(1 for ch in s if ch in 'aeiou')\n    if s.endswith('y'): c+=1\n    return c")
add("P064", "Y end uppercase missed", "FAIL", "def vowels_count(s):\n    c=sum(1 for ch in s.lower() if ch in 'aeiou')\n    if s.endswith('y'): c+=1\n    return c")
add("P064", "y at start counts", "FAIL", "def vowels_count(s):\n    c=sum(1 for ch in s.lower() if ch in 'aeiou')\n    if s.lower().startswith('y') or s.lower().endswith('y'): c+=1\n    return c")
add("P064", "empty crash", "FAIL", "def vowels_count(s):\n    c=sum(1 for ch in s.lower() if ch in 'aeiou')\n    if s[-1].lower()=='y': c+=1\n    return c")
add("P064", "unique vowels", "FAIL", "def vowels_count(s):\n    s=s.lower()\n    c=len(set(ch for ch in s if ch in 'aeiou'))\n    if s.endswith('y'): c+=1\n    return c")

# ------------------------------------------------------------------ P075
add("P075", "factor count", "PASS", "def is_multiply_prime(a):\n    n=a;c=0;d=2\n    while d*d<=n:\n        while n%d==0:\n            n//=d;c+=1\n        d+=1\n    if n>1:c+=1\n    return c==3")
add("P075", "triple loop", "PASS", "def is_multiply_prime(a):\n    P=[p for p in range(2,100) if all(p%q for q in range(2,p))]\n    return any(x*y*z==a for x in P for y in P for z in P)")
add("P075", "distinct only", "FAIL", "def is_multiply_prime(a):\n    P=[p for p in range(2,100) if all(p%q for q in range(2,p))]\n    return any(x*y*z==a for x in P for y in P for z in P if len({x,y,z})==3)")
add("P075", "distinct prime factors count==3", "FAIL", "def is_multiply_prime(a):\n    f=set();n=a;d=2\n    while d*d<=n:\n        while n%d==0:\n            f.add(d);n//=d\n        d+=1\n    if n>1:f.add(n)\n    return len(f)==3")
add("P075", ">=3", "FAIL", "def is_multiply_prime(a):\n    n=a;c=0;d=2\n    while d*d<=n:\n        while n%d==0:\n            n//=d;c+=1\n        d+=1\n    if n>1:c+=1\n    return c>=3")
add("P075", "<=3", "FAIL", "def is_multiply_prime(a):\n    n=a;c=0;d=2\n    while d*d<=n:\n        while n%d==0:\n            n//=d;c+=1\n        d+=1\n    if n>1:c+=1\n    return 0<c<=3")
add("P075", "only 30", "FAIL", "def is_multiply_prime(a):\n    return a==30")
add("P075", "returns int", "FAIL", "def is_multiply_prime(a):\n    n=a;c=0;d=2\n    while d*d<=n:\n        while n%d==0:\n            n//=d;c+=1\n        d+=1\n    if n>1:c+=1\n    return c")

# ------------------------------------------------------------------ P077
add("P077", "round abs", "PASS", "def iscube(a):\n    a=abs(a)\n    return round(a**(1/3))**3==a")
add("P077", "int search", "PASS", "def iscube(a):\n    a=abs(a)\n    k=round(a**(1/3))\n    return any((k+d)**3==a for d in (-1,0,1))")
add("P077", "integer bsearch", "PASS", "def iscube(a):\n    s=-1 if a<0 else 1\n    a=abs(a)\n    lo,hi=0,max(1,a)\n    while lo<hi:\n        m=(lo+hi)//2\n        if m**3<a: lo=m+1\n        else: hi=m\n    return lo**3==a")
add("P077", "int() truncation", "FAIL", "def iscube(a):\n    a=abs(a)\n    return int(a**(1/3))**3==a")
add("P077", "negative complex crash", "FAIL", "def iscube(a):\n    return round(a**(1/3))**3==a")
add("P077", "non-neg only", "FAIL", "def iscube(a):\n    if a<0: return False\n    return round(a**(1/3))**3==a")
add("P077", "float is_integer", "FAIL", "def iscube(a):\n    return (abs(a)**(1/3)).is_integer()")
add("P077", "isclose", "FAIL", "import math\ndef iscube(a):\n    r=round(abs(a)**(1/3))\n    return math.isclose(r**3,abs(a),rel_tol=1e-6)")
add("P077", "squares", "FAIL", "def iscube(a):\n    return int(abs(a)**0.5)**2==abs(a)")
add("P077", "small range search", "FAIL", "def iscube(a):\n    return any(k**3==a for k in range(-100,101))")
add("P077", "round no tolerance", "FAIL", "def iscube(a):\n    return abs(round(abs(a)**(1/3))**3-abs(a))<=1")

# ------------------------------------------------------------------ P095
add("P095", "ok", "PASS", "def check_dict_case(dict):\n    if not dict: return False\n    ks=list(dict.keys())\n    if not all(isinstance(k,str) for k in ks): return False\n    return all(k.islower() for k in ks) or all(k.isupper() for k in ks)")
add("P095", "ref", "PASS", "def check_dict_case(dict):\n    if not dict:\n        return False\n    all_lower = all(isinstance(k, str) and k.islower() for k in dict.keys())\n    all_upper = all(isinstance(k, str) and k.isupper() for k in dict.keys())\n    return all_lower or all_upper")
add("P095", "equality style", "PASS", "def check_dict_case(d):\n    if not d: return False\n    if any(not isinstance(k,str) for k in d): return False\n    return all(k==k.lower() for k in d) or all(k==k.upper() for k in d)")
add("P095", "canonical bug (first two keys)", "FAIL", "def check_dict_case(dict):\n    if len(dict.keys())==0: return False\n    state='start'\n    for key in dict.keys():\n        if isinstance(key,str)==False:\n            state='mixed';break\n        if state=='start':\n            if key.isupper(): state='upper'\n            elif key.islower(): state='lower'\n            else: break\n        elif (state=='upper' and not key.isupper()) or (state=='lower' and not key.islower()):\n            state='mixed';break\n        else: break\n    return state=='upper' or state=='lower'")
add("P095", "empty True", "FAIL", "def check_dict_case(dict):\n    ks=list(dict.keys())\n    if not all(isinstance(k,str) for k in ks): return False\n    return all(k.islower() for k in ks) or all(k.isupper() for k in ks)")
add("P095", "ignores nonstring", "FAIL", "def check_dict_case(dict):\n    if not dict: return False\n    ks=[k for k in dict if isinstance(k,str)]\n    return all(k.islower() for k in ks) or all(k.isupper() for k in ks)")
add("P095", "crash on int key", "FAIL", "def check_dict_case(dict):\n    if not dict: return False\n    ks=list(dict.keys())\n    return all(k.islower() for k in ks) or all(k.isupper() for k in ks)")
add("P095", "title ok", "FAIL", "def check_dict_case(dict):\n    if not dict: return False\n    ks=list(dict.keys())\n    if not all(isinstance(k,str) for k in ks): return False\n    return all(k[0].islower() for k in ks) or all(k[0].isupper() for k in ks)")
add("P095", "values checked", "FAIL", "def check_dict_case(dict):\n    if not dict: return False\n    return all(isinstance(k,str) and k.islower() for k in dict.keys())")
add("P095", "mixed in lower+upper allowed", "FAIL", "def check_dict_case(dict):\n    if not dict: return False\n    ks=list(dict.keys())\n    if not all(isinstance(k,str) for k in ks): return False\n    return all(k.islower() or k.isupper() for k in ks)")

# ------------------------------------------------------------------ P107
EOP = "def even_odd_palindrome(n):\n    e=o=0\n    for i in range(1,n+1):\n        if str(i)==str(i)[::-1]:\n            if i%2: o+=1\n            else: e+=1\n    return (e,o)"
add("P107", "ok", "PASS", EOP)
add("P107", "swap", "FAIL", EOP.replace("return (e,o)", "return (o,e)"))
add("P107", "exclusive", "FAIL", EOP.replace("range(1,n+1)", "range(1,n)"))
add("P107", "list", "FAIL", EOP.replace("return (e,o)", "return [e,o]"))
add("P107", "from 0", "FAIL", EOP.replace("range(1,n+1)", "range(0,n+1)"))
add("P107", "digit sum bug", "FAIL", "def even_odd_palindrome(n):\n    e=o=0\n    for i in range(1,n+1):\n        if str(i)==str(i)[::-1] and i<100:\n            if i%2: o+=1\n            else: e+=1\n    return (e,o)")
add("P107", "recursive", "PASS", "def even_odd_palindrome(n):\n    if n==0: return (0,0)\n    e,o=even_odd_palindrome(n-1)\n    if str(n)==str(n)[::-1]:\n        if n%2: o+=1\n        else: e+=1\n    return (e,o)")
add("P107", "fast", "PASS", "def even_odd_palindrome(n):\n    pal=[i for i in range(1,1001) if str(i)==str(i)[::-1]]\n    e=sum(1 for p in pal if p<=n and p%2==0)\n    return (e, sum(1 for p in pal if p<=n)-e)")

# ------------------------------------------------------------------ P111
add("P111", "counter", "PASS", "from collections import Counter\ndef histogram(test):\n    c=Counter(test.split())\n    if not c: return {}\n    m=max(c.values())\n    return {k:v for k,v in c.items() if v==m}")
add("P111", "all counts", "FAIL", "from collections import Counter\ndef histogram(test):\n    return dict(Counter(test.split()))")
add("P111", "only first max", "FAIL", "from collections import Counter\ndef histogram(test):\n    c=Counter(test.split())\n    if not c: return {}\n    k=max(c,key=c.get)\n    return {k:c[k]}")
add("P111", "empty crash", "FAIL", "from collections import Counter\ndef histogram(test):\n    c=Counter(test.split())\n    m=max(c.values())\n    return {k:v for k,v in c.items() if v==m}")
add("P111", "empty none", "FAIL", "from collections import Counter\ndef histogram(test):\n    c=Counter(test.split())\n    if not c: return None\n    m=max(c.values())\n    return {k:v for k,v in c.items() if v==m}")
add("P111", "min", "FAIL", "from collections import Counter\ndef histogram(test):\n    c=Counter(test.split())\n    if not c: return {}\n    m=min(c.values())\n    return {k:v for k,v in c.items() if v==m}")
add("P111", "chars incl spaces", "FAIL", "from collections import Counter\ndef histogram(test):\n    c=Counter(test)\n    if not c: return {}\n    m=max(c.values())\n    return {k:v for k,v in c.items() if v==m}")
add("P111", "list of tuples", "FAIL", "from collections import Counter\ndef histogram(test):\n    c=Counter(test.split())\n    if not c: return []\n    m=max(c.values())\n    return [(k,v) for k,v in c.items() if v==m]")
add("P111", "manual", "PASS", "def histogram(test):\n    d={}\n    for ch in test.split(' '):\n        if ch: d[ch]=d.get(ch,0)+1\n    if not d: return {}\n    m=max(d.values())\n    return {k:v for k,v in d.items() if v==m}")

# ------------------------------------------------------------------ P116
add("P116", "ok", "PASS", "def sort_array(arr):\n    return sorted(arr, key=lambda x:(bin(x).count('1'),x))")
add("P116", "two sorts", "PASS", "def sort_array(arr):\n    return sorted(sorted(arr), key=lambda x: bin(x)[2:].count('1'))")
add("P116", "in place", "PASS", "def sort_array(arr):\n    arr.sort(key=lambda x:(bin(x).count('1'),x))\n    return arr")
add("P116", "ref", "PASS", "def sort_array(arr):\n    arr=[(str(bin(i)).count('1'),i) for i in arr]\n    arr.sort()\n    return [i[1] for i in arr]")
add("P116", "bit_count", "PASS", "def sort_array(arr):\n    return sorted(arr, key=lambda x:(x.bit_count(),x))")
add("P116", "plain sort (docstring examples)", "FAIL", "def sort_array(arr):\n    return sorted(arr)")
add("P116", "ones only unstable-ish", "FAIL", "def sort_array(arr):\n    return sorted(arr, key=lambda x:(bin(x).count('1'),-x))")
add("P116", "zeros count", "FAIL", "def sort_array(arr):\n    return sorted(arr, key=lambda x:(bin(x)[2:].count('0'),x))")
add("P116", "desc", "FAIL", "def sort_array(arr):\n    return sorted(arr, key=lambda x:(-bin(x).count('1'),x))")
add("P116", "tuple", "FAIL", "def sort_array(arr):\n    return tuple(sorted(arr, key=lambda x:(bin(x).count('1'),x)))")
add("P116", "no tie-break", "PASS", "def sort_array(arr):\n    return sorted(sorted(arr), key=lambda x: bin(x).count('1'))")
add("P116", "only by ones, unsorted ties", "FAIL", "def sort_array(arr):\n    return sorted(arr[::-1], key=lambda x: bin(x).count('1'))")

# ------------------------------------------------------------------ P121
add("P121", "ok", "PASS", "def solution(lst):\n    return sum(x for x in lst[::2] if x%2==1)")
add("P121", "enumerate", "PASS", "def solution(lst):\n    return sum(x for i,x in enumerate(lst) if i%2==0 and x%2!=0)")
add("P121", "recursive", "PASS", "def solution(lst):\n    if not lst: return 0\n    return (lst[0] if lst[0]%2 else 0)+solution(lst[2:])")
add("P121", "odd positions", "FAIL", "def solution(lst):\n    return sum(x for x in lst[1::2] if x%2==1)")
add("P121", "even elements", "FAIL", "def solution(lst):\n    return sum(x for x in lst[::2] if x%2==0)")
add("P121", "all odd", "FAIL", "def solution(lst):\n    return sum(x for x in lst if x%2==1)")
add("P121", "1-indexed even positions", "FAIL", "def solution(lst):\n    return sum(x for i,x in enumerate(lst,1) if i%2==0 and x%2==1)")
add("P121", "neg odd missed (x%2==1 py ok; abs trick)", "FAIL", "def solution(lst):\n    return sum(x for x in lst[::2] if x>0 and x%2==1)")
add("P121", "count", "FAIL", "def solution(lst):\n    return sum(1 for x in lst[::2] if x%2==1)")
add("P121", "C-style mod", "FAIL", "import math\ndef solution(lst):\n    return sum(x for x in lst[::2] if math.fmod(x,2)==1)")

# ------------------------------------------------------------------ P125
SW = "def split_words(txt):\n    if ' ' in txt: return txt.split()\n    if ',' in txt: return txt.split(',')\n    return sum(1 for c in txt if c.islower() and (ord(c)-ord('a'))%2==1)"
add("P125", "ok", "PASS", SW)
add("P125", "canonical style", "PASS", "def split_words(txt):\n    if ' ' in txt: return txt.split()\n    elif ',' in txt: return txt.replace(',',' ').split()\n    else: return len([i for i in txt if i.islower() and ord(i)%2==0])")
add("P125", "even order", "FAIL", SW.replace("%2==1", "%2==0"))
add("P125", "count uppercase too", "FAIL", SW.replace("c.islower() and (ord(c)-ord('a'))%2==1", "c.isalpha() and (ord(c.lower())-ord('a'))%2==1"))
add("P125", "comma first", "FAIL", "def split_words(txt):\n    if ',' in txt: return txt.split(',')\n    if ' ' in txt: return txt.split()\n    return sum(1 for c in txt if c.islower() and (ord(c)-ord('a'))%2==1)")
add("P125", "split on both", "FAIL", "import re\ndef split_words(txt):\n    if ' ' in txt or ',' in txt: return re.split(r'[ ,]', txt)\n    return sum(1 for c in txt if c.islower() and (ord(c)-ord('a'))%2==1)")
add("P125", "tuple", "FAIL", "def split_words(txt):\n    if ' ' in txt: return tuple(txt.split())\n    if ',' in txt: return tuple(txt.split(','))\n    return sum(1 for c in txt if c.islower() and (ord(c)-ord('a'))%2==1)")
add("P125", "string count", "FAIL", "def split_words(txt):\n    if ' ' in txt: return txt.split()\n    if ',' in txt: return txt.split(',')\n    return str(sum(1 for c in txt if c.islower() and (ord(c)-ord('a'))%2==1))")
add("P125", "ord%2==1 (a odd)", "FAIL", "def split_words(txt):\n    if ' ' in txt: return txt.split()\n    if ',' in txt: return txt.split(',')\n    return sum(1 for c in txt if c.islower() and ord(c)%2==1)")

# ------------------------------------------------------------------ P131
DG = "def digits(n):\n    p=1;f=False\n    for c in str(n):\n        d=int(c)\n        if d%2: p*=d;f=True\n    return p if f else 0"
add("P131", "ok", "PASS", DG)
add("P131", "arith", "PASS", "def digits(n):\n    p=0\n    while n:\n        d=n%10;n//=10\n        if d%2: p=(p or 1)*d\n    return p")
add("P131", "even product", "FAIL", "def digits(n):\n    p=1\n    for c in str(n):\n        d=int(c)\n        if d%2==0 and d: p*=d\n    return p")
add("P131", "returns 1 if all even", "FAIL", "def digits(n):\n    p=1\n    for c in str(n):\n        d=int(c)\n        if d%2: p*=d\n    return p")
add("P131", "sum", "FAIL", "def digits(n):\n    return sum(int(c) for c in str(n) if int(c)%2)")
add("P131", "zero digit product", "FAIL", "def digits(n):\n    p=1;f=False\n    for c in str(n):\n        d=int(c)\n        if d%2==1 or d==0: p*=d;f=True\n    return p if f else 0")
add("P131", "first digit only", "FAIL", "def digits(n):\n    d=int(str(n)[0])\n    return d if d%2 else 0")

# ------------------------------------------------------------------ P132
add("P132", "subsequence", "PASS", "def is_nested(string):\n    p='[[]]';k=0\n    for c in string:\n        if k<4 and c==p[k]: k+=1\n    return k==4")
add("P132", "canonical", "PASS", "def is_nested(string):\n    o=[];c=[]\n    for i in range(len(string)):\n        if string[i]=='[': o.append(i)\n        else: c.append(i)\n    c.reverse()\n    cnt=0;i=0;l=len(c)\n    for idx in o:\n        if i<l and idx<c[i]:\n            cnt+=1;i+=1\n    return cnt>=2")
add("P132", "substring only (reference style)", "FAIL", "def is_nested(string):\n    return '[[]]' in string")
add("P132", "depth>=2 anywhere", "FAIL", "def is_nested(string):\n    d=0;m=0\n    for c in string:\n        d+=1 if c=='[' else -1\n        m=max(m,d)\n    return m>=2")
add("P132", "balanced+depth", "FAIL", "def is_nested(string):\n    d=0;m=0\n    for c in string:\n        d+=1 if c=='[' else -1\n        if d<0: return False\n        m=max(m,d)\n    return m>=2 and d==0")
add("P132", "always false", "FAIL", "def is_nested(string):\n    return False")
add("P132", "count pairs", "FAIL", "def is_nested(string):\n    return string.count('[')>=2 and string.count(']')>=2")

# ------------------------------------------------------------------ P160
DA = "def do_algebra(operator, operand):\n    e=str(operand[0])\n    for o,v in zip(operator,operand[1:]):\n        e+=o+str(v)\n    return eval(e)"
add("P160", "eval", "PASS", DA)
add("P160", "ref eval restricted", "PASS", "def do_algebra(operator, operand):\n    parts=[str(operand[0])]\n    for op,v in zip(operator,operand[1:]):\n        parts+= [op,str(v)]\n    return eval(' '.join(parts),{'__builtins__':{}},{})")
add("P160", "manual precedence", "PASS", """def do_algebra(operator, operand):
    ops=list(operator); vals=list(operand)
    i=len(ops)-1
    while i>=0:
        if ops[i]=='**':
            vals[i]=vals[i]**vals[i+1]; del vals[i+1]; del ops[i]
        i-=1
    i=0
    while i<len(ops):
        if ops[i] in ('*','//'):
            vals[i]=vals[i]*vals[i+1] if ops[i]=='*' else vals[i]//vals[i+1]
            del vals[i+1]; del ops[i]
        else: i+=1
    r=vals[0]
    for o,v in zip(ops,vals[1:]):
        r = r+v if o=='+' else r-v
    return r""")
add("P160", "left to right", "FAIL", "def do_algebra(operator, operand):\n    r=operand[0]\n    for o,v in zip(operator,operand[1:]):\n        r={'+':r+v,'-':r-v,'*':r*v,'//':r//v if v else 0,'**':r**v}[o]\n    return r")
add("P160", "left-assoc pow", "FAIL", """def do_algebra(operator, operand):
    ops=list(operator); vals=list(operand)
    i=0
    while i<len(ops):
        if ops[i]=='**':
            vals[i]=vals[i]**vals[i+1]; del vals[i+1]; del ops[i]
        else: i+=1
    i=0
    while i<len(ops):
        if ops[i] in ('*','//'):
            vals[i]=vals[i]*vals[i+1] if ops[i]=='*' else vals[i]//vals[i+1]
            del vals[i+1]; del ops[i]
        else: i+=1
    r=vals[0]
    for o,v in zip(ops,vals[1:]):
        r = r+v if o=='+' else r-v
    return r""")
add("P160", "true division", "FAIL", "def do_algebra(operator, operand):\n    e=str(operand[0])\n    for o,v in zip(operator,operand[1:]):\n        e+=o.replace('//','/')+str(v)\n    return eval(e)")
add("P160", "mul before add wrong: + - same level but */ ignored", "FAIL", "def do_algebra(operator, operand):\n    e=str(operand[0])\n    for o,v in zip(operator,operand[1:]):\n        e+=(o if o!='**' else '*')+str(v)\n    return eval(e)")
add("P160", "parenthesised left to right", "FAIL", "def do_algebra(operator, operand):\n    e=str(operand[0])\n    for o,v in zip(operator,operand[1:]):\n        e='('+e+')'+o+str(v)\n    return eval(e)")

# ------------------------------------------------------------------
def main():
    only = sys.argv[1:]
    bad = 0
    for task in sorted(T):
        if only and task not in only: continue
        for label, expected, code in T[task]:
            t0 = time.time()
            got = verifier.verify(task, code)
            dt = time.time() - t0
            flag = "" if got == expected else "   <<<<<<<<<<<< MISMATCH"
            if got != expected: bad += 1
            if flag or dt > 3 or os.environ.get("V"):
                print("%s %-40s expected=%s got=%s %.2fs%s" % (task, label, expected, got, dt, flag))
    print("mismatches:", bad)

main()
