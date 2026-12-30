#pragma once
#include <bits/stdc++.h>
using namespace std;
struct Reader {
 string s; size_t p=0; bool ok=true;
 Reader(const char* path,size_t cap=64000000){ifstream f(path,ios::binary); if(!f){ok=false;return;} f.seekg(0,ios::end);auto length=f.tellg();if(length<0||(unsigned long long)length>cap){ok=false;return;}f.seekg(0);s.resize((size_t)length);if(length>0){f.read(s.data(),length);if(!f)ok=false;}}
 bool token(string& t){if(!ok)return false;while(p<s.size()&&isspace((unsigned char)s[p]))++p;if(p==s.size())return false;size_t q=p;while(p<s.size()&&!isspace((unsigned char)s[p]))++p;t=s.substr(q,p-q);return true;}
 bool integer(long long& v){string t;if(!token(t)||t.size()>20||t.empty())return false;size_t i=0;bool neg=false;if(t[0]=='-'||t[0]=='+'){neg=t[0]=='-';i++;}if(i==t.size())return false;__int128 x=0;for(;i<t.size();i++){if(t[i]<'0'||t[i]>'9')return false;x=x*10+t[i]-'0';if(x>(__int128)LLONG_MAX)return false;}v=neg?-(long long)x:(long long)x;return true;}
 bool real(double& v){string t;if(!token(t)||t.size()>100)return false;char* e;errno=0;v=strtod(t.c_str(),&e);return e==t.c_str()+t.size()&&isfinite(v)&&errno!=ERANGE;}
 bool end(){while(p<s.size()&&isspace((unsigned char)s[p]))++p;return p==s.size();}
};
inline void result(double p){if(!isfinite(p))p=0;cout<<setprecision(12)<<"POINTS "<<clamp(p,0.0,100.0)<<'\n';}
inline double maxscore(double x,double a){if(a<=0)return 0;double l=60*x/a;return l<=60?max(0.0,l):min(100.0,60+log(x/a));}
inline double minscore(double x,double a){if(x==0)return 100;if(a<=0)return 0;double l=60*a/x;return l<=60?max(0.0,l):min(100.0,60+log(a/x));}
