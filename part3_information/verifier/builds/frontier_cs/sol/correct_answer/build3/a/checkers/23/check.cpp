#include <bits/stdc++.h>
using namespace std;
struct Rule{string a,b;bool ret;};
uint64_t state;
uint64_t rng(){state+=0x9e3779b97f4a7c15ULL;uint64_t z=state;z=(z^(z>>30))*0xbf58476d1ce4e5b9ULL;z=(z^(z>>27))*0x94d049bb133111ebULL;return z^(z>>31);}
string randomabc(int n){string s;for(int i=0;i<n;i++)s+='a'+rng()%3;return s;}
double score(int E,int C){if(E==0)return 100.;double L=60*max(0.,(2.*C-E)/C);return L<=60?L:min(100.,60+log(double(C)/E));}
int main(int argc,char**argv){
 auto bad=[](){puts("POINTS 0");return 0;};if(argc!=4)return bad();
 ifstream in(argv[1]);long long tid;if(!(in>>tid))return bad();state=uint64_t(tid)^0x123456789abcdef0ULL;
 ifstream f(argv[2],ios::binary);if(!f)return bad();f.seekg(0,ios::end);if(f.tellg()>100000)return bad();f.seekg(0);vector<Rule> rules;string line;size_t bytes=0;
 while(getline(f,line)){
   bytes+=line.size()+1;if(bytes>100000||rules.size()>=1000)return bad();
   if(!line.empty()&&line.back()=='\r')line.pop_back();
   auto eq=line.find('=');if(eq==string::npos||line.find('=',eq+1)!=string::npos)return bad();
   string a=line.substr(0,eq),b=line.substr(eq+1);bool ret=false;
   if(b.rfind("(return)",0)==0){b=b.substr(8);ret=true;}
   if(a.size()>3||b.size()>3)return bad();
   for(char c:a+b)if(!isalnum((unsigned char)c))return bad();
   rules.push_back({a,b,ret});
 }
 if(rules.empty())return bad();
 vector<pair<string,string>> tests;
 // Fixed cases cover all one-letter words, repeated letters, overlap, and absent patterns.
 for(int u=0;u<3;u++)for(int v=0;v<3;v++){string s(1,'a'+u),t(1,'a'+v);tests.push_back({s,t});}
 tests.push_back({"abababa","baba"});tests.push_back({"aaaaab","aaab"});tests.push_back({"abcabc","cab"});
 tests.push_back({"abccba","bbb"});tests.push_back({"cccccc","ccc"});tests.push_back({"abc","abca"});
 for(int i=0;i<14;i++){
   int slen=4+rng()%45;string s=randomabc(slen),t;
   if(i%2==0){int len=1+rng()%min(12,slen);int start=rng()%(slen-len+1);t=s.substr(start,len);}
   else{int len=1+rng()%16;t=randomabc(len);}
   tests.push_back({s,t});
 }
 double total=0;
 for(auto [s,t]:tests){
   string cur=s+'S'+t;int L=cur.size(),C=max(2*L*L,50),maxexec=2*C,maxlen=2*(2*L+10);int E=0;bool halted=false;
   while(E<=maxexec){
     bool found=false;
     for(const auto &r:rules){auto p=cur.find(r.a);if(p==string::npos)continue;found=true;E++;
       if(E>maxexec)return bad();
       if(r.ret){cur=r.b;halted=true;}
       else cur.replace(p,r.a.size(),r.b);
       if((int)cur.size()>maxlen)return bad();
       break;
     }
     if(halted||!found)break;
   }
   bool answer=s.find(t)!=string::npos;
   if(cur!=(answer?"1":"0"))return bad();
   total+=score(E,C);
 }
 printf("POINTS %.12f\n",total/tests.size());
}
