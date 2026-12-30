#include "../common.hpp"
struct Rule{string left,right;bool ret;};
static bool word(const string& s){for(char c:s)if(!isalnum((unsigned char)c))return false;return true;}
static vector<string> cases(uint64_t seed){
 vector<string> a={"aSa","aSb","abSab","abSba","abcSc","cbaSabc","aaaSaa","abcSabc","abaSbab","ccabScc","abcaSbca","abcabcSbcab"};
 auto next=[&](){seed+=0x9e3779b97f4a7c15ULL;uint64_t z=seed;z=(z^(z>>30))*0xbf58476d1ce4e5b9ULL;z=(z^(z>>27))*0x94d049bb133111ebULL;return z^(z>>31);};
 while(a.size()<20){int ls=2+next()%20,lt=1+next()%min(12,ls+3);string s,t;for(int i=0;i<ls;i++)s+='a'+next()%3;for(int i=0;i<lt;i++)t+='a'+next()%3;if(a.size()%2==0&&lt<=ls){int pos=next()%(ls-lt+1);t=s.substr(pos,lt);}a.push_back(s+"S"+t);}
 return a;
}
int main(int argc,char**argv){try{if(argc!=4)throw 1;Reader in(argv[1],100),out(argv[2],20000);long long tid;if(!in.integer(tid))throw 1;vector<Rule> rules;size_t p=0;while(p<out.s.size()){size_t e=out.s.find('\n',p);if(e==string::npos)e=out.s.size();string line=out.s.substr(p,e-p);p=e<out.s.size()?e+1:e;if(!line.empty()&&line.back()=='\r')line.pop_back();if(line.empty())throw 1;size_t eq=line.find('=');if(eq==string::npos||line.find('=',eq+1)!=string::npos)throw 1;string lhs=line.substr(0,eq),rhs=line.substr(eq+1);bool ret=false;if(rhs.rfind("(return)",0)==0){ret=true;rhs.erase(0,8);}if(lhs.size()>3||rhs.size()>3||!word(lhs)||!word(rhs))throw 1;rules.push_back({lhs,rhs,ret});if(rules.size()>1000)throw 1;}
 if(rules.empty())throw 1;double total=0;for(string s:cases((uint64_t)tid)){int L=s.size();string orig=s;int C=max(2*L*L,50),E=0;bool done=false;while(!done){int match=-1;size_t at=0;for(size_t i=0;i<rules.size();i++){at=s.find(rules[i].left);if(at!=string::npos){match=i;break;}}if(match<0)break;if(E>=2*C)throw 1;Rule &r=rules[match];E++;if(r.ret){s=r.right;done=true;}else s.replace(at,r.left.size(),r.right);if(s.size()>(size_t)(4*L+20))throw 1;}
 size_t sep=orig.find('S');bool hit=orig.substr(0,sep).find(orig.substr(sep+1))!=string::npos;if(s!=(hit?"1":"0"))throw 1;double low=60*max(0.0,(2.0*C-E)/C);total+=minimize(E,C,low);}
 points(total/20);
 }catch(...){points(0);}}
