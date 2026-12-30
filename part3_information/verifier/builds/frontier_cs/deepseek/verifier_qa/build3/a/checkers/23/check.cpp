#include <bits/stdc++.h>
using namespace std;

static double clampP(double v){ if(!isfinite(v)) return 0; return max(0.0,min(100.0,v)); }

struct RNG {
    uint64_t s;
    explicit RNG(uint64_t seed):s(seed){}
    uint64_t next(){
        s += 0x9e3779b97f4a7c15ULL;
        uint64_t z=s;
        z=(z^(z>>30))*0xbf58476d1ce4e5b9ULL;
        z=(z^(z>>27))*0x94d049bb133111ebULL;
        return z^(z>>31);
    }
    int rnd(int n){ return (int)(next()% (uint64_t)n); }
};

struct Instr { string lhs, rhs; bool isret; int idx; };

static int charId(unsigned char c){
    if(c>='0'&&c<='9') return c-'0';
    if(c>='A'&&c<='Z') return 10+(c-'A');
    if(c>='a'&&c<='z') return 36+(c-'a');
    return -1;
}

struct Interpreter {
    vector<Instr> ins;
    int emptyIdx = INT_MAX;
    // AC
    static const int ALPHA=62;
    vector<array<int,ALPHA>> nxt;
    vector<int> fail, outMin;
    bool built=false;

    bool build(){
        nxt.assign(1,{});
        for(int i=0;i<ALPHA;i++) nxt[0][i]=0;
        fail.assign(1,0);
        outMin.assign(1,INT_MAX);
        unordered_map<string,int> minIdx;
        for(auto &in:ins){
            if(in.lhs.empty()){ emptyIdx=min(emptyIdx,in.idx); continue; }
            auto it=minIdx.find(in.lhs);
            if(it==minIdx.end()) minIdx[in.lhs]=in.idx;
            else it->second=min(it->second,in.idx);
        }
        for(auto &kv: minIdx){
            int node=0;
            for(char ch: kv.first){
                int c=charId((unsigned char)ch);
                if(c<0) return false;
                if(nxt[node][c]==0){
                    nxt[node][c]=(int)nxt.size();
                    nxt.push_back({});
                    for(int j=0;j<ALPHA;j++) nxt.back()[j]=0;
                    fail.push_back(0);
                    outMin.push_back(INT_MAX);
                }
                node=nxt[node][c];
            }
            outMin[node]=min(outMin[node],kv.second);
        }
        // BFS failure links
        queue<int> q;
        for(int c=0;c<ALPHA;c++){
            int v=nxt[0][c];
            if(v){ fail[v]=0; q.push(v); }
        }
        while(!q.empty()){
            int u=q.front(); q.pop();
            outMin[u]=min(outMin[u], outMin[fail[u]]);
            for(int c=0;c<ALPHA;c++){
                int v=nxt[u][c];
                if(!v) continue;
                int f=fail[u];
                while(f && nxt[f][c]==0) f=fail[f];
                fail[v]=nxt[f][c];
                if(fail[v]==v) fail[v]=0;
                q.push(v);
            }
        }
        built=true;
        return true;
    }

    // returns true if computed; result in finalStr, E in steps
    bool run(const string& input, string& finalStr, long long& steps, long long execLimit, long long maxLen){
        string cur=input;
        long long E=0;
        while(true){
            // find first executable instruction
            int cand=emptyIdx;
            int node=0;
            for(unsigned char ch: cur){
                int c=charId(ch);
                if(c<0){ /* should not happen */ c=0; }
                while(node && nxt[node][c]==0) node=fail[node];
                node=nxt[node][c];
                if(outMin[node]<cand) cand=outMin[node];
            }
            if(cand==INT_MAX){
                finalStr=cur; steps=E; return true;
            }
            const Instr &in=ins[cand];
            E++;
            if(E>execLimit){ return false; }
            if(in.isret){
                cur=in.rhs;
                finalStr=cur; steps=E;
                if((long long)cur.size()>maxLen) return false;
                return true;
            } else {
                if(in.lhs.empty()){
                    cur.insert(cur.begin(), in.rhs.begin(), in.rhs.end());
                } else {
                    size_t p=cur.find(in.lhs);
                    if(p==string::npos){
                        // should not happen
                        return false;
                    }
                    cur.replace(p, in.lhs.size(), in.rhs);
                }
                if((long long)cur.size()>maxLen){ return false; }
                if(E>execLimit){ return false; }
            }
        }
    }
};

int main(int argc,char**argv){
    if(argc<4){printf("POINTS 0\n");return 0;}
    // read Tid
    ifstream fin(argv[1]);
    long long Tid=0;
    if(!(fin>>Tid)){printf("POINTS 0\n");return 0;}
    // read output program
    ifstream fout(argv[2], ios::binary);
    if(!fout){printf("POINTS 0\n");return 0;}
    fout.seekg(0,ios::end); size_t progsz=(size_t)fout.tellg(); fout.seekg(0,ios::beg);
    if(progsz> (64ull<<10)){printf("POINTS 0\n");return 0;}
    string pdata(progsz,'\0'); if(progsz) fout.read(&pdata[0],progsz);
    // split lines
    vector<string> lines;
    {
        size_t p=0;
        while(p<pdata.size()){
            size_t e=pdata.find('\n',p);
            if(e==string::npos){ string L=pdata.substr(p); if(!L.empty()&&L.back()=='\r') L.pop_back(); lines.push_back(L); break; }
            string L=pdata.substr(p,e-p);
            if(!L.empty() && L.back()=='\r') L.pop_back();
            lines.push_back(L);
            p=e+1;
        }
        // if file ended with newline, the loop above does not add an extra empty line.
    }
    // validate program
    Interpreter interp;
    bool progok=true;
    for(auto &L: lines){
        if(interp.ins.size()>=1000){ progok=false; break; }
        if(L.empty()){ progok=false; break; }
        int eqcnt=0; size_t eqpos=0;
        for(size_t i=0;i<L.size();i++){
            unsigned char c=L[i];
            if(c=='='){ eqcnt++; eqpos=i; }
            else if(!(isalnum(c)||c=='('||c==')')){ progok=false; break; }
        }
        if(!progok) break;
        if(eqcnt!=1){ progok=false; break; }
        string lhs=L.substr(0,eqpos);
        string rhs=L.substr(eqpos+1);
        if(lhs.size()>3 || rhs.size()>3+8){ progok=false; break; }
        for(char c:lhs) if(!isalnum((unsigned char)c)){ progok=false; break; }
        bool isret=false; string body=rhs;
        if(rhs.rfind("(return)",0)==0){ isret=true; body=rhs.substr(8); }
        if(body.size()>3){ progok=false; break; }
        for(char c:body) if(!isalnum((unsigned char)c)){ progok=false; break; }
        // parentheses are only allowed as the exact (return) prefix; already handled by body validation
        interp.ins.push_back({lhs, body, isret, (int)interp.ins.size()});
    }
    if(progok && interp.ins.size()>1000) progok=false;
    if(progok) progok=interp.build();
    if(!progok){printf("POINTS 0\n");return 0;}

    int fam=(int)(Tid%100);
    if(fam<1) fam=1;
    if(fam>16) fam=1+((fam-1)%16);
    uint64_t seed=(uint64_t)(Tid/100)*0x9e3779b97f4a7c15ULL + (uint64_t)fam*0xd1b54a32d192ed03ULL;

    double sumP=0.0; long long count=0; bool failed=false;
    auto process=[&](const string& s, const string& t, double &localSum, long long &localCnt)->bool{
        string input=s; input.push_back('S'); input+=t;
        long long L=(long long)input.size();
        long long C=max(2*L*L, 50LL);
        long long execLimit=2*C;
        long long maxLen=2*(2*L+10);
        string finalStr; long long E=0;
        if(!interp.run(input,finalStr,E,execLimit,maxLen)) return false;
        string expected = (s.find(t)!=string::npos) ? "1" : "0";
        if(finalStr!=expected) return false;
        double P;
        if(E==0) P=100.0;
        else {
            double lc=60.0*max(0.0,((double)(2*C)-(double)E)/(double)C);
            if(lc<=60.0) P=max(0.0,lc);
            else P=min(100.0,60.0+log((double)C/(double)E));
        }
        localSum += clampP(P); localCnt++;
        return true;
    };
    // time guard
    auto t0=chrono::steady_clock::now();
    auto timeUp=[&](){ return chrono::duration<double>(chrono::steady_clock::now()-t0).count() > 9.5; };

    auto runPair=[&](const string& s,const string& t)->bool{
        if(!process(s,t,sumP,count)) return false;
        return true;
    };

    if(fam==1){
        vector<pair<string,string>> v={{"abc","b"},{"abc","ca"},{"a","a"},{"ab","ba"}};
        for(auto &pr:v){ if(!runPair(pr.first,pr.second)){failed=true;break;} }
    } else if(fam==2){
        RNG rng(seed);
        for(int it=0;it<100 && !failed;it++){
            string s; for(int i=0;i<10;i++) s.push_back("abc"[rng.rnd(3)]);
            int l=rng.rnd(10);
            int len=1+rng.rnd(10-l);
            string orig=s.substr(l,len);
            string t=orig;
            if(rng.rnd(100)<60){
                for(char &c:t){
                    if(rng.rnd(100)<50){
                        char nc="abc"[rng.rnd(3)];
                        if(nc==c) nc="abc"[(charId((unsigned char)c)-36+1)%3];
                        c=nc;
                    }
                }
            }
            if(it<45){
                // force a negative case with length <= 21
                for(int tries=0;tries<100;tries++){
                    t.clear();
                    for(int k=0;k<7;k++) t.push_back("abc"[rng.rnd(3)]);
                    if(s.find(t)==string::npos) break;
                }
            } else {
                // keep about 55% positives: if the mutation broke the slice, fall back to the slice
                if(s.find(t)==string::npos) t=orig;
            }
            if(!runPair(s,t)){failed=true;break;}
        }
    } else if(fam==3 || fam==4){
        RNG rng(seed);
        for(int it=0;it<100 && !failed;it++){
            string w; for(int i=0;i<10;i++) w.push_back("abc"[rng.rnd(3)]);
            string s,t;
            if(rng.rnd(100)<45){
                // negative: t is longer than s, hence cannot be a substring
                s=w.substr(0,6);
                t=w;
                // make it look like a near miss
                int pos=rng.rnd((int)t.size());
                char nc="abc"[rng.rnd(3)];
                if(t[pos]==nc) nc='a'+(nc-'a'+1)%3;
                t[pos]=nc;
            } else {
                s=w;
                if(fam==3){
                    int len=1+rng.rnd(10);
                    t=s.substr(10-len,len);
                } else {
                    int len=1+rng.rnd(10);
                    t=s.substr(0,len);
                }
            }
            if(!runPair(s,t)){failed=true;break;}
        }
    } else if(fam==5){
        string s(100,'c'); s.back()='a';
        string t0(10,'c'); t0.back()='b';
        string t1(10,'c'); t1.back()='a';
        if(!runPair(s,t0)) failed=true;
        if(!failed && !runPair(s,t1)) failed=true;
    } else if(fam==6){
        string s(600,'c'); s.back()='a';
        string t0(100,'c'); t0.back()='b';
        if(!runPair(s,t0)) failed=true;
        if(!failed){
            RNG rng(seed);
            string rs; rs.reserve(500);
            for(int i=0;i<500;i++) rs.push_back("abc"[rng.rnd(3)]);
            string ts=rs.substr(125,250);
            if(!runPair(rs,ts)) failed=true;
        }
    } else {
        // families 7..16: ten consecutive blocks of all ordered pairs of a/b/c strings of lengths 1..6
        int block=fam-7;
        vector<string> strs;
        for(int len=1;len<=6;len++){
            long long tot=1; for(int i=0;i<len;i++) tot*=3;
            for(long long code=0;code<tot;code++){
                string x(len,'a'); long long c=code;
                for(int i=len-1;i>=0;i--){ x[i]=(char)('a'+(c%3)); c/=3; }
                strs.push_back(x);
            }
        }
        long long totalPairs=(long long)strs.size()* (long long)strs.size();
        long long st=totalPairs*block/10;
        long long en=totalPairs*(block+1)/10;
        if(block<0){st=0;en=0;}
        for(long long p=st;p<en && !failed;p++){
            int si=(int)(p/(long long)strs.size());
            int ti=(int)(p%(long long)strs.size());
            if(!runPair(strs[si],strs[ti])){failed=true;break;}
            if((p&1023)==0 && timeUp()){ failed=true; break; }
        }
    }
    if(failed){printf("POINTS 0\n");return 0;}
    double P = (count>0)? sumP/(double)count : 0.0;
    printf("POINTS %.10f\n",clampP(P));
    return 0;
}
