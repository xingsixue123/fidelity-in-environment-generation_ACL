#include "../common.h"
struct Node{int l=0,r=0,sz=1,sum=0,mn=0;uint32_t pr=0;char ch=0;};
struct Treap{
 vector<Node> t;int root=0;uint32_t seed=712367821;
 Treap(size_t cap){t.reserve(cap);t.push_back(Node{});}
 uint32_t rng(){seed^=seed<<13;seed^=seed>>17;seed^=seed<<5;return seed;}
 int sz(int u)const{return u?t[u].sz:0;}int su(int u)const{return u?t[u].sum:0;}int mn(int u)const{return u?t[u].mn:0;}
 int make(char c){Node n;n.ch=c;n.sum=c=='('?1:-1;n.mn=min(0,n.sum);n.pr=rng();t.push_back(n);return t.size()-1;}
 void pull(int u){if(!u)return;auto &v=t[u];v.sz=1+sz(v.l)+sz(v.r);int c=v.ch=='('?1:-1;v.sum=su(v.l)+c+su(v.r);v.mn=min({mn(v.l),su(v.l)+c,su(v.l)+c+mn(v.r)});}
 int merge(int a,int b){if(!a)return b;if(!b)return a;if(t[a].pr>t[b].pr){t[a].r=merge(t[a].r,b);pull(a);return a;}else{t[b].l=merge(a,t[b].l);pull(b);return b;}}
 void split(int u,int k,int &a,int &b){if(!u){a=b=0;return;}if(sz(t[u].l)>=k){int v;split(t[u].l,k,a,v);t[u].l=v;pull(u);b=u;}else{int v;split(t[u].r,k-sz(t[u].l)-1,v,b);t[u].r=v;pull(u);a=u;}}
 char at(int k)const{int u=root;if(k<0||k>=sz(u))return 0;while(u){int l=sz(t[u].l);if(k<l)u=t[u].l;else if(k==l)return t[u].ch;else{k-=l+1;u=t[u].r;}}return 0;}
 int prefix(int k)const{int u=root,s=0;while(u&&k>0){int l=sz(t[u].l);if(k<=l)u=t[u].l;else{s+=su(t[u].l)+(t[u].ch=='('?1:-1);k-=l+1;u=t[u].r;}}return s;}
 int findRec(int u,int off,int start,int target,int &cur)const{if(!u)return -1;int end=off+sz(u);if(end<=start){cur+=su(u);return -1;}if(off>=start&&cur+mn(u)>target){cur+=su(u);return -1;}
  int z=findRec(t[u].l,off,start,target,cur);if(z>=0)return z;int idx=off+sz(t[u].l);cur+=t[u].ch=='('?1:-1;if(idx>=start&&cur<=target)return idx;return findRec(t[u].r,idx+1,start,target,cur);}
 int match(int x)const{if(at(x)!='(')return -1;int cur=0;return findRec(root,0,x+1,prefix(x),cur);}
 void append(string s){for(char c:s)root=merge(root,make(c));}
 bool edit(int op,int x){int len=sz(root);if(op==5){if(x<0||x>len)return false;int a,b;split(root,x,a,b);root=merge(merge(a,make('(')),merge(make(')'),b));return true;}
  if(op==6){if(x<0||x+1>=len||at(x)!='('||at(x+1)!=')')return false;int a,b,c;split(root,x,a,b);split(b,2,b,c);root=merge(a,c);return true;}
  if(x<0||x>=len||at(x)!='(')return false;
  int al,ar,bl,br,cl,cr,end;
  if(op==1){if(at(x+1)!='('||at(x+2)!='(')return false;ar=match(x+2);br=match(x+1);cr=match(x);if(ar<0||br<=ar||cr<=br)return false;al=x+3;bl=ar+1;cl=br+1;end=cr+1;}
  else if(op==2){if(at(x+1)!='(')return false;ar=match(x+1);if(ar<0||at(ar+1)!='(')return false;br=match(ar+1);cr=match(x);if(br<0||cr<=br)return false;al=x+2;bl=ar+2;cl=br+1;end=cr+1;}
  else if(op==3){ar=match(x);if(ar<0||at(ar+1)!='('||at(ar+2)!='(')return false;br=match(ar+2);cr=match(ar+1);if(br<0||cr<=br)return false;al=x+1;bl=ar+3;cl=br+1;end=cr+1;}
  else if(op==4){ar=match(x);if(ar<0||at(ar+1)!='(')return false;br=match(ar+1);if(br<0||at(br+1)!='(')return false;cr=match(br+1);if(cr<0)return false;al=x+1;bl=ar+2;cl=br+2;end=cr+1;}
  else return false;
  if(!(x<=al&&al<=ar&&ar<=bl&&bl<=br&&br<=cl&&cl<=cr&&cr<end&&end<=len))return false;
  int pre,part,suf;split(root,x,pre,part);split(part,end-x,part,suf);
  int cur=x,A,B,C,junk;
  auto take=[&](int l,int r,int &dst){split(part,l-cur,junk,part);cur=l;split(part,r-l,dst,part);cur=r;};
  take(al,ar,A);take(bl,br,B);take(cl,cr,C);
  int out=make('(');out=merge(out,make('('));out=merge(out,A);out=merge(out,make(')'));out=merge(out,B);out=merge(out,make(')'));out=merge(out,make('('));out=merge(out,C);out=merge(out,make(')'));
  root=merge(merge(pre,out),suf);return true;
 }
 string str()const{string s;s.reserve(sz(root));vector<int> st;int u=root;while(u||!st.empty()){while(u){st.push_back(u);u=t[u].l;}u=st.back();st.pop_back();s.push_back(t[u].ch);u=t[u].r;}return s;}
};
int main(int argc,char**argv){if(argc<4)return points(0),0;ifstream in(argv[1]);int n;string s1,s2;if(!(in>>n>>s1>>s2)||n<1||n>100000||s1.size()!=2u*n||s2.size()!=2u*n)return points(0),0;Tokens o(argv[2]);long long Q;if(!o.integer(Q)||Q<0||Q>3LL*n)return points(0),0;Treap t(2*n+6*Q+10);t.append(s1);int ins=0,del=0;for(int i=0;i<Q;i++){long long op,x;if(!o.integer(op)||!o.integer(x)||op<1||op>6||x<0||x>2LL*n+4)return points(0),0;if(op==5&&++ins>2)return points(0),0;if(op==6&&++del>2)return points(0),0;if(!t.edit(op,x))return points(0),0;}if(!o.end()||t.str()!=s2)return points(0),0;if(Q==0)return points(100),0;double low=60*max(0.0,(3.0*n-Q)/(1.1*n));points(low<=60?low:min(100.0,60+log(1.9*n/Q)));}
