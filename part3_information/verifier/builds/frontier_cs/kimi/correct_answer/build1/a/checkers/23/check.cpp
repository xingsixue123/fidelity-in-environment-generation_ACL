#include <bits/stdc++.h>
using namespace std;
struct Ins{string a,b;bool ret;};
static bool alnumOnly(const string&s){for(unsigned char c:s)if(!isalnum(c))return false;return true;}
static uint64_t rngState;
static uint64_t rnd(){rngState+=0x9e3779b97f4a7c15ULL;uint64_t z=rngState;z=(z^(z>>30))*0xbf58476d1ce4e5b9ULL;z=(z^(z>>27))*0x94d049bb133111ebULL;return z^(z>>31);}
static string randomString(int n){string s;for(int i=0;i<n;i++)s+=char('a'+rnd()%3);return s;}
static vector<pair<string,string>> tests(uint64_t tid){
    rngState=tid^0xd1b54a32d192ed03ULL;
    vector<pair<string,string>>v={{"a","a"},{"a","b"},{"abc","abc"},{"abc","abd"},{"aaa","aa"},{"aba","ba"},{"ababa","bab"},{"cccccccc","cccccccb"}};
    for(int i=0;i<10;i++){
        int ns=5+(rnd()%70),nt=1+(rnd()%min(12,ns+3));string s=randomString(ns),t=randomString(nt);
        if(i%3==0){int at=rnd()%(ns-nt+1);t=s.substr(at,nt);}v.push_back({s,t});
    }
    string s=randomString(300),t=s.substr(71,37);v.push_back({s,t});
    s=randomString(700)+randomString(299);t=s.substr(313,113);v.push_back({s,t});
    return v;
}
int main(int argc,char**argv){
    if(argc<3){cout<<"POINTS 0\n";return 0;}ifstream input(argv[1]);uint64_t tid;if(!(input>>tid)){cout<<"POINTS 0\n";return 0;}
    ifstream out(argv[2],ios::binary);out.seekg(0,ios::end);auto bytes=out.tellg();if(bytes<0||bytes>1000000){cout<<"POINTS 0\n";return 0;}out.seekg(0);
    vector<Ins>p;string line;
    while(getline(out,line)){
        if(!line.empty()&&line.back()=='\r')line.pop_back();if(line.empty())continue;
        if(count(line.begin(),line.end(),'=')!=1){cout<<"POINTS 0\n";return 0;}size_t eq=line.find('=');string a=line.substr(0,eq),b=line.substr(eq+1);bool ret=false;
        const string marker="(return)";if(b.rfind(marker,0)==0){ret=true;b=b.substr(marker.size());}
        if(a.size()>3||b.size()>3||!alnumOnly(a)||!alnumOnly(b)){cout<<"POINTS 0\n";return 0;}p.push_back({a,b,ret});if(p.size()>1000){cout<<"POINTS 0\n";return 0;}
    }
    double total=0;auto cases=tests(tid);
    for(auto &[s,t]:cases){
        string cur=s+"S"+t;int L=cur.size(),C=max(2*L*L,50);long long E=0;bool bad=false,finished=false;
        while(true){
            bool executed=false;
            for(auto &in:p){size_t at=cur.find(in.a);if(at==string::npos)continue;E++;executed=true;
                if(in.ret){cur=in.b;finished=true;}else cur.replace(at,in.a.size(),in.b);
                if((int)cur.size()>2*(2*L+10)){bad=true;}break;
            }
            if(bad||E>2LL*C){bad=true;break;}if(finished||!executed)break;
        }
        bool expected=s.find(t)!=string::npos;if(bad||cur!=(expected?"1":"0"))continue;
        if(E==0){total+=100;continue;}double low=60*max(0.0,(2.0*C-E)/C);total+=low<=60?low:min(100.0,60+log(double(C)/E));
    }
    cout<<setprecision(12)<<"POINTS "<<total/cases.size()<<"\n";
}
