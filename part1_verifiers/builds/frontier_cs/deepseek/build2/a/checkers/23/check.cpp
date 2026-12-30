#include <bits/stdc++.h>
using namespace std;

static uint64_t rs;
static inline uint64_t nxt(){ rs += 0x9E3779B97F4A7C15ULL; uint64_t z=rs; z=(z^(z>>30))*0xBF58476D1CE4E5B9ULL; z=(z^(z>>27))*0x94D049BB133111EBULL; return z^(z>>31); }
static inline int R(int lo,int hi){ return lo + (int)(nxt()% (uint64_t)(hi-lo+1)); }

struct Ins { string left, repl; bool ret; };

static bool isAlnum(char c){ return (c>='a'&&c<='z')||(c>='A'&&c<='Z')||(c>='0'&&c<='9'); }
static bool validStr(const string &s){ if(s.size()>3) return false; for(char c:s) if(!isAlnum(c)) return false; return true; }

int main(int argc,char**argv){
    if(argc<3){ printf("POINTS 0\n"); return 0; }
    ifstream fin(argv[1]); ifstream fo(argv[2], ios::binary);
    if(!fin){ printf("POINTS 0\n"); return 0; }
    { fo.seekg(0, ios::end); long long fsz=(long long)fo.tellg(); fo.seekg(0); if(fsz<0||fsz>2000000){ printf("POINTS 0\n"); return 0; } }
    long long tid;
    if(!(fin>>tid)){ printf("POINTS 0\n"); return 0; }

    // parse program
    vector<Ins> prog;
    {
        vector<string> lines; string line;
        while(std::getline(fo,line)){ if(!line.empty()&&line.back()=='\r') line.pop_back(); lines.push_back(line); }
        while(!lines.empty() && lines.back().empty()) lines.pop_back();
        if((int)lines.size()>1000){ printf("POINTS 0\n"); return 0; }
        for(auto &ln: lines){
            if(ln.empty()){ printf("POINTS 0\n"); return 0; }
            int eq=-1, cnt=0;
            for(int i=0;i<(int)ln.size();i++) if(ln[i]=='='){ cnt++; if(eq<0) eq=i; }
            if(cnt!=1){ printf("POINTS 0\n"); return 0; }
            string l=ln.substr(0,eq), r=ln.substr(eq+1);
            bool ret=false; string r2=r;
            if(r.rfind("(return)",0)==0){ ret=true; r2=r.substr(8); }
            else {
                // if it contains parentheses it's invalid
            }
            if(!validStr(l) || !validStr(r2)){ printf("POINTS 0\n"); return 0; }
            prog.push_back({l,r2,ret});
        }
    }
    if(prog.empty()){ printf("POINTS 0\n"); return 0; }

    // generate tests deterministically from tid
    rs = (uint64_t)tid * 0x9E3779B97F4A7C15ULL + 0xD1B54A32D192ED03ULL;
    vector<pair<int,int>> lens = {{2,1},{4,2},{7,5},{12,17},{30,10},{80,40},{200,100},{500,200},{700,299}};
    vector<pair<string,string>> tests;
    for(size_t ci=0;ci<lens.size();ci++){
        int ls=lens[ci].first, lt=lens[ci].second;
        string s; s.resize(ls);
        for(int i=0;i<ls;i++) s[i]=(char)('a'+R(0,2));
        string t; t.resize(lt);
        for(int i=0;i<lt;i++) t[i]=(char)('a'+R(0,2));
        if(ci==1){ // t = s substring (equal when ls>=lt)
            if(lt<=ls){ int st=R(0,ls-lt); t=s.substr(st,lt); }
        } else if(ci==4){ // all same char
            char c='a'+R(0,2); s.assign(ls,c); t.assign(lt,c);
        } else if(ci==6){ // forced substring
            if(lt<=ls){ int st=R(0,ls-lt); t=s.substr(st,lt); }
        } else if(ci==8){ // t equals a long middle part
            if(lt<=ls){ int st=(ls-lt)/2; t=s.substr(st,lt); }
        }
        // ensure lengths and total
        if((int)s.size()<1 || (int)t.size()<1) { printf("POINTS 0\n"); return 0; }
        if((int)(s.size()+1+t.size())>1000){ s=s.substr(0,min((int)s.size(),999)); if(s.empty())s="a"; t=t.substr(0,min((int)t.size(),1000-(int)s.size()-1)); if(t.empty())t="a"; }
        tests.push_back({s,t});
    }

    long long totalSteps=0;
    double sumScore=0.0;
    int cases=0;
    auto start=chrono::steady_clock::now();
    for(auto &tc: tests){
        string cur = tc.first + "S" + tc.second;
        long long L=(long long)cur.size();
        long long execLimit = 2*max(2LL*L*L, 50LL);
        long long maxLen = 2*(2*L+10);
        long long steps=0;
        bool bad=false;
        string result;
        while(true){
            if((steps & 127)==0){
                double el=chrono::duration<double>(chrono::steady_clock::now()-start).count();
                if(el>7.5){ printf("POINTS 0\n"); return 0; }
            }
            int idx=-1;
            for(int i=0;i<(int)prog.size();i++){
                const string &pat=prog[i].left;
                if(pat.empty()){ idx=i; break; }
                if(cur.find(pat)!=string::npos){ idx=i; break; }
            }
            if(idx==-1){ result=cur; break; }
            steps++;
            if(steps>execLimit){ bad=true; break; }
            Ins &in=prog[idx];
            if(in.ret){
                cur=in.repl;
                if((long long)cur.size()>maxLen){ bad=true; break; }
                result=cur; break;
            } else {
                size_t pos = in.left.empty()?0:cur.find(in.left);
                cur.replace(pos, in.left.size(), in.repl);
                if((long long)cur.size()>maxLen){ bad=true; break; }
            }
        }
        if(bad){ printf("POINTS 0\n"); return 0; }
        bool isSub = tc.first.find(tc.second)!=string::npos;
        string expect = isSub?"1":"0";
        if(result!=expect){ printf("POINTS 0\n"); return 0; }

        long long C=max(2LL*L*L,50LL);
        double P;
        if(steps==0) P=100.0;
        else {
            double Lp=60.0*max(0.0,(double)(2*C-steps)/(double)C);
            if(Lp<=60.0) P=Lp;
            else P=min(100.0,60.0+log((double)C/(double)steps));
        }
        if(P<0) P=0;
    if(P>100) P=100;
        sumScore+=P; cases++;
        totalSteps+=steps;
    }
    double P=sumScore/cases;
    if(P<0) P=0;
    if(P>100) P=100;
    printf("POINTS %.10f\n",P);
    return 0;
}
