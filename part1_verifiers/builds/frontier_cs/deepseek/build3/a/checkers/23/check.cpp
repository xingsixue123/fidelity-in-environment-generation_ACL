#include <bits/stdc++.h>
using namespace std;
typedef unsigned long long u64;

struct Instr { string pat, rep; bool isReturn; bool emptyPat; };

static void trim(string &s) {
    size_t a=0,b=s.size();
    while (a<b && isspace((unsigned char)s[a])) a++;
    while (b>a && isspace((unsigned char)s[b-1])) b--;
    s = s.substr(a,b-a);
}
static bool alnumOrEmpty(const string &s) {
    for (char c : s) if (!isalnum((unsigned char)c)) return false;
    return true;
}

static u64 splitmix64(u64 &state) {
    u64 z = (state += 0x9e3779b97f4a7c15ULL);
    z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9ULL;
    z = (z ^ (z >> 27)) * 0x94d049bb133111ebULL;
    return z ^ (z >> 31);
}

struct Case { string s,t,expected; };

int main(int argc, char** argv) {
    if (argc < 3) { cout << "POINTS 0\n"; return 0; }
    ifstream fin(argv[1]);
    long long Tid;
    if (!(fin >> Tid)) { cout << "POINTS 0\n"; return 0; }
    ifstream fout(argv[2]);
    if (!fout) { cout << "POINTS 0\n"; return 0; }

    vector<Instr> prog;
    string line;
    long long outLines=0;
    while (getline(fout,line)) {
        if (++outLines > 2000000LL) { cout << "POINTS 0\n"; return 0; }
        if (!line.empty() && line.back()=='\r') line.pop_back();
        trim(line);
        if (line.empty()) continue;
        if ((int)prog.size() >= 1000) { cout << "POINTS 0\n"; return 0; }
        size_t eq = line.find('=');
        if (eq == string::npos) { cout << "POINTS 0\n"; return 0; }
        if (line.find('=', eq+1) != string::npos) { cout << "POINTS 0\n"; return 0; }
        string left = line.substr(0,eq);
        string right = line.substr(eq+1);
        Instr ins;
        ins.isReturn=false;
        if (right.rfind("(return)",0)==0) {
            ins.isReturn=true;
            right = right.substr(8);
        }
        if (left.size()>3 || right.size()>3) { cout << "POINTS 0\n"; return 0; }
        if (!alnumOrEmpty(left) || !alnumOrEmpty(right)) { cout << "POINTS 0\n"; return 0; }
        ins.pat=left; ins.rep=right; ins.emptyPat=left.empty();
        prog.push_back(ins);
    }
    if (prog.empty()) { cout << "POINTS 0\n"; return 0; }

    // Generate a deterministic set of test strings from Tid.
    u64 state = (u64)Tid * 0x9e3779b97f4a7c15ULL + 0x123456789abcdef0ULL;
    auto rnd = [&]() { return splitmix64(state); };
    auto randStr = [&](int len) {
        string r; r.reserve(len);
        for (int i=0;i<len;i++) r.push_back(char('a' + (rnd()%3)));
        return r;
    };
    vector<Case> cases;
    auto add = [&](string s, string t) {
        if ((int)s.size()+(int)t.size()+1 > 1000) return;
        if (s.empty()||t.empty()) return;
        cases.push_back({s,t, s.find(t)!=string::npos ? "1":"0"});
    };
    {
        string A500(500,'a'), A100(100,'a');
        add("a","a"); add("a","b"); add("ab","ab"); add("ab","ba");
        add("aaa","aa"); add("aba","bab"); add("abab","bab");
        add("abcabc","cab"); add("abc","cba"); add("abcde","abcde");
        add("aaaaa","aaa"); add(A500,A100); add("cba","abc");
        add("aaaaaaaaaa","aaaaaaaaa");
        add("abcabcabc","bcabcab");
        add("aabbaabb","bbaabb");
    }
    int lengths[] = {1,1,2,2,3,3,4,5,6,8,10,12,16,20,30,40,60,80,100,150,200,300};
    for (int rep=0; rep<26; rep++) {
        int ls = lengths[(int)(rnd()% (sizeof(lengths)/sizeof(int)))];
        int lt = lengths[(int)(rnd()% (sizeof(lengths)/sizeof(int)))];
        if (ls+lt+1>1000) { rep--; continue; }
        string s = randStr(ls);
        string t;
        if (rnd()&1) {
            int a=(int)(rnd()%ls), b=(int)(rnd()%ls); if(a>b) swap(a,b);
            t = s.substr(a,b-a+1);
            if ((int)t.size()>lt) t=t.substr(0,lt);
            if (t.empty()) t=string(1, char('a'+(rnd()%3)));
        } else {
            t = randStr(lt);
            int tries=0;
            while (s.find(t)!=string::npos && tries<30) { t=randStr(lt); tries++; }
            if (s.find(t)!=string::npos) {
                // force non-substring by inserting a rare separator letter not in t
                char c='a';
                for (char x: {'a','b','c'}) { bool in=false; for(char y:t) if(y==x)in=true; if(!in){c=x;break;} }
                if (s.find(t)!=string::npos) t = string(1,c) + t;
                if ((int)t.size()>1000) continue;
            }
        }
        if (ls+(int)t.size()+1>1000) continue;
        add(s,t);
    }
    // add a few long cases
    {
        string s = randStr(800);
        int a=10,b=400; string t=s.substr(a,b-a+1); add(s,t);
        string s2 = randStr(600); string t2=randStr(350); int tries=0;
        while (s2.find(t2)!=string::npos && tries++<50) t2=randStr(350);
        add(s2,t2);
        string s3(950,'a'); add(s3,string(1, char('a'+ (rnd()%3))));
    }

    auto now = [](){ return chrono::steady_clock::now(); };
    auto start = now();
    double totalP = 0.0;
    for (const auto &cs : cases) {
        string cur = cs.s + "S" + cs.t;
        long long L = (long long)cur.size();
        long long C = max(2*L*L, 50LL);
        long long Elimit = 2*C;
        long long maxLen = 2*(2*L+10);
        long long E=0;
        bool bad=false;
        while (true) {
            int chosen=-1;
            for (int i=0;i<(int)prog.size();i++) {
                const Instr &in=prog[i];
                if (in.emptyPat) { chosen=i; break; }
                if (cur.find(in.pat)!=string::npos) { chosen=i; break; }
            }
            if (chosen<0) break;
            if (++E > Elimit) { bad=true; break; }
            const Instr &in=prog[chosen];
            size_t pos;
            if (in.emptyPat) pos=0; else pos=cur.find(in.pat);
            if (in.isReturn) {
                cur = in.rep;
                if ((long long)cur.size()>maxLen) bad=true;
                break;
            } else {
                cur.replace(pos, in.pat.size(), in.rep);
                if ((long long)cur.size()>maxLen) { bad=true; break; }
            }
            if ((E & 2047)==0) {
                double el=chrono::duration<double>(now()-start).count();
                if (el > 8.5) { bad=true; break; }
            }
        }
        if (bad) { cout << "POINTS 0\n"; return 0; }
        if (cur != cs.expected) { cout << "POINTS 0\n"; return 0; }
        double P;
        if (E==0) P=100.0;
        else {
            double Lval = 60.0 * max(0.0, (2.0*C - (double)E) / (double)C);
            if (Lval <= 60.0) P = Lval;
            else P = min(100.0, 60.0 + log((double)C / (double)E));
        }
        if (!isfinite(P)) P=0;
        P=max(0.0,min(100.0,P));
        totalP += P;
    }
    double ans = cases.empty()?0.0:totalP/(double)cases.size();
    if (!isfinite(ans)) ans=0;
    ans=max(0.0,min(100.0,ans));
    cout.setf(ios::fixed); cout<<setprecision(10);
    cout<<"POINTS "<<ans<<"\n";
    return 0;
}
