#include <bits/stdc++.h>
using namespace std;
struct Instr{ string a,b; bool ret; };
static bool validAtom(const string &s){
    for(char c:s){
        if(!( (c>='a'&&c<='z') || (c>='A'&&c<='Z') || (c>='0'&&c<='9') )) return false;
    }
    return true;
}
int main(int argc,char**argv){
    if(argc<4){ printf("POINTS 0\n"); return 0; }
    // read Tid (not needed for score, but validate presence)
    { ifstream fin(argv[1]); long long tid; if(!fin || !(fin>>tid)){ printf("POINTS 0\n"); return 0; } }
    // read reference tests
    ifstream rf(argv[3]);
    if(!rf){ printf("POINTS 0\n"); return 0; }
    long long ntest;
    if(!(rf>>ntest) || ntest<1 || ntest>1000000LL){ printf("POINTS 0\n"); return 0; }
    vector<pair<string,string>> tests;
    tests.reserve((size_t)ntest);
    for(long long i=0;i<ntest;i++){
        string s,exp;
        if(!(rf>>s>>exp)){ printf("POINTS 0\n"); return 0; }
        if(exp!="0" && exp!="1"){ printf("POINTS 0\n"); return 0; }
        tests.push_back({s,exp});
    }
    // read contestant program
    ifstream pf(argv[2],ios::binary);
    if(!pf){ printf("POINTS 0\n"); return 0; }
    vector<Instr> prog;
    string line;
    while(getline(pf,line)){
        if(!line.empty() && line.back()=='\r') line.pop_back();
        if(line.empty()) continue;
        if(line.size()>10000){ printf("POINTS 0\n"); return 0; }
        // exactly one '='
        size_t eq=line.find('=');
        if(eq==string::npos) { printf("POINTS 0\n"); return 0; }
        if(line.find('=',eq+1)!=string::npos){ printf("POINTS 0\n"); return 0; }
        string a=line.substr(0,eq);
        string b=line.substr(eq+1);
        bool ret=false;
        if(b.rfind("(return)",0)==0){ ret=true; b=b.substr(8); }
        if(!validAtom(a) || !validAtom(b)){ printf("POINTS 0\n"); return 0; }
        if(a.size()>3 || b.size()>3){ printf("POINTS 0\n"); return 0; }
        prog.push_back({a,b,ret});
        if((int)prog.size()>1000){ printf("POINTS 0\n"); return 0; }
    }
    // group identical tests
    unordered_map<string,int> weight;
    unordered_map<string,string> expected;
    for(auto &t:tests){
        weight[t.first]++;
        expected[t.first]=t.second;
    }
    auto calcP=[&](long long E,long long C)->double{
        if(E==0) return 100.0;
        double L=60.0*max(0.0,(2.0*(double)C-(double)E)/(double)C);
        if(L<=60.0) return max(0.0,L);
        double r=(double)C/(double)E;
        return min(100.0,60.0+log(r));
    };
    double totalP=0;
    long long totalCount=0;
    for(auto &kv: weight){
        const string &s=kv.first;
        int cnt=kv.second;
        const string &exp=expected[s];
        long long l=(long long)s.size();
        long long C=max(2LL*l*l,50LL);
        long long execLimit=2*C;
        long long lenLimit=2*(2*l+10);
        long long E=0;
        string cur=s;
        bool invalid=false;
        string output;
        while(true){
            int bestIdx=-1; size_t bestPos=string::npos;
            for(int i=0;i<(int)prog.size();i++){
                size_t pos=cur.find(prog[i].a);
                if(pos!=string::npos){ bestIdx=i; bestPos=pos; break; }
            }
            if(bestIdx==-1){ output=cur; break; }
            E++;
            if(E>execLimit){ invalid=true; break; }
            Instr &ins=prog[bestIdx];
            if(ins.ret){ cur=ins.b; output=cur; break; }
            // replace leftmost occurrence
            cur = cur.substr(0,bestPos) + ins.b + cur.substr(bestPos+ins.a.size());
            if((long long)cur.size()>lenLimit){ invalid=true; break; }
        }
        if(invalid){ printf("POINTS 0\n"); return 0; }
        if(output!=exp){ printf("POINTS 0\n"); return 0; }
        totalP += calcP(E,C)*(double)cnt;
        totalCount += cnt;
    }
    double P = totalCount? totalP/(double)totalCount : 0.0;
    if(!isfinite(P)) P=0;
    P=max(0.0,min(100.0,P));
    printf("POINTS %.10f\n",P);
    return 0;
}
