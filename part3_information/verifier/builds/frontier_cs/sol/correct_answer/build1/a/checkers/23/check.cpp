#include <bits/stdc++.h>
using namespace std;

struct Ins {string lhs,rhs;bool ret;};
bool text_ok(const string& s) {
    for(unsigned char ch:s) if(!isalnum(ch) || ch>=128) return false;
    return true;
}
double points(int e,int c) {
    if(e==0) return 100;
    double low=60.0*max(0.0,(2.0*c-e)/c);
    return low<=60?low:min(100.0,60+log((double)c/e));
}
int main(int argc,char**argv) {
    auto zero=[](){cout<<"POINTS 0\n";};
    if(argc<4){zero();return 0;}
    ifstream input(argv[1]),out(argv[2],ios::binary);
    out.seekg(0,ios::end);
    if(out.tellg()>100000) {zero();return 0;}
    out.seekg(0);
    uint64_t tid;
    if(!(input>>tid)){zero();return 0;}
    string line;
    vector<Ins> ins;
    size_t bytes=0;
    while(getline(out,line)) {
        bytes+=line.size()+1;
        if(bytes>100000 || ins.size()>=1000){zero();return 0;}
        if(!line.empty() && line.back()=='\r') line.pop_back();
        size_t pos=line.find('=');
        if(pos==string::npos || line.find('=',pos+1)!=string::npos) {zero();return 0;}
        string lhs=line.substr(0,pos),rhs=line.substr(pos+1);
        bool ret=false;
        if(rhs.rfind("(return)",0)==0) {ret=true;rhs.erase(0,8);}
        if(lhs.size()>3 || rhs.size()>3 || !text_ok(lhs) || !text_ok(rhs)) {zero();return 0;}
        ins.push_back({lhs,rhs,ret});
    }
    if(ins.empty()){zero();return 0;}
    vector<pair<string,string>> cases={
        {"a","a"},{"a","b"},{"abc","bc"},{"abc","ca"},
        {"aaaa","aaa"},{"abab","baba"},{"cccabc","abc"},{"abca","cab"}
    };
    mt19937_64 rng(tid ^ 0x67cf918ac102534dULL);
    auto random_word=[&](int len) {string s;for(int i=0;i<len;i++) s+=char('a'+rng()%3);return s;};
    for(int i=0;i<20;i++) {
        int ls=1+rng()%18,lt=1+rng()%12;
        string s=random_word(ls),t=random_word(lt);
        if(i%2==0 && lt<=ls) {int at=rng()%(ls-lt+1);t=s.substr(at,lt);}
        cases.push_back({s,t});
    }
    for(int i=0;i<2;i++) {
        string s=random_word(100),t=random_word(8);
        if(i==0) t=s.substr(50,8);
        cases.push_back({s,t});
    }
    double sum=0;
    auto started=chrono::steady_clock::now();
    for(auto &[s,t]:cases) {
        string current=s+"S"+t;
        int len=current.size(),c=max(2*len*len,50),limit=2*c;
        int e=0;
        bool halted=false;
        while(true) {
            if((e&1023)==0 && chrono::duration<double>(chrono::steady_clock::now()-started).count()>8.0) {zero();return 0;}
            bool did=false;
            for(const auto &op:ins) {
                size_t at=current.find(op.lhs);
                if(at==string::npos) continue;
                e++;
                if(e>limit) {zero();return 0;}
                if(op.ret) {current=op.rhs;halted=true;}
                else current.replace(at,op.lhs.size(),op.rhs);
                if(current.size()>size_t(2*(2*len+10))) {zero();return 0;}
                did=true;
                break;
            }
            if(halted || !did) break;
        }
        bool expected=s.find(t)!=string::npos;
        if(current!=(expected?"1":"0")) {zero();return 0;}
        sum+=points(e,c);
    }
    cout<<fixed<<setprecision(12)<<"POINTS "<<sum/cases.size()<<"\n";
}
