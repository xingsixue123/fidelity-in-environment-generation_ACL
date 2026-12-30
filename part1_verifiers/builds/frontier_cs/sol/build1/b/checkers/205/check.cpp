#include "../common.h"
struct Node{int l=0,r=0,sz=1,sum=0,mn=0;uint32_t priority=0;char ch=0;};
vector<Node> t(1);
uint32_t seedval=712367821;
uint32_t rnd(){seedval^=seedval<<13;seedval^=seedval>>17;seedval^=seedval<<5;return seedval;}
int size(int v){return v?t[v].sz:0;}
int sum(int v){return v?t[v].sum:0;}
int mn(int v){return v?t[v].mn:0;}
int make(char c){Node q;q.ch=c;q.priority=rnd();q.sum=(c=='('?1:-1);q.mn=min(0,q.sum);t.push_back(q);return (int)t.size()-1;}
void pull(int v){
 int l=t[v].l,r=t[v].r,z=t[v].ch=='('?1:-1;
 t[v].sz=1+size(l)+size(r);t[v].sum=sum(l)+z+sum(r);
 t[v].mn=min({0,mn(l),sum(l)+z,sum(l)+z+mn(r)});
}
int merge(int a,int b){
 if(!a)return b;if(!b)return a;
 if(t[a].priority>t[b].priority){t[a].r=merge(t[a].r,b);pull(a);return a;}
 t[b].l=merge(a,t[b].l);pull(b);return b;
}
void split(int v,int k,int&a,int&b){
 if(!v){a=b=0;return;}
 if(size(t[v].l)>=k){split(t[v].l,k,a,t[v].l);b=v;pull(b);}
 else{split(t[v].r,k-size(t[v].l)-1,t[v].r,b);a=v;pull(a);}
}
char at(int v,int k){
 while(v){int l=size(t[v].l);if(k<l)v=t[v].l;else if(k==l)return t[v].ch;else{k-=l+1;v=t[v].r;}}
 reject();
}
int firstnegative(int v){
 int pos=0,acc=0;
 while(v){int l=t[v].l;
  if(l&&acc+mn(l)<0){v=l;continue;}
  pos+=size(l);acc+=sum(l);acc+=t[v].ch=='('?1:-1;
  if(acc<0)return pos;
  pos++;v=t[v].r;
 }
 reject();
}
int root=0;
int matching(int pos){
 if(pos<0||pos>=size(root)||at(root,pos)!='(')reject();
 int a,b;split(root,pos+1,a,b);
 if(mn(b)>=0)reject();int close=pos+1+firstnegative(b);
 root=merge(a,b);return close;
}
void requireopen(int pos){if(pos<0||pos>=size(root)||at(root,pos)!='(')reject();}
struct Part{int l,r;};
int main(int argc,char**argv){
 if(argc!=4)reject();ifstream in(argv[1]);int n;string s1,s2;
 if(!(in>>n>>s1>>s2)||n<1||n>100000||s1.size()!=2ULL*n||s2.size()!=2ULL*n)reject();
 t.reserve(2*n+18*n+10);for(char c:s1)root=merge(root,make(c));
 Scan o(argv[2],32*1024*1024);long long Q=o.integer();if(Q<0||Q>3LL*n)reject();
 int ins=0,del=0;
 for(int step=0;step<Q;step++){
  long long opl=o.integer(),xl=o.integer();if(opl<1||opl>6||xl<0||xl>size(root))reject();
  int op=opl,x=xl;
  if(op==5){
   if(++ins>2)reject();int a,b;split(root,x,a,b);
   root=merge(merge(a,merge(make('('),make(')'))),b);continue;
  }
  if(op==6){
   if(++del>2||x+1>=size(root)||at(root,x)!='('||at(root,x+1)!=')')reject();
   int a,b,c;split(root,x,a,b);split(b,2,b,c);root=merge(a,c);continue;
  }
  if(x>=size(root))reject();
  Part A,B,C;int end;
  if(op==1){
   requireopen(x);requireopen(x+1);requireopen(x+2);
   int ac=matching(x+2),bc=matching(x+1);end=matching(x);
   if(!(ac<bc&&bc<end))reject();
   A={x+3,ac};B={ac+1,bc};C={bc+1,end};
  }else if(op==2){
   requireopen(x);requireopen(x+1);int ac=matching(x+1);
   requireopen(ac+1);int bc=matching(ac+1);end=matching(x);
   if(!(bc<end))reject();
   A={x+2,ac};B={ac+2,bc};C={bc+1,end};
  }else if(op==3){
   requireopen(x);int ac=matching(x);requireopen(ac+1);requireopen(ac+2);
   int bc=matching(ac+2);end=matching(ac+1);
   if(!(bc<end))reject();
   A={x+1,ac};B={ac+3,bc};C={bc+1,end};
  }else{
   requireopen(x);int ac=matching(x);requireopen(ac+1);int bc=matching(ac+1);
   requireopen(bc+1);end=matching(bc+1);
   A={x+1,ac};B={ac+2,bc};C={bc+2,end};
  }
  int prefix,body,suffix;split(root,x,prefix,body);split(body,end-x+1,body,suffix);
  int cursor=0;
  auto extract=[&](Part p){
   int discard,part;split(body,p.l-x-cursor,discard,body);cursor=p.l-x;
   split(body,p.r-p.l,part,body);cursor=p.r-x;return part;
  };
  int aa=extract(A),bb=extract(B),cc=extract(C);
  int replacement=make('(');replacement=merge(replacement,make('('));
  replacement=merge(replacement,aa);replacement=merge(replacement,make(')'));
  replacement=merge(replacement,bb);replacement=merge(replacement,make(')'));
  replacement=merge(replacement,make('('));replacement=merge(replacement,cc);
  replacement=merge(replacement,make(')'));
  root=merge(merge(prefix,replacement),suffix);
 }
 o.finish();if(size(root)!=(int)s2.size())reject();
 vector<int> stack;int v=root,pos=0;
 while(v||!stack.empty()){
  while(v){stack.push_back(v);v=t[v].l;}
  v=stack.back();stack.pop_back();if(t[v].ch!=s2[pos++])reject();v=t[v].r;
 }
 if(Q==0){award(100);return 0;}
 double low=60*max(0.0,(3.0*n-Q)/(1.1*n));
 award(low<=60?low:min(100.0,60+log(1.9*n/Q)));
}
