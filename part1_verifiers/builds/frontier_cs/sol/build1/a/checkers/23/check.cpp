#include <bits/stdc++.h>
using namespace std;
struct Rule{string lhs,rhs;bool ret;};
int code(char c){if(c>='a'&&c<='z')return c-'a'+1;if(c>='A'&&c<='Z')return c-'A'+27;if(c>='0'&&c<='9')return c-'0'+53;return 0;}
int key(const string &s){int k=0;for(char c:s)k=k*64+code(c);return k;}
struct RNG{uint64_t x;uint64_t next(){x+=0x9e3779b97f4a7c15ULL;uint64_t z=x;z=(z^(z>>30))*0xbf58476d1ce4e5b9ULL;z=(z^(z>>27))*0x94d049bb133111ebULL;return z^(z>>31);}int range(int n){return next()%n;}};
bool run(string s,bool expected,const vector<Rule>&rules,const unordered_map<int,int>&ids,int empty,int &executed,chrono::steady_clock::time_point deadline,bool &timed){
 int L=s.size(),C=max(2*L*L,50),maxsteps=2*C,maxlen=4*L+20;executed=0;
 while(true){
   if((executed&255)==0&&chrono::steady_clock::now()>deadline){timed=true;return false;}
   int best=empty,pos=0;
   for(int i=0;i<(int)s.size();i++){
     int k=0;
     for(int j=0;j<3&&i+j<(int)s.size();j++){
       k=k*64+code(s[i+j]);
       auto it=ids.find(k);
       if(it!=ids.end()&&it->second<best){best=it->second;pos=i;}
     }
   }
   if(best==(int)rules.size())break;
   if(++executed>maxsteps)return false;
   auto &r=rules[best];
   if(r.ret){s=r.rhs;break;}
   s.replace(pos,r.lhs.size(),r.rhs);
   if((int)s.size()>maxlen)return false;
 }
 return s==(expected?"1":"0");
}
double solve(char**v){
 ifstream in(v[1]);uint64_t seed;if(!(in>>seed))return 0;
 if(filesystem::file_size(v[2])>30000)return 0;
 ifstream out(v[2]);string line;vector<Rule> rules;
 while(getline(out,line)){
   if(!line.empty()&&line.back()=='\r')line.pop_back();
   if(line.empty()||line.size()>16)return 0;
   int p=line.find('=');if(p<0||line.find('=',p+1)!=string::npos)return 0;
   string lhs=line.substr(0,p),rhs=line.substr(p+1);bool ret=false;
   if(rhs.rfind("(return)",0)==0){ret=true;rhs.erase(0,8);}
   if(lhs.size()>3||rhs.size()>3)return 0;
   for(char c:lhs+rhs)if(!code(c))return 0;
   rules.push_back({lhs,rhs,ret});if(rules.size()>1000)return 0;
 }
 unordered_map<int,int> ids;int empty=rules.size();
 for(int i=0;i<(int)rules.size();i++)if(rules[i].lhs.empty())empty=min(empty,i);else{int k=key(rules[i].lhs);if(!ids.count(k))ids[k]=i;}
 RNG rng{seed^0x5c2f19e1ULL};vector<pair<string,string>>cases;
 cases={{"a","a"},{"a","b"},{"abc","b"},{"abc","ac"},{"aaaaaa","aaa"},{"ababab","baba"},{"cabccab","abc"},{"bbbbbb","c"}};
 const int lengths[]={8,12,20,30,40,60,100,160,240,400,600,1000};
 for(int i=0;i<12;i++){
   string s(lengths[i],'a');for(char &c:s)c="abc"[rng.range(3)];
   int tlen=1+rng.range(min(24,lengths[i]));string t(tlen,'a');
   if(i%2==0){int start=rng.range(lengths[i]-tlen+1);t=s.substr(start,tlen);}
   else for(char &c:t)c="abc"[rng.range(3)];
   cases.push_back({s,t});
 }
 double total=0;auto start=chrono::steady_clock::now();
 for(auto [s,t]:cases){
   if(chrono::duration<double>(chrono::steady_clock::now()-start).count()>8.0)return 0;
   int E;string input=s+"S"+t;bool timed=false;bool ok=run(input,s.find(t)!=string::npos,rules,ids,empty,E,start+chrono::seconds(8),timed);
   if(timed)return 0;
   if(!ok)continue;
   int L=input.size(),C=max(2*L*L,50);double low=60.0*max(0.0,(2.0*C-E)/C);
   total+=E==0?100:(low<=60?low:min(100.0,60+log((double)C/E)));
 }
 return total/cases.size();
}
int main(int argc,char**argv){double p=0;try{if(argc>=4)p=solve(argv);}catch(...){}if(!isfinite(p))p=0;cout<<setprecision(12)<<"POINTS "<<clamp(p,0.0,100.0)<<'\n';}
