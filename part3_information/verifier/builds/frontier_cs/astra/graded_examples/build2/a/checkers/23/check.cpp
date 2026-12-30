#include "common.h"
struct Rule{string l,r;bool ret;};
int chr(char c){if(c>='a'&&c<='z')return c-'a'+1;if(c>='A'&&c<='Z')return c-'A'+27;if(c>='0'&&c<='9')return c-'0'+53;throw Invalid();}
struct Interpreter{
 static constexpr int INF=1000000;
 struct Node{int l=0,r=0,p=0,prev=0,next=0,size=1,val=INF,mn=INF;unsigned pri=0;char c=0;};
 vector<Node> t;vector<int> spare;const vector<Rule>& rules;vector<int> match;int empty=INF,root=0,length=0;unsigned rng=987123891;clock_t start;
 Interpreter(const vector<Rule>& r):rules(r),match(64*64*64,INF),start(clock()){
  for(int i=(int)r.size()-1;i>=0;i--){if(r[i].l.empty()){empty=i;continue;}int key=0;for(char c:r[i].l)key=key*64+chr(c);match[key]=i;}
  t.push_back(Node());t[0].size=0;
 }
 int size(int x){return t[x].size;}
 void pull(int x){if(!x)return;t[x].size=1+size(t[x].l)+size(t[x].r);t[x].mn=min({t[x].val,t[t[x].l].mn,t[t[x].r].mn});if(t[x].l)t[t[x].l].p=x;if(t[x].r)t[t[x].r].p=x;}
 int merge(int a,int b){if(!a){if(b)t[b].p=0;return b;}if(!b){t[a].p=0;return a;}if(t[a].pri<t[b].pri){t[a].r=merge(t[a].r,b);pull(a);t[a].p=0;return a;}t[b].l=merge(a,t[b].l);pull(b);t[b].p=0;return b;}
 pair<int,int> split(int x,int count){if(!x)return {0,0};if(size(t[x].l)>=count){auto [a,b]=split(t[x].l,count);t[x].l=b;pull(x);t[x].p=0;return {a,x};}auto [a,b]=split(t[x].r,count-size(t[x].l)-1);t[x].r=a;pull(x);t[x].p=0;return {x,b};}
 int create(char c){int id;if(spare.empty()){id=t.size();t.emplace_back();}else{id=spare.back();spare.pop_back();t[id]=Node();}rng^=rng<<13;rng^=rng>>17;rng^=rng<<5;t[id].pri=rng;t[id].c=c;return id;}
 int value(int id){int ans=INF,key=0;for(int j=id,k=0;j&&k<3;j=t[j].next,k++){key=key*64+chr(t[j].c);ans=min(ans,match[key]);}return ans;}
 void refresh(int id){if(!id)return;t[id].val=value(id);while(id){pull(id);id=t[id].p;}}
 int first(int x){if(!x)return 0;while(t[x].l)x=t[x].l;return x;}
 int last(int x){if(!x)return 0;while(t[x].r)x=t[x].r;return x;}
 int rank(int id){int r=size(t[id].l);while(t[id].p){int p=t[id].p;if(t[p].r==id)r+=size(t[p].l)+1;id=p;}return r;}
 int leftmost(int rule){int x=root;while(x){if(t[t[x].l].mn==rule){x=t[x].l;continue;}if(t[x].val==rule)return x;x=t[x].r;}throw Invalid();}
 string current(){string s;for(int x=first(root);x;x=t[x].next)s+=t[x].c;return s;}
 pair<string,int> run(const string& initial){
  t.resize(1);t[0]=Node();t[0].size=0;spare.clear();root=0;length=initial.size();int prev=0;
  for(char c:initial){int x=create(c);t[x].prev=prev;if(prev)t[prev].next=x;prev=x;}
  for(int x=1;x<(int)t.size();x++){t[x].val=value(x);t[x].mn=t[x].val;root=merge(root,x);}
  int C=max(2*length*length,50),maxlen=4*length+20;
  for(int steps=0;;steps++){
   if((steps&4095)==0)require((double)(clock()-start)/CLOCKS_PER_SEC<8.5);
   int ri=min(empty,t[root].mn);if(ri==INF)return {current(),steps};require(steps<2*C);const auto &r=rules[ri];
   if(r.ret)return {r.r,steps+1};require(r.l!=r.r);int pos=r.l.empty()?0:rank(leftmost(ri));
   auto [left,rest]=split(root,pos);auto [mid,right]=split(rest,r.l.size());int before=last(left),after=first(right);
   vector<int> removed;for(int x=first(mid),k=0;k<(int)r.l.size();k++){require(x);removed.push_back(x);x=t[x].next;}
   for(int x:removed)spare.push_back(x);
   int middle=0,prev=before;vector<int> added;
   for(char c:r.r){int x=create(c);t[x].prev=prev;if(prev)t[prev].next=x;prev=x;added.push_back(x);}
   if(prev)t[prev].next=after;if(after)t[after].prev=prev;
   for(int x:added){t[x].val=value(x);t[x].mn=t[x].val;middle=merge(middle,x);}
   refresh(before);if(before)refresh(t[before].prev);
   root=merge(left,merge(middle,right));length+=int(r.r.size())-int(r.l.size());require(length<=maxlen);
  }
 }
};
int main(int argc,char**argv){return guarded(argc,argv,[](char**a)->long double{
 Reader in(a[1]),out(a[2],1024*1024),ref(a[3]);in.integer(0,2000000000);vector<Rule> rules;string s;
 while(out.line(s,32)){if(s.empty())continue;require(rules.size()<1000);size_t eq=s.find('=');require(eq!=string::npos&&s.find('=',eq+1)==string::npos);string l=s.substr(0,eq),r=s.substr(eq+1);bool ret=r.rfind("(return)",0)==0;if(ret)r=r.substr(8);require(l.size()<=3&&r.size()<=3);for(char c:l)chr(c);for(char c:r)chr(c);rules.push_back({l,r,ret});}
 int cases=ref.integer(1,10000);Interpreter engine(rules);long double total=0;
 for(int i=0;i<cases;i++){string text=ref.token(1000);size_t p=text.find('S');require(p>0&&p+1<text.size()&&text.find('S',p+1)==string::npos);string ss=text.substr(0,p),tt=text.substr(p+1);for(char c:ss+tt)require(c>='a'&&c<='c');string expected=ss.find(tt)!=string::npos?"1":"0";auto [answer,E]=engine.run(text);require(answer==expected);long double C=max(2*(int)text.size()*(int)text.size(),50);total+=score_min(E,C,60*max(0.L,2-E/C));}
 return total/cases;
 });}
