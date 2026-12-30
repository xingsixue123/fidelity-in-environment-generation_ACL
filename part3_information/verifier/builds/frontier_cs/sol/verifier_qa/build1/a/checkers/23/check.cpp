#include "../common.hpp"
struct Rule{string a,b;bool ret;};
struct Node{array<int,128> to;int rule=-1;Node(){to.fill(-1);}};
static uint64_t rngstate;
static uint64_t rnd(){rngstate+=0x9e3779b97f4a7c15ULL;uint64_t z=rngstate;z=(z^(z>>30))*0xbf58476d1ce4e5b9ULL;z=(z^(z>>27))*0x94d049bb133111ebULL;return z^(z>>31);}
static string letters(int n){string s;for(int i=0;i<n;i++)s+=char('a'+rnd()%3);return s;}
struct Checker{
 vector<Rule> rules;vector<Node> trie;double sum=0;long long cases=0;clock_t started=clock();
 Checker(){trie.emplace_back();}
 bool parse(const char* path){ifstream f(path,ios::binary|ios::ate);if(!f||f.tellg()>64000)return false;f.seekg(0);string line;size_t bytes=0;while(getline(f,line)){bytes+=line.size()+1;if(bytes>64000)return false;if(!line.empty()&&line.back()=='\r')line.pop_back();if(line.empty()||rules.size()>=1000)return false;size_t eq=line.find('=');if(eq==string::npos||line.find('=',eq+1)!=string::npos)return false;string lhs=line.substr(0,eq),rhs=line.substr(eq+1);bool ret=false;if(rhs.rfind("(return)",0)==0){ret=true;rhs.erase(0,8);}if(lhs.size()>3||rhs.size()>3)return false;for(char c:lhs+rhs)if(!isalnum((unsigned char)c)||!(c>='a'&&c<='z'||c>='A'&&c<='Z'||c>='0'&&c<='9'))return false;rules.push_back({lhs,rhs,ret});int node=0;for(unsigned char c:lhs){if(c>=128)return false;if(trie[node].to[c]<0){int id=trie.size();trie[node].to[c]=id;trie.emplace_back();}node=trie[node].to[c];}if(trie[node].rule<0)trie[node].rule=rules.size()-1;}
 return !rules.empty();}
 int findrule(const string& s,size_t &pos){int best=trie[0].rule;pos=0;if(best==0)return 0;for(size_t i=0;i<s.size();i++){int node=0;for(size_t j=i;j<s.size()&&j<i+3;j++){unsigned char c=s[j];if(c>=128||trie[node].to[c]<0)break;node=trie[node].to[c];int r=trie[node].rule;if(r>=0&&(best<0||r<best)){best=r;pos=i;if(best==0)return 0;}}}return best;}
 bool one(const string& s,const string& t){if((cases&255)==0&&double(clock()-started)/CLOCKS_PER_SEC>9)return false;string cur=s+"S"+t;long long L=cur.size(),C=max(2*L*L,50LL),limit=2*C,lengthlimit=2*(2*L+10);long long exec=0;while(true){if((exec&1023)==0&&double(clock()-started)/CLOCKS_PER_SEC>9)return false;size_t pos=0;int z=findrule(cur,pos);if(z<0)break;if(exec>=limit)return false;exec++;auto &r=rules[z];if(r.ret){cur=r.b;break;}cur.replace(pos,r.a.size(),r.b);if(cur.size()>(size_t)lengthlimit)return false;}if(cur!=(s.find(t)!=string::npos?"1":"0"))return false;double x=exec,low=60*max(0.0,(2*C-x)/C);sum+=(x==0?100:low<=60?low:min(100.0,60+log(C/x)));cases++;return true;}
};
int main(int argc,char**argv){double ans=0;try{if(argc<3)throw 1;Checker c;if(!c.parse(argv[2]))throw 1;ifstream in(argv[1]);long long tid;if(!(in>>tid))throw 1;int fam=tid%100;rngstate=uint64_t(tid/100)^0x123456789ABCDEFULL;
 if(fam==1){vector<pair<string,string>> p={{"abcabc","abc"},{"abc","bca"},{"aaaa","aa"},{"abca","ccc"}};for(auto &z:p)if(!c.one(z.first,z.second))throw 1;}
 else if(fam==2){for(int i=0;i<100;i++){string s=letters(10);int l=rnd()%10;int r=l+1+rnd()%(10-l);string t=s.substr(l,r-l);if(rnd()%10<6){int j=rnd()%t.size();char old=t[j];t[j]=char('a'+((old-'a'+1+rnd()%2)%3));}if(!c.one(s,t))throw 1;}}
 else if(fam==3||fam==4){for(int i=0;i<100;i++){string s=letters(10);int len=1+rnd()%10;string t=fam==3?s.substr(10-len):s.substr(0,len);if(rnd()%10<5)t=fam==3?letters(1+rnd()%10)+t:t+letters(1+rnd()%10);if(!c.one(s,t))throw 1;}}
 else if(fam==5){string s=string(99,'c')+"a";if(!c.one(s,string(9,'c')+"b")||!c.one(s,string(9,'c')+"a"))throw 1;}
 else if(fam==6){string s=string(599,'c')+"a";if(!c.one(s,string(99,'c')+"b"))throw 1;s=letters(500);if(!c.one(s,s.substr(125,250)))throw 1;}
 else if(fam>=7&&fam<=16){vector<string> words;for(int len=1;len<=6;len++){int cnt=1;for(int i=0;i<len;i++)cnt*=3;for(int mask=0;mask<cnt;mask++){int x=mask;string s(len,'a');for(int i=len-1;i>=0;i--){s[i]=char('a'+x%3);x/=3;}words.push_back(s);}}long long all=1LL*words.size()*words.size(),start=(fam-7)*all/10,end=(fam-6)*all/10;for(long long z=start;z<end;z++)if(!c.one(words[z/words.size()],words[z%words.size()]))throw 1;}
 else throw 1;ans=c.sum/c.cases;
}catch(...){ans=0;}result(ans);}
