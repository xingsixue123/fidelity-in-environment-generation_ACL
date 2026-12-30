#include <bits/stdc++.h>
using namespace std;
struct Rule{string a,b;bool ret;};
bool validchars(const string&s){for(unsigned char c:s)if(!((c>='a'&&c<='z')||(c>='A'&&c<='Z')||(c>='0'&&c<='9')))return false;return true;}
static double score(long long e,long long C){
 if(e==0)return 100;
 double low=60.0*max(0.0,(2.0*C-e)/C);
 return low<=60?low:min(100.0,60+log((double)C/e));
}
double solve(const char* in,const char* out){
 try{if(filesystem::file_size(out)>1000000)return 0;}catch(...){return 0;}
 ifstream fi(in);uint64_t tid;if(!(fi>>tid))return 0;
 ifstream fo(out,ios::binary);vector<Rule> rules;string line;
 while(getline(fo,line)){
  if(!line.empty()&&line.back()=='\r')line.pop_back();
  if(rules.size()>=1000)return 0;
  auto eq=line.find('=');if(eq==string::npos||line.find('=',eq+1)!=string::npos)return 0;
  string a=line.substr(0,eq),b=line.substr(eq+1);bool ret=false;
  if(b.rfind("(return)",0)==0){ret=true;b.erase(0,8);}
  if(a.size()>3||b.size()>3||!validchars(a)||!validchars(b))return 0;
  rules.push_back({a,b,ret});
 }
 if(rules.empty())return 0;
 vector<pair<string,string>> cases={
  {"a","a"},{"a","b"},{"abc","bc"},{"abc","ca"},
  {"aaaa","aaa"},{"ababab","bab"},{"aaaa","ab"},
  {"cabac","aba"},{"abc","abc"},{"c","cc"}
 };
 mt19937 gen((uint32_t)(tid^(tid>>32)));
 auto randomstr=[&](int len){string s;for(int i=0;i<len;i++)s.push_back("abc"[gen()%3]);return s;};
 for(int i=0;i<10;i++){
  int slen=i==9?970:(i<4?2+gen()%30:100+gen()%700);
  string s=randomstr(slen),t;
  if(i%2==0){int len=1+gen()%min(20,slen);int start=gen()%(slen-len+1);t=s.substr(start,len);}
  else {int len=i<4?slen+1:20;do{t=randomstr(len);}while(s.find(t)!=string::npos);}
  if(s.size()+1+t.size()<=1000)cases.push_back({s,t});
 }
 auto begin=chrono::steady_clock::now();
 double total=0;
 for(auto &[s,t]:cases){
  string state=s+"S"+t,answer=s.find(t)!=string::npos?"1":"0";
  int L=state.size();long long C=max(2LL*L*L,50LL),limit=2*C;
  int lengthlimit=2*(2*L+10);long long steps=0;bool halted=false;
  while(true){
   if((steps&1023)==0&&chrono::duration<double>(chrono::steady_clock::now()-begin).count()>7)return 0;
   bool did=false;
   for(const auto&r:rules){
    size_t p=state.find(r.a);
    if(p==string::npos)continue;
    if(steps>=limit)return 0;
    steps++;did=true;
    if(r.ret){state=r.b;halted=true;}
    else state.replace(p,r.a.size(),r.b);
    if(state.size()>(size_t)lengthlimit)return 0;
    break;
   }
   if(halted||!did)break;
  }
  if(state!=answer)return 0;
  total+=score(steps,C);
 }
 return total/cases.size();
}
int main(int argc,char**argv){double p=0;if(argc>=3)try{p=solve(argv[1],argv[2]);}catch(...){}cout<<"POINTS "<<setprecision(15)<<p<<'\n';}
