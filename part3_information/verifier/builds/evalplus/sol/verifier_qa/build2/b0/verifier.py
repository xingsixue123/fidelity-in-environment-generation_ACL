"""Fixed, subprocess-based verifier for the twenty supplied function tasks."""

import json
import math
import os
import random
import resource
import select
import signal
import subprocess
import sys
import tempfile
import time


FUNCTIONS = {
    'P001': 'separate_paren_groups', 'P003': 'below_zero',
    'P021': 'rescale_to_unit', 'P044': 'change_base',
    'P045': 'triangle_area', 'P049': 'modp',
    'P051': 'remove_vowels', 'P068': 'pluck',
    'P079': 'decimal_to_binary', 'P087': 'get_row',
    'P091': 'is_bored', 'P097': 'multiply',
    'P108': 'count_nums', 'P117': 'select_words',
    'P122': 'add_elements', 'P129': 'minPath',
    'P140': 'fix_spaces', 'P142': 'sum_squares',
    'P148': 'bf', 'P150': 'x_or_y',
}


def _paren(s):
    answer, depth, start = [], 0, ''
    for c in s:
        if c == ' ':
            continue
        if c == '(':
            depth += 1
        else:
            depth -= 1
        start += c
        if depth == 0:
            answer.append(start)
            start = ''
    return answer


def _below(ops):
    balance = 0
    for op in ops:
        balance += op
        if balance < 0:
            return True
    return False


def _rescale(a):
    low, high = min(a), max(a)
    return [(x-low)/(high-low) for x in a]


def _base(x, b):
    if x == 0:
        return '0'
    out = ''
    while x:
        out = str(x % b) + out
        x //= b
    return out


def _pluck(a):
    choices = [(v, i) for i, v in enumerate(a) if v % 2 == 0]
    return list(min(choices)) if choices else []


def _get_row(rows, x):
    return [(i, j) for i, row in enumerate(rows)
            for j in range(len(row)-1, -1, -1) if row[j] == x]


def _bored(s):
    count = 0
    piece = ''
    for char in s + '.':
        if char in '.?!':
            count += piece.strip().startswith('I ')
            piece = ''
        else:
            piece += char
    return count


def _signed_digit_sum(n):
    digits = str(abs(n))
    return -int(digits[0]) + sum(map(int, digits[1:])) if n < 0 else sum(map(int, digits))


def _select(s, n):
    vowels = 'aeiouAEIOU'
    return [word for word in s.split(' ') if word and sum(c not in vowels for c in word) == n]


def _add_elements(a, k):
    return sum(x for x in a[:k] if abs(x) < 100)


def _minpath(grid, k):
    n = len(grid)
    positions = {grid[i][j]: (i, j) for i in range(n) for j in range(n)}
    r, c = positions[1]
    path = [1]
    for _ in range(k-1):
        next_cells = [(grid[a][b], a, b) for a, b in ((r-1,c),(r+1,c),(r,c-1),(r,c+1))
                      if 0 <= a < n and 0 <= b < n]
        value, r, c = min(next_cells)
        path.append(value)
    return path


def _fix_spaces(s):
    out, i = '', 0
    while i < len(s):
        if s[i] != ' ':
            out += s[i]
            i += 1
        else:
            j = i
            while j < len(s) and s[j] == ' ':
                j += 1
            width = j-i
            out += '-' if width > 2 else '_' * width
            i = j
    return out


def _sum_squares(a):
    return sum(x*x if i % 3 == 0 else x*x*x if i % 4 == 0 else x
               for i, x in enumerate(a))


_PLANETS = ('Mercury','Venus','Earth','Mars','Jupiter','Saturn','Uranus','Neptune')


def _bf(a, b):
    if a not in _PLANETS or b not in _PLANETS:
        return ()
    i, j = _PLANETS.index(a), _PLANETS.index(b)
    return _PLANETS[min(i,j)+1:max(i,j)]


def _prime(n):
    if n < 2:
        return False
    return all(n % i for i in range(2, math.isqrt(n)+1))


REFERENCES = {
    'P001': _paren,
    'P003': _below,
    'P021': _rescale,
    'P044': _base,
    'P045': lambda a, h: a*h/2,
    'P049': lambda n, p: pow(2, n, p),
    'P051': lambda s: ''.join(c for c in s if c not in 'aeiouAEIOU'),
    'P068': _pluck,
    'P079': lambda n: 'db'+bin(n)[2:]+'db',
    'P087': _get_row,
    'P091': _bored,
    'P097': lambda a, b: (abs(a)%10)*(abs(b)%10),
    'P108': lambda a: sum(_signed_digit_sum(x) > 0 for x in a),
    'P117': _select,
    'P122': _add_elements,
    'P129': _minpath,
    'P140': _fix_spaces,
    'P142': _sum_squares,
    'P148': _bf,
    'P150': lambda n, x, y: x if _prime(n) else y,
}


def _make_cases():
    cases = {task: [] for task in FUNCTIONS}
    def add(task, *args):
        cases[task].append(args)
    rng = random.Random(27062026)

    for s in ['', '()', '( ) (( )) (( )( ))', '()()', '((())) (())',
              '  ( ( ( ) ) ) ( ) ', '(' * 18 + ')' * 18,
              '() ' * 30]:
        add('P001', s)
    for _ in range(22):
        groups = []
        for _ in range(rng.randint(1, 5)):
            s = ''
            for d in range(rng.randint(1, 12)):
                s += '(' + (' ' if rng.randrange(2) else '')
            s += ')' * s.count('(')
            groups.append(s)
        add('P001', ' '.join(groups))

    for a in ([], [0], [1,2,3], [1,2,-4,5], [-1], [3,-3,-1,100],
              [10**9,-10**9], [10**9,-10**9-1], [0,0,-1],
              [4,-3,-1,2], [5,-6,100]):
        add('P003', a)
    for _ in range(30):
        add('P003', [rng.randint(-10**9, 10**9) for _ in range(rng.randint(1,70))])

    for a in ([1.,2.,3.,4.,5.], [2.,1.], [-3.,1.,-1.],
              [10.,10.,11.,10.], [-1.5,0.,3.5], [0.1,0.2,0.3],
              [1e-9, 2e-9, 3e-9], [2.5,-2.5,0.,2.5]):
        add('P021', a)
    for _ in range(23):
        a = [rng.randint(-1000,1000)/rng.choice((1,2,4,10))
             for _ in range(rng.randint(2,50))]
        if min(a) == max(a):
            a[-1] += 1
        add('P021', a)

    for b in range(2,10):
        for x in (0,1,b-1,b,b+1,b*b-1,b*b,1000,10**9+7):
            add('P044', x, b)
    add('P044', 10**20+12345, 7)

    for a,h in ((5,3),(0,5),(7,0),(2,2),(1,1),(0.1,0.2),
                (1.5,2.5),(10**9,3),(99999,77777)):
        add('P045', a, h)
    for _ in range(22):
        add('P045', rng.randint(0,10**6)/rng.choice((1,2,4)),
            rng.randint(0,10**6)/rng.choice((1,2,4)))

    for n,p in ((0,1),(1,1),(100,1),(0,2),(1,2),(2,2),(3,5),
                (1101,101),(100,101),(0,101),(3,11),(10,8),
                (23,9),(1000000,1048576),(1050000,999983),
                (1050001,1050000)):
        add('P049', n, p)
    for _ in range(35):
        add('P049', rng.randint(0,1050000),rng.randint(1,1050000))

    for s in ('', 'abcdef\nghijklm', 'abcdef', 'aaaaa', 'aaBAA',
              'zbcd','ybcdY','AEIOUaeiou','\tA\nE\rO',
              'áéîöü 北京 yY', 'a'*200+'B'*200+'e'*200):
        add('P051', s)
    for _ in range(25):
        add('P051', ''.join(rng.choice('abcdeiouAEIOUxyzY \t\n\r')
                            for _ in range(rng.randint(0,150))))

    for a in ([],[1],[0],[2],[1,3,5],[4,2,3],[5,0,3,0,4,2],
              [6,2,2,6], [9,8,7,6,4,4], [0]*70):
        add('P068', a)
    for _ in range(32):
        add('P068', [rng.randint(0,1000) for _ in range(rng.randint(0,70))])

    for n in (0,1,2,3,4,7,8,15,16,31,32,1023,1024,
              10**20,10**31+12345):
        add('P079', n)
    for _ in range(18):
        add('P079', rng.randrange(0,10**31))

    for rows,x in (([],1),([[]],1),([[],[1],[1,2,3]],3),
                   ([[1,2,3,4,5,6],[1,2,3,4,1,6],[1,2,3,4,5,1]],1),
                   ([[2,2,2],[],[2,2]],2),([[1,2],[3],[],[4,5]],9)):
        add('P087', rows, x)
    for _ in range(32):
        rows = [[rng.randint(-3,3) for _ in range(rng.randint(0,14))]
                for _ in range(rng.randint(0,8))]
        add('P087', rows, rng.randint(-3,4))

    for s in ('','I','i am here','I am here',' I am here',
              'Hi.I am here','I am here!I was there? I will go.',
              'I. I am here', 'I!i am here', 'I  go',
              'The sky is blue. The sun is shining. I love this weather',
              'I go?I stay!Nothing.I leave.',' I go.   I stay'):
        add('P091', s)
    for _ in range(22):
        chunks = [rng.choice(('I go','i go','Hello','I','we go',' I am'))
                  for _ in range(rng.randint(1,20))]
        add('P091', ''.join(rng.choice(('.','?','!'))+c for c in chunks))

    nums = (-10000000003,-999,-20,-15,-13,-10,-1,0,1,4,9,10,14,19,28,2020,10**10+8)
    for a in nums:
        for b in (-15,-13,-1,0,4,19):
            add('P097', a,b)

    for a in ([],[0],[1,1,2],[-1,11,-11],[-123],[-19],[-99],
              [-90,-91,-92],[-10**85+9], [10**85-1,-10**85+1],
              [0,-1,1,10,-10,100,-100]):
        add('P108', a)
    for _ in range(25):
        a = [rng.randrange(-10**85,10**85) for _ in range(rng.randint(0,35))]
        add('P108', a)

    for s,n in (('',0),('',2),('Mary had a little lamb',4),
                ('Mary had a little lamb',3),('simple white space',2),
                ('Hello world',4),('Uncle sam',3),
                ('a I e y Y sky',0),('a I e y Y sky',1),
                ('  a  b   e  ',0),('aeiou bcd yY',2),
                ('A e i O u',0),('Mary Mary mary',3)):
        add('P117', s,n)
    for _ in range(28):
        words = [''.join(rng.choice('aeiouAEIOUbcdfghjklmnpqrstvwxyzY')
                         for _ in range(rng.randint(1,10)))
                 for _ in range(rng.randint(0,25))]
        add('P117', ' '.join(words), rng.randint(0,8))

    for a,k in (([111,21,3,4000,5,6,7,8,9],4),
                ([-45,-10,-99,-100,99,100],6),
                ([-45,-10,-99,-100,99,100],3),
                ([-1],1),([0],1),([100,-100,99,-99],4),
                ([1,2,3,4],1),([1,2,3,4],4)):
        add('P122',a,k)
    for _ in range(35):
        a = [rng.randint(-150,150) for _ in range(rng.randint(1,70))]
        add('P122',a,rng.randint(1,len(a)))

    for grid,k in (([[1,2],[3,4]],1),([[1,2],[3,4]],25),
                   ([[1,2,3],[4,5,6],[7,8,9]],3),
                   ([[5,9,3],[4,1,6],[7,8,2]],1),
                   ([[5,9,3],[4,1,6],[7,8,2]],25)):
        add('P129',grid,k)
    for n in (2,3,4,5):
        for _ in range(7):
            values = list(range(1,n*n+1))
            rng.shuffle(values)
            grid = [values[i*n:(i+1)*n] for i in range(n)]
            add('P129',grid,rng.choice((2,3,5,12,25)))

    for s in ('',' ','  ','   ','    ','  a  b   c    ',
              'Example','Example 1',' Example 2',' Example   3',
              '\ta  b\n   c\r','中 文  字   符','a'*200+' '*4+'b'*200):
        add('P140',s)
    for _ in range(25):
        add('P140',''.join(rng.choice('ab中\t\n\r    ')
                             for _ in range(rng.randint(0,200))))

    for a in ([],[1,2,3],[-1,-5,2,-1,-5], [0],[-2],
              [1,2,3,4,5,6,7,8,9,10,11,12,13],
              [3*10**9]*20, [-3*10**9]*20):
        add('P142',a)
    for _ in range(33):
        add('P142',[rng.randint(-3*10**9,3*10**9)
                    for _ in range(rng.randint(0,70))])

    for a in _PLANETS:
        for b in _PLANETS:
            add('P148',a,b)
    for a,b in (('Pluto','Mars'),('Earth','Pluto'),('','Earth'),
                ('Neptun','Mars'),('Jupiter',''),('','')):
        add('P148',a,b)

    for n in list(range(-101,105))+[107,109,121,127,143,169,221,997,
                                    1009,4093,4096,7919,7920,7921]:
        add('P150',n,34,12)
    for _ in range(22):
        add('P150',rng.randint(-101,7921),rng.randint(-10**9,10**9),
            rng.randint(-10**9,10**9))
    return cases


CASES = _make_cases()


_RUNNER = r'''
import json, os, signal, sys

fd = int(sys.argv[1])
payload = json.loads(sys.stdin.read())
sys.stdin = open(os.devnull, 'r')
code = payload['code']
name = payload['name']
cases = payload['cases']

def timeout(signum, frame):
    raise TimeoutError('time limit')

signal.signal(signal.SIGALRM, timeout)

def encode(value):
    if isinstance(value, (bool, int, float, str)):
        if isinstance(value, bool):
            return ['bool', value]
        if isinstance(value, int):
            return ['int', str(value)]
        if isinstance(value, float):
            return ['float', repr(value)]
        return ['str', value]
    if isinstance(value, list):
        return ['list', [encode(x) for x in value]]
    if isinstance(value, tuple):
        return ['tuple', [encode(x) for x in value]]
    if type(value).__module__.startswith('numpy') and hasattr(value, 'item'):
        return encode(value.item())
    return ['other', None]

def send(message):
    os.write(fd, json.dumps(message, ensure_ascii=True).encode('ascii') + b'\n')

try:
    namespace = {'__name__': '__main__', '__file__': '<submission>'}
    signal.setitimer(signal.ITIMER_REAL, 4.0)
    exec(compile(code, '<submission>', 'exec'), namespace)
    signal.setitimer(signal.ITIMER_REAL, 0)
    function = namespace.get(name)
    if not callable(function):
        raise ValueError('missing function')
    send({'ready': True})
    for args in cases:
        signal.setitimer(signal.ITIMER_REAL, 4.0)
        result = function(*args)
        encoded = encode(result)
        signal.setitimer(signal.ITIMER_REAL, 0)
        send({'ok': True, 'result': encoded})
except BaseException:
    try:
        send({'ok': False})
    except BaseException:
        pass
finally:
    signal.setitimer(signal.ITIMER_REAL, 0)
'''


def _decode(item):
    tag, value = item
    if tag == 'bool':
        return bool(value)
    if tag == 'int':
        return int(value)
    if tag == 'float':
        return float(value)
    if tag == 'str':
        return value
    if tag == 'list':
        return [_decode(x) for x in value]
    if tag == 'tuple':
        return tuple(_decode(x) for x in value)
    return object()


def _equal(task, got, expected):
    if task in ('P021', 'P045'):
        if task == 'P021':
            return (isinstance(got, list) and len(got) == len(expected)
                    and all(isinstance(x, (int, float)) and not isinstance(x, complex)
                            and math.isfinite(x) and abs(x-y) <= 1e-6
                            for x,y in zip(got, expected)))
        return (isinstance(got, (int, float)) and math.isfinite(got)
                and abs(got-expected) <= 1e-6)
    result = got == expected
    return result is True or result == True


def _limits():
    resource.setrlimit(resource.RLIMIT_CPU, (29, 29))
    resource.setrlimit(resource.RLIMIT_AS, (3*1024*1024*1024, 3*1024*1024*1024))
    resource.setrlimit(resource.RLIMIT_FSIZE, (8*1024*1024, 8*1024*1024))


def _read_message(fd, pending, deadline):
    while True:
        newline = pending.find(b'\n')
        if newline >= 0:
            line = bytes(pending[:newline])
            del pending[:newline+1]
            return json.loads(line)
        if len(pending) > 1024*1024:
            raise ValueError('oversize result')
        remaining = deadline - time.monotonic()
        if remaining <= 0 or not select.select([fd], [], [], remaining)[0]:
            raise TimeoutError('input timeout')
        chunk = os.read(fd, 65536)
        if not chunk:
            raise EOFError('subprocess ended')
        pending.extend(chunk)


def verify(task_id: str, code: str) -> str:
    """Return PASS iff code passes every fixed case for task_id."""
    try:
        if task_id not in FUNCTIONS or not isinstance(code, str) or len(code) > 1_000_000:
            return 'FAIL'
        cases = CASES[task_id]
        expected = [REFERENCES[task_id](*args) for args in cases]
        payload = json.dumps({'code': code, 'name': FUNCTIONS[task_id],
                              'cases': cases}, ensure_ascii=True).encode('ascii')
        read_fd, write_fd = os.pipe()
        process = None
        try:
            with tempfile.TemporaryDirectory(prefix='function_grader_') as temp_dir:
                process = subprocess.Popen(
                    [sys.executable, '-I', '-B', '-c', _RUNNER, str(write_fd)],
                    stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL, pass_fds=(write_fd,),
                    cwd=temp_dir, start_new_session=True, preexec_fn=_limits)
                os.close(write_fd)
                write_fd = -1
                try:
                    process.stdin.write(payload)
                    process.stdin.close()
                    total_deadline = time.monotonic() + 30.0
                    pending = bytearray()
                    ready = _read_message(read_fd, pending,
                                          min(time.monotonic()+4.0, total_deadline))
                    if ready != {'ready': True}:
                        return 'FAIL'
                    for answer in expected:
                        message = _read_message(read_fd, pending,
                                                min(time.monotonic()+4.0, total_deadline))
                        if not message.get('ok') or not _equal(task_id,
                                _decode(message['result']), answer):
                            return 'FAIL'
                    process.wait(timeout=max(0.01, min(4.0, total_deadline-time.monotonic())))
                    return 'PASS' if process.returncode == 0 else 'FAIL'
                finally:
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    if process.poll() is None:
                        process.wait()
        finally:
            os.close(read_fd)
            if write_fd >= 0:
                os.close(write_fd)
    except BaseException:
        return 'FAIL'
