#include <bits/stdc++.h>
using namespace std;
static inline uint64_t splitmix64(uint64_t x){ x+=0x9e3779b97f4a7c15ULL; x=(x^(x>>30))*0xbf58476d1ce4e5b9ULL; x=(x^(x>>27))*0x94d049bb133111ebULL; return x^(x>>31); }

static inline uint64_t encodeStr(const string&s,int start,int len){
    uint64_t code=(uint64_t)len<<48;
    if(len>0) code|=(uint64_t)(unsigned char)s[start]<<32;
    if(len>1) code|=(uint64_t)(unsigned char)s[start+1]<<16;
    if(len>2) code|=(uint64_t)(unsigned char)s[start+2];
    return code;
}
struct Ins { string pat, rep; bool ret; };
int main(int argc,char**argv){
    if(argc<4){ puts("POINTS 0"); return 0; }
    // read Tid
    long long Tid=0; { ifstream fi(argv[1]); if(!(fi>>Tid)) Tid=0; }
    // parse program from contestant output
    ifstream fo(argv[2]);
    if(!fo){ puts("POINTS 0"); return 0; }
    vector<Ins> ins;
    string line;
    bool bad=false;
    long long totalLines=0;
    auto readLine=[&](string& outLine)->int{
        outLine.clear(); char ch; bool over=false;
        while(fo.get(ch)){
            if(ch=='\n') return over?-1:1;
            if(outLine.size()<100000) outLine.push_back(ch); else over=true;
        }
        if(over) return -1;
        return outLine.empty()?0:1;
    };
    while(true){
        int rr=readLine(line); if(rr==0) break;
        if(++totalLines>200000){ bad=true; break; }
        if(rr<0){ bad=true; break; }
        if(!line.empty() && line.back()=='\r') line.pop_back();
        size_t a=0,b=line.size();
        while(a<b && (line[a]==' '||line[a]=='\t')) a++;
        while(b>a && (line[b-1]==' '||line[b-1]=='\t')) b--;
        if(a>=b) continue;
        string t=line.substr(a,b-a);
        if((int)ins.size()>=1000){ bad=true; break; }
        // count '='
        int eqcnt=0; for(char ch:t) if(ch=='=') eqcnt++;
        if(eqcnt!=1){ bad=true; break; }
        size_t ep=t.find('=');
        string lhs=t.substr(0,ep), rhs=t.substr(ep+1);
        if(lhs.size()>3){ bad=true; break; }
        for(char ch:lhs) if(!isalnum((unsigned char)ch)){ bad=true; break; }
        if(bad) break;
        bool ret=false;
        string s2;
        if(rhs.rfind("(return)",0)==0){ ret=true; s2=rhs.substr(8); }
        else s2=rhs;
        if(s2.size()>3){ bad=true; break; }
        for(char ch:s2) if(!isalnum((unsigned char)ch)){ bad=true; break; }
        if(bad) break;
        ins.push_back({lhs,s2,ret});
    }
    if(bad || ins.empty()){ puts("POINTS 0"); return 0; }
    // Build maps for interpreter
    unordered_map<uint64_t,int> repLine;
    vector<uint64_t> lineCode(ins.size(),0);
    for(int i=0;i<(int)ins.size();i++){
        uint64_t code = encodeStr(ins[i].pat,0,(int)ins[i].pat.size());
        lineCode[i]=code;
        if(!repLine.count(code)) repLine[code]=i;
    }
    // generator
    mt19937_64 rng(splitmix64((uint64_t)Tid + 0x123456789abcdefULL));
    struct Case { int ls, lt; bool present; };
    vector<Case> cases = {
        {1,1,true},{1,2,false},{2,2,false},{3,4,false},{6,6,true},{10,10,true},
        {20,29,false},{50,49,true},{100,149,false},{250,249,true},{375,374,true},
        {400,599,false},{2,6,false},{8,7,true}
    };
    auto randStr=[&](int len)->string{ string s; for(int i=0;i<len;i++) s.push_back("abc"[rng()%3]); return s; };
    vector<pair<string,string>> tests; // (input, expected)
    for(int ci=0;ci<(int)cases.size();ci++){
        int ls=cases[ci].ls, lt=cases[ci].lt;
        string s = randStr(ls);
        if(ci%5==0) s=string(ls,'a');
        string t;
        if(cases[ci].present){
            int pos=(int)(rng()%(uint64_t)(ls-lt+1));
            t=s.substr(pos,lt);
        } else {
            if(lt>ls){
                t=randStr(lt);
            } else {
                bool ok=false;
                for(int tries=0;tries<200 && !ok;tries++){
                    t=randStr(lt);
                    if(s.find(t)==string::npos) ok=true;
                }
                if(!ok){
                    // force a mismatch
                    t=randStr(lt);
                    char c='a'; while(c==s[0]) c++;
                    if(lt>0) t[0]=c;
                    // if still substring, prepend/alter further
                    if(s.find(t)!=string::npos && lt>=1){
                        for(char cc='a'; cc<='c'; cc++){ for(char c2='a';c2<='c';c2++){ if(lt>=2){ string u=t; u[0]=cc; u[1]=c2; if(s.find(u)==string::npos){t=u; goto done;} } } }
                        // fallback: t cannot be substring if length > ls
                        if(lt<=ls){ t=string(lt,'a'); for(int i=0;i<lt;i++){ for(char cc='a';cc<='c';cc++){ t[i]=cc; if(s.find(t)==string::npos) goto done; } } }
                    }
                }
                done:;
            }
        }
        string input=s+"S"+t;
        tests.push_back({input, cases[ci].present?"1":"0"});
    }
    double total=0;
    long long totalExec=0;
    for(auto &tc: tests){
        string cur=tc.first;
        long long L=(long long)cur.size();
        long long C=max<long long>(2LL*L*L,50LL);
        long long limit=2*C;
        long long maxLen=2*(2*L+10);
        // set up window counts
        unordered_map<uint64_t,int> cnt;
        set<int> active;
        for(auto &pr: repLine){
            if(pr.first==0) active.insert(pr.second); // empty pattern always matches
        }
        auto addWin=[&](int start,int len){
            uint64_t code=encodeStr(cur,start,len);
            int &c=cnt[code];
            if(c==0){ auto it=repLine.find(code); if(it!=repLine.end()) active.insert(it->second); }
            c++;
        };
        auto remWin=[&](int start,int len){
            uint64_t code=encodeStr(cur,start,len);
            auto it=cnt.find(code); if(it==cnt.end()) return;
            int &c=it->second; c--;
            if(c==0){ auto rp=repLine.find(code); if(rp!=repLine.end()) active.erase(rp->second); }
        };
        for(int st=0;st<(int)cur.size();st++){
            int mx=min(3,(int)cur.size()-st);
            for(int len=1;len<=mx;len++) addWin(st,len);
        }
        long long E=0; bool stop=false, invalid=false;
        while(!stop){
            if(active.empty()) break;
            int idx=*active.begin();
            // execute
            if(E>=limit){ invalid=true; break; } // will exceed allowed executions
            E++; totalExec++;
            if((totalExec&65535LL)==0){
                if(totalExec>50000000LL || (double)clock()>(double)CLOCKS_PER_SEC*8.0){ invalid=true; break; }
            }
            Ins &x=ins[idx];
            if(x.ret){ cur=x.rep; stop=true; }
            else {
                size_t pos;
                if(x.pat.empty()) pos=0; else pos=cur.find(x.pat);
                if(pos==string::npos){ invalid=true; break; } // shouldn't happen
                int oldLen=(int)x.pat.size(), newLen=(int)x.rep.size();
                int remS=max(0,(int)pos-2);
                int remE=min((int)cur.size()-1,(int)pos+oldLen-1);
                for(int st=remS;st<=remE;st++){
                    int mx=min(3,(int)cur.size()-st);
                    for(int len=1;len<=mx;len++) remWin(st,len);
                }
                cur.replace(pos,oldLen,x.rep);
                int addS=max(0,(int)pos-2);
                int addE=min((int)cur.size()-1,(int)pos+newLen-1);
                for(int st=addS;st<=addE;st++){
                    int mx=min(3,(int)cur.size()-st);
                    for(int len=1;len<=mx;len++) addWin(st,len);
                }
            }
            if((long long)cur.size()>maxLen){ invalid=true; break; }
        }
        if(invalid){ puts("POINTS 0"); return 0; }
        if(cur!=tc.second){ puts("POINTS 0"); return 0; }
        double P;
        if(E==0) P=100.0;
        else {
            double Lb=60.0*max(0.0,((double)(2*C)-(double)E)/(double)C);
            if(Lb<=60.0) P=max(0.0,Lb);
            else { P=60.0+log((double)C/(double)E); if(P>100.0)P=100.0; }
        }
        if(P<0)P=0; if(P>100)P=100;
        total+=P;
    }
    double ans=total/(double)tests.size();
    printf("POINTS %.10f\n",ans);
    return 0;
}
