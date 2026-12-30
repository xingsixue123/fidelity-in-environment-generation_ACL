#include <bits/stdc++.h>
using namespace std;
typedef unsigned long long ull;

struct Scanner {
    string data; size_t pos=0; bool truncated=false;
    explicit Scanner(const string& path, size_t cap=16u*1024*1024){
        FILE* f=fopen(path.c_str(),"rb"); if(!f) return;
        fseek(f,0,SEEK_END); long sz=ftell(f); fseek(f,0,SEEK_SET);
        if(sz<0){fclose(f);return;}
        if((size_t)sz>cap){truncated=true; sz=(long)cap;}
        data.resize((size_t)sz); size_t rd=fread(data.data(),1,(size_t)sz,f); data.resize(rd); fclose(f);
    }
    void skip(){while(pos<data.size()&&isspace((unsigned char)data[pos]))pos++;}
    bool eof(){skip();return pos>=data.size();}
    bool nextInt(long long&v){
        skip(); if(pos>=data.size())return false; size_t i=pos; int sign=1;
        if(data[i]=='+'||data[i]=='-'){if(data[i]=='-')sign=-1;i++;}
        if(i>=data.size()||!isdigit((unsigned char)data[i]))return false;
        long long x=0;
        while(i<data.size()&&isdigit((unsigned char)data[i])){if(x>(LLONG_MAX-9)/10)return false;x=x*10+(data[i]-'0');i++;}
        v=sign*x;pos=i;return true;
    }
};

struct Rule { string lhs, rhs; bool term; };
struct AC {
    static const int AL=128;
    vector<array<int,128>> go;
    vector<int> fail, best;
    vector<int> patRule; // rule index for pattern ending at node, or INF
    const int INF=1e9;
    AC(){ go.push_back({}); fail.push_back(0); best.push_back(INF); patRule.push_back(INF); for(int c=0;c<AL;c++) go[0][c]=0; }
    int newNode(){ array<int,128> a; a.fill(0); go.push_back(a); fail.push_back(0); best.push_back(INF); patRule.push_back(INF); return (int)go.size()-1; }
    int insertPattern(const string& p,int ruleIdx){
        int node=0;
        for(unsigned char ch:p){
            int c=ch; if(c>=AL) c=AL-1;
            if(go[node][c]==0){ int nn=newNode(); go[node][c]=nn; }
            node=go[node][c];
        }
        if(ruleIdx<patRule[node]) patRule[node]=ruleIdx;
        return node;
    }
    void build(){
        best[0]=min(patRule[0], INF);
        queue<int> q;
        for(int c=0;c<AL;c++){ int v=go[0][c]; if(v){ fail[v]=0; q.push(v);} }
        while(!q.empty()){
            int v=q.front();q.pop();
            best[v]=min(patRule[v], best[fail[v]]);
            for(int c=0;c<AL;c++){
                int u=go[v][c];
                if(u){
                    fail[u]=go[fail[v]][c];
                    q.push(u);
                } else go[v][c]=go[fail[v]][c];
            }
        }
    }
    int firstRule(const string& cur) const {
        int state=0; int b=best[0];
        for(unsigned char ch:cur){
            int c=ch; if(c>=AL) c=AL-1;
            state=go[state][c];
            int x=best[state];
            if(x<b){ b=x; if(b==0) return 0; }
        }
        return b;
    }
};

static bool isAlnum(char c){ return (c>='a'&&c<='z')||(c>='A'&&c<='Z')||(c>='0'&&c<='9'); }

static bool parseProgram(const string& data, vector<Rule>& rules){
    if(data.empty()) return false;
    vector<string> lines;
    size_t start=0;
    for(size_t i=0;i<=data.size();i++){
        if(i==data.size()||data[i]=='\n'){
            lines.push_back(data.substr(start,i-start));
            start=i+1;
        }
    }
    // if data ended with newline, the final element is empty terminator
    if(!data.empty() && data.back()=='\n'){
        if(!lines.empty() && lines.back().empty()) lines.pop_back();
    }
    if(lines.size()>1000) return false;
    for(string &raw:lines){
        string s=raw;
        if(!s.empty() && s.back()=='\r') s.pop_back();
        if(s.empty()) return false;
        // find '='
        int eq=-1; int cnt=0;
        for(int i=0;i<(int)s.size();i++){ if(s[i]=='='){eq=i;cnt++;} }
        if(cnt!=1) return false;
        string lhs=s.substr(0,eq), rhs=s.substr(eq+1);
        // validate lhs alnum <=3
        if(lhs.size()>3) return false;
        for(char c:lhs) if(!isAlnum(c)) return false;
        bool term=false;
        if(rhs.rfind("(return)",0)==0){ term=true; rhs=rhs.substr(8); }
        if(rhs.size()>3) return false;
        for(char c:rhs) if(!isAlnum(c)) return false;
        // If not term, rhs must not contain parens (already checked alnum)
        rules.push_back({lhs,rhs,term});
    }
    return !rules.empty();
}

struct ExecResult { bool ok; string output; long long steps; };

static ExecResult execute(const AC& ac, const vector<Rule>& rules, const string& input, long long l){
    long long C=max(2LL*l*l,50LL);
    long long limit=2*C;
    long long maxLen=2*(2*l+10);
    string cur=input;
    long long E=0;
    while(true){
        int ri=ac.firstRule(cur);
        if(ri>= (int)rules.size() || ri<0 || ri>=1000000000) return {true,cur,E};
        if(E>=limit) return {false,"",E};
        const Rule &r=rules[ri];
        size_t pos=cur.find(r.lhs);
        if(pos==string::npos) return {true,cur,E}; // should not happen
        if(r.term){
            cur = r.rhs;
            E++;
            if((long long)cur.size()>maxLen) return {false,"",E};
            return {true,cur,E};
        } else {
            cur.replace(pos, r.lhs.size(), r.rhs);
            E++;
            if((long long)cur.size()>maxLen) return {false,"",E};
        }
    }
}

static string genRandom(mt19937_64& rng,int len){
    string s; s.resize(len);
    for(int i=0;i<len;i++) s[i]=(char)('a'+ (rng()%3));
    return s;
}

struct PairGen { string s,t; };

static vector<PairGen> generate(long long Tid){
    vector<PairGen> res;
    long long fam = Tid % 100;
    ull seed = (ull)(Tid/100);
    mt19937_64 rng(seed);
    if(fam==1){
        res.push_back({"abc","b"});
        res.push_back({"aaa","aa"});
        res.push_back({"ab","ba"});
        res.push_back({string(99,'c'), "a"}); // L=101
    } else if(fam==2){
        for(int it=0;it<100;it++){
            string s=genRandom(rng,10);
            int len=1+(int)(rng()%10);
            int start=(int)(rng()%(11-len));
            string t=s.substr(start,len);
            if(rng()%100 < 60){
                for(int i=0;i<(int)t.size();i++){
                    if(rng()%100 < 60){ t[i]=(char)('a'+rng()%3); }
                }
            }
            res.push_back({s,t});
        }
    } else if(fam==3){
        // every pair consists of two suffixes of a random 10-letter string
        for(int it=0;it<100;it++){
            string w=genRandom(rng,10);
            int a=1+(int)(rng()%10), b=1+(int)(rng()%10);
            res.push_back({w.substr(10-a,a), w.substr(10-b,b)});
        }
    } else if(fam==4){
        // every pair consists of two prefixes of a random 10-letter string
        for(int it=0;it<100;it++){
            string w=genRandom(rng,10);
            int a=1+(int)(rng()%10), b=1+(int)(rng()%10);
            res.push_back({w.substr(0,a), w.substr(0,b)});
        }
    } else if(fam==5){
        res.push_back({string(99,'c')+"a", string(9,'c')+"b"});
        res.push_back({string(99,'c')+"a", string(9,'c')+"a"});
    } else if(fam==6){
        res.push_back({string(599,'c')+"a", string(99,'c')+"b"});
        string s=genRandom(rng,500);
        res.push_back({s, s.substr(125,250)});
    } else if(fam>=7 && fam<=16){
        int block=(int)(fam-7);
        vector<string> words;
        for(int len=1;len<=6;len++){
            long long cnt=1; for(int i=0;i<len;i++) cnt*=3;
            for(long long id=0;id<cnt;id++){
                string w(len,'a'); long long x=id;
                for(int i=len-1;i>=0;i--){ w[i]=(char)('a'+x%3); x/=3; }
                words.push_back(w);
            }
        }
        long long W=(long long)words.size();
        long long total=W*W;
        long long lo=(long long)block*total/10;
        long long hi=(long long)(block+1)*total/10;
        res.reserve((size_t)(hi-lo));
        for(long long idx=lo;idx<hi;idx++){
            res.push_back({words[idx/W], words[idx%W]});
        }
    } else {
        // fallback: treat as one of the exhaustive blocks deterministically
        int block=(int)((fam%10+10)%10);
        vector<string> words;
        for(int len=1;len<=6;len++){
            long long cnt=1; for(int i=0;i<len;i++) cnt*=3;
            for(long long id=0;id<cnt;id++){
                string w(len,'a'); long long x=id;
                for(int i=len-1;i>=0;i--){ w[i]=(char)('a'+x%3); x/=3; }
                words.push_back(w);
            }
        }
        long long W=(long long)words.size(); long long total=W*W;
        long long lo=(long long)block*total/10, hi=(long long)(block+1)*total/10;
        res.reserve((size_t)(hi-lo));
        for(long long idx=lo;idx<hi;idx++) res.push_back({words[idx/W],words[idx%W]});
    }
    return res;
}

int main(int argc,char**argv){
    if(argc<3){printf("POINTS 0\n");return 0;}
    try{
        Scanner in(argv[1]);
        Scanner outFile(argv[2], 16u*1024*1024);
        if(outFile.truncated){printf("POINTS 0\n");return 0;}
        long long Tid;
        if(!in.nextInt(Tid)||Tid<0||Tid>2000000000LL){printf("POINTS 0\n");return 0;}
        vector<Rule> rules;
        if(!parseProgram(outFile.data, rules)){printf("POINTS 0\n");return 0;}
        AC ac;
        vector<int> rulePattern(rules.size());
        for(int i=0;i<(int)rules.size();i++){
            rulePattern[i]=ac.insertPattern(rules[i].lhs,i);
        }
        ac.build();
        // ensure patterns for duplicate lhs keep earliest rule (insert handles min)
        vector<PairGen> pairs=generate(Tid);
        double sumP=0; long long cntOk=0;
        for(auto &pg:pairs){
            string input=pg.s+"S"+pg.t;
            long long l=(long long)input.size();
            bool expected = pg.s.find(pg.t)!=string::npos;
            ExecResult er=execute(ac,rules,input,l);
            if(!er.ok){printf("POINTS 0\n");return 0;}
            string want = expected? "1":"0";
            if(er.output!=want){printf("POINTS 0\n");return 0;}
            long long C=max(2LL*l*l,50LL);
            long long E=er.steps;
            double P;
            if(E==0) P=100.0;
            else {
                double L=60.0*max(0.0,((double)(2*C)-(double)E)/(double)C);
                if(L<=60.0) P=L;
                else { double r=(double)C/(double)E; P=60.0+log(r); if(P>100.0)P=100.0; }
            }
            if(!std::isfinite(P))P=0;
            if(P<0)P=0;
        if(P>100)P=100;
            sumP+=P; cntOk++;
        }
        if(cntOk==0){printf("POINTS 0\n");return 0;}
        printf("POINTS %.6f\n", sumP/(double)cntOk);
    }catch(...){printf("POINTS 0\n");}
    return 0;
}
