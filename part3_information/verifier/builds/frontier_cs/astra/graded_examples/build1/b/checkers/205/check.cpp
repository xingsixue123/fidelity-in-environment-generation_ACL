#include "common.hpp"
// Implicit randomized treap, with prefix minima to locate a matching ')'.
struct Rope{
 struct Node{int l=0,r=0,size=1,sum=0,low=0,v=0;uint64_t priority=0;};
 vector<Node> t;int root=0;mt19937_64 rng;
 Rope(const string&s):rng(chrono::steady_clock::now().time_since_epoch().count()){t.reserve(s.size()+5);t.push_back({});t[0].size=0;for(char c:s)root=merge(root,node(c));}
 int size(int x)const{return t[x].size;}
 int node(char c){Node a;a.v=c=='('?1:-1;a.sum=a.v;a.low=min(0,a.v);a.priority=rng();t.push_back(a);return t.size()-1;}
 void pull(int x){auto &a=t[x];a.size=1+size(a.l)+size(a.r);a.sum=t[a.l].sum+a.v+t[a.r].sum;a.low=min({0,t[a.l].low,t[a.l].sum+a.v+t[a.r].low});}
 int merge(int a,int b){if(!a||!b)return a?a:b;if(t[a].priority>t[b].priority){t[a].r=merge(t[a].r,b);pull(a);return a;}t[b].l=merge(a,t[b].l);pull(b);return b;}
 void split(int x,int k,int&a,int&b){if(!x){a=b=0;return;}int l=size(t[x].l);if(k<=l){b=x;split(t[x].l,k,a,t[x].l);pull(b);}else{a=x;split(t[x].r,k-l-1,t[x].r,b);pull(a);}}
 int at(int k)const{require(k>=0&&k<size(root));int x=root;while(x){int l=size(t[x].l);if(k==l)return t[x].v;if(k<l)x=t[x].l;else{k-=l+1;x=t[x].r;}}throw Rejected();}
 int first(int x,int target)const{require(x&&t[x].low<=target);int l=t[x].l;if(l&&t[l].low<=target)return first(l,target);int z=t[l].sum+t[x].v;if(z<=target)return size(l);return size(l)+1+first(t[x].r,target-z);}
 int close(int k){require(at(k)==1);int a,b;split(root,k+1,a,b);require(b&&t[b].low<=-1);int ans=k+1+first(b,-1);root=merge(a,b);return ans;}
 void move(int from,int to){int a,b,c,d;split(root,from,a,b);split(b,1,c,d);root=merge(a,d);split(root,to,a,b);root=merge(merge(a,c),b);}
 void insert(int k){int a,b;split(root,k,a,b);int c=node('('),d=node(')');root=merge(merge(a,merge(c,d)),b);}
 void erase(int k){int a,b,c,d;split(root,k,a,b);split(b,2,c,d);root=merge(a,d);}
 void append(int x,string&s)const{if(!x)return;append(t[x].l,s);s.push_back(t[x].v==1?'(':')');append(t[x].r,s);}
 string str()const{string s;s.reserve(size(root));append(root,s);return s;}
};
int main(int argc,char**argv){return checked_main(argc,argv,[](char**p){
 Reader in(p[1]),out(p[2]);int n=in.bounded(1,100000);string a=in.token(200000),b=in.token(200000);require(a.size()==2U*n&&b.size()==2U*n);int Q=out.bounded(0,3*n);Rope s(a);int inserted=0,removed=0;
 for(int i=0;i<Q;i++){
  int op=out.bounded(1,6),x=out.bounded(0,s.size(s.root));
  if(op==5){require(++inserted<=2);s.insert(x);continue;}
  if(op==6){require(++removed<=2&&s.at(x)==1&&s.at(x+1)==-1);s.erase(x);continue;}
  require(s.at(x)==1);
  if(op==1){require(s.at(x+1)==1&&s.at(x+2)==1);int j=s.close(x+1);s.move(x,j);}
  if(op==2){require(s.at(x+1)==1);int j=s.close(x+1)+1;require(s.at(j)==1);int k=s.close(j);s.move(j,k);}
  if(op==3){int j=s.close(x)+1;require(s.at(j)==1&&s.at(j+1)==1);int k=s.close(j+1);s.move(j,x);s.move(j+1,k);}
  if(op==4){int j=s.close(x)+1;require(s.at(j)==1);int k=s.close(j)+1;require(s.at(k)==1);s.move(j,x);}
 }
 out.end();require(s.str()==b);if(Q==0)return 100.0;double low=60*max(0.0,(3.0*n-Q)/(1.1*n));return low<=60?low:upper(1.9*n/Q);
 });}
