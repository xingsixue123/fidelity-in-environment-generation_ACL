#include <bits/stdc++.h>
using namespace std;
struct Rule {string l,r;bool ret;};
static bool word(const string&s){for(unsigned char c:s)if(!isalnum(c))return false;return true;}
static double points(int x,int C){if(x==0)return 100;double low=60.0*max(0.0,(2.0*C-x)/C);return low<=60?low:min(100.0,60+log(double(C)/x));}
int main(int argc,char**argv){
    if(argc<4){cout<<"POINTS 0\n";return 0;}
    ifstream in(argv[1]);long long tid;if(!(in>>tid))return 1;
    ifstream file(argv[2],ios::binary);file.seekg(0,ios::end);
    if(file.tellg()>200000){cout<<"POINTS 0\n";return 0;}
    file.seekg(0);string raw((istreambuf_iterator<char>(file)),{});
    if(!raw.empty()&&raw.back()=='\n')raw.pop_back();
    if(!raw.empty()&&raw.back()=='\n'){cout<<"POINTS 0\n";return 0;}
    vector<Rule>rules;istringstream lines(raw);string line;
    while(getline(lines,line)){
        if(!line.empty()&&line.back()=='\r')line.pop_back();
        if(line.empty()||count(line.begin(),line.end(),'=')!=1){cout<<"POINTS 0\n";return 0;}
        size_t eq=line.find('=');string l=line.substr(0,eq),r=line.substr(eq+1);bool ret=false;
        if(r.rfind("(return)",0)==0){ret=true;r.erase(0,8);}
        if(l.size()>3||r.size()>3||!word(l)||!word(r)){cout<<"POINTS 0\n";return 0;}
        rules.push_back({l,r,ret});if(rules.size()>1000){cout<<"POINTS 0\n";return 0;}
    }
    if(rules.empty()){cout<<"POINTS 0\n";return 0;}
    unordered_map<string,int>first;first.reserve(rules.size()*2);
    for(int i=0;i<(int)rules.size();i++)if(!first.count(rules[i].l))first[rules[i].l]=i;
    vector<pair<string,string>>tests;int family=tid%100;
    if(family>=10 && family<=19){
        vector<string>str;
        for(int len=1;len<=6;len++){int count=1;for(int i=0;i<len;i++)count*=3;
            for(int v=0;v<count;v++){int x=v;string s(len,'a');for(int i=len-1;i>=0;i--){s[i]='a'+x%3;x/=3;}str.push_back(s);}
        }
        long long total=1LL*str.size()*str.size();long long lo=total*(family-10)/10,hi=total*(family-9)/10;
        tests.reserve(hi-lo);
        for(long long p=lo;p<hi;p++)tests.push_back({str[p/str.size()],str[p%str.size()]});
    } else if(family==8){tests={{string(99,'c')+"a",string(9,'c')+"b"},{string(99,'c')+"a",string(9,'c')+"a"}};}
    else if(family==9){
        mt19937 gen(uint32_t(tid/100));string s(500,'a');for(char &c:s)c='a'+gen()%3;
        tests={{string(599,'c')+"a",string(99,'c')+"b"},{s,s.substr(125,250)}};
    } else if(family>=5&&family<=7){
        mt19937 gen(uint32_t(tid/100));
        for(int i=0;i<100;i++){
            string s(10,'a');for(char &c:s)c='a'+gen()%3;
            string t;
            if(family==5){int l=gen()%10,r=l+1+gen()%(10-l);t=s.substr(l,r-l);if(gen()%10<6){int j=gen()%t.size();t[j]='a'+(t[j]-'a'+1+gen()%2)%3;}}
            else {int slen=1+gen()%10,tlen=1+gen()%10;
                if(family==6){t=s.substr(10-tlen);s=s.substr(10-slen);}
                else {t=s.substr(0,tlen);s=s.substr(0,slen);}
            }
            tests.push_back({s,t});
        }
    } else {
        const vector<pair<string,string>>small={{"ababa","aba"},{"abc","ac"},{"a","a"},{"abc","bca"}};
        tests.push_back(small[(family-1+4)%4]);
    }
    auto started=chrono::steady_clock::now();double sum=0;int checked=0;
    for(auto &[s,t]:tests){
        if((checked++ & 255)==0 && chrono::duration<double>(chrono::steady_clock::now()-started).count()>8.5){cout<<"POINTS 0\n";return 0;}
        string cur=s+"S"+t;int L=cur.size(),C=max(2*L*L,50),steps=0;bool ended=false;
        while(true){
            if((steps&1023)==0 && chrono::duration<double>(chrono::steady_clock::now()-started).count()>8.5){cout<<"POINTS 0\n";return 0;}
            int chosen=INT_MAX;size_t pos=0;
            auto it=first.find("");if(it!=first.end())chosen=it->second;
            for(size_t p=0;p<cur.size();p++){
                for(int len=1;len<=3&&p+len<=cur.size();len++){
                    auto jt=first.find(cur.substr(p,len));
                    if(jt!=first.end()&&jt->second<chosen){chosen=jt->second;pos=p;}
                }
            }
            if(chosen==INT_MAX)break;
            if(++steps>2*C){cout<<"POINTS 0\n";return 0;}
            const auto&r=rules[chosen];
            if(r.ret){cur=r.r;ended=true;break;}
            cur.replace(pos,r.l.size(),r.r);
            if(cur.size()>size_t(2*(2*L+10))){cout<<"POINTS 0\n";return 0;}
        }
        string expected=s.find(t)!=string::npos?"1":"0";
        if(cur!=expected){cout<<"POINTS 0\n";return 0;}
        sum+=points(steps,C);
    }
    cout<<fixed<<setprecision(12)<<"POINTS "<<(tests.empty()?0:sum/tests.size())<<'\n';
}
