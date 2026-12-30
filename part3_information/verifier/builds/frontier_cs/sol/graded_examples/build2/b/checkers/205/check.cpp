#include <bits/stdc++.h>
using namespace std;
struct Node{int l=0,r=0,sz=1,sum=0,mn=0;unsigned pr=0;char ch=0;};
vector<Node> t(1);
unsigned seedv=712367821;
unsigned rng(){seedv^=seedv<<13;seedv^=seedv>>17;seedv^=seedv<<5;return seedv;}
int sz(int p){return p?t[p].sz:0;}
int sm(int p){return p?t[p].sum:0;}
int mn(int p){return p?t[p].mn:0;}
int make(char c){Node q;q.ch=c;q.sum=(c=='('?1:-1);q.mn=min(0,q.sum);q.pr=rng();t.push_back(q);return int(t.size())-1;}
void pull(int p){
 if(!p)return;
 Node &q=t[p];int v=(q.ch=='('?1:-1);
 q.sz=sz(q.l)+1+sz(q.r);
 q.sum=sm(q.l)+v+sm(q.r);
 q.mn=min({mn(q.l),sm(q.l)+v,sm(q.l)+v+mn(q.r)});
}
int merge(int a,int b){
 if(!a)return b;if(!b)return a;
 if(t[a].pr>t[b].pr){t[a].r=merge(t[a].r,b);pull(a);return a;}
 t[b].l=merge(a,t[b].l);pull(b);return b;
}
pair<int,int> split(int p,int k){
 if(!p)return {0,0};
 if(sz(t[p].l)>=k){auto [a,b]=split(t[p].l,k);t[p].l=b;pull(p);return {a,p};}
 auto [a,b]=split(t[p].r,k-sz(t[p].l)-1);t[p].r=a;pull(p);return {p,b};
}
char at(int p,int k){
 while(p){int l=sz(t[p].l);if(k<l)p=t[p].l;else if(k==l)return t[p].ch;else k-=l+1,p=t[p].r;}
 throw 1;
}
int firstNegative(int p,int acc=0,int offset=0){
 if(!p||acc+mn(p)>-1)throw 1;
 int l=t[p].l;
 if(l&&acc+mn(l)<=-1)return firstNegative(l,acc,offset);
 acc+=sm(l);offset+=sz(l);
 acc+=(t[p].ch=='('?1:-1);
 if(acc<=-1)return offset;
 return firstNegative(t[p].r,acc,offset+1);
}
int match(int &root,int x){
 if(x<0||x>=sz(root)||at(root,x)!='(')throw 1;
 auto [a,b]=split(root,x+1);
 int k=firstNegative(b);
 root=merge(a,b);
 return x+1+k;
}
void transform(int &root,int x,int end,array<pair<int,int>,3> parts){
 auto [pre,rest]=split(root,x);auto [core,suf]=split(rest,end-x);
 int pieces[3]={};int cursor=x;
 for(int i=0;i<3;i++){
  auto [discard,tail]=split(core,parts[i].first-cursor);core=tail;
  auto [piece,after]=split(core,parts[i].second-parts[i].first);
  pieces[i]=piece;core=after;cursor=parts[i].second;
 }
  int made=0;
  auto add=[&](char c){made=merge(made,make(c));};
  add('(');add('(');made=merge(made,pieces[0]);add(')');made=merge(made,pieces[1]);add(')');
  add('(');made=merge(made,pieces[2]);add(')');
  root=merge(merge(pre,made),suf);
}
int main(int argc,char**argv){
 double ans=0;
 try{
  if(argc!=4||filesystem::file_size(argv[2])>40000000)throw 1;
  ifstream in(argv[1]),out(argv[2]);
  int n;string s1,s2;if(!(in>>n>>s1>>s2)||n<1||n>100000||int(s1.size())!=2*n||int(s2.size())!=2*n)throw 1;
  int Q;if(!(out>>Q)||Q<0||Q>3*n)throw 1;
  t.reserve(2*n+6*Q+10);
  int root=0;for(char c:s1)root=merge(root,make(c));
  int ct5=0,ct6=0;
  for(int h=0;h<Q;h++){
   int op,x;if(!(out>>op>>x)||op<1||op>6)throw 1;
   int len=sz(root);
   if(op==5){
    if(++ct5>2||x<0||x>len)throw 1;
    auto [a,b]=split(root,x);root=merge(merge(a,merge(make('('),make(')'))),b);
   }else if(op==6){
    if(++ct6>2||x<0||x+1>=len||at(root,x)!='('||at(root,x+1)!=')')throw 1;
    auto [a,b]=split(root,x);auto [gone,c]=split(b,2);root=merge(a,c);
   }else{
    if(x<0||x>=len||at(root,x)!='(')throw 1;
    int a1,b1,c1,end;
    array<pair<int,int>,3> parts;
    if(op==1){
     if(x+2>=len||at(root,x+1)!='('||at(root,x+2)!='(')throw 1;
     a1=match(root,x+2);b1=match(root,x+1);c1=match(root,x);
     if(!(a1<b1&&b1<c1))throw 1;
     parts={{{x+3,a1},{a1+1,b1},{b1+1,c1}}};end=c1+1;
    }else if(op==2){
     if(x+1>=len||at(root,x+1)!='(')throw 1;
     a1=match(root,x+1);b1=a1+1;
     if(b1>=len||at(root,b1)!='(')throw 1;
     c1=match(root,b1);end=match(root,x);
     if(c1>=end)throw 1;
     parts={{{x+2,a1},{b1+1,c1},{c1+1,end}}};end++;
    }else if(op==3){
     a1=match(root,x);b1=a1+1;
     if(b1+1>=len||at(root,b1)!='('||at(root,b1+1)!='(')throw 1;
     c1=match(root,b1+1);end=match(root,b1);
     if(c1>=end)throw 1;
     parts={{{x+1,a1},{b1+2,c1},{c1+1,end}}};end++;
    }else{
     a1=match(root,x);b1=a1+1;
     if(b1>=len||at(root,b1)!='(')throw 1;
     c1=match(root,b1);int copen=c1+1;
     if(copen>=len||at(root,copen)!='(')throw 1;
     end=match(root,copen);
     parts={{{x+1,a1},{b1+1,c1},{copen+1,end}}};end++;
    }
    transform(root,x,end,parts);
   }
  }
  string extra;if(out>>extra)throw 1;
  if(sz(root)!=2*n)throw 1;
  vector<int> stack;int p=root,pos=0;
  while(p||!stack.empty()){
   while(p){stack.push_back(p);p=t[p].l;}
   p=stack.back();stack.pop_back();
   if(t[p].ch!=s2[pos++])throw 1;
   p=t[p].r;
  }
  if(Q==0)ans=100;
  else{
   double low=60*max(0.0,(3.0*n-Q)/(1.1*n));
   ans=low<=60?low:min(100.0,60+log(1.9*n/Q));
  }
 }catch(...){ans=0;}
 cout<<fixed<<setprecision(12)<<"POINTS "<<clamp(ans,0.0,100.0)<<'\n';
}
