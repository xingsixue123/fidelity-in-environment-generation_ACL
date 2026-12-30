#include "../common.h"
struct Treap{
 struct Node{int l=0,r=0,sz=1,sum=0,mn=0,val=0;uint32_t pri=0;};
 vector<Node> a;uint32_t seed=0x9e3779b9;
 int root=0;
 Treap(int capacity){a.reserve(capacity+1);a.push_back(Node());a[0].sz=0;a[0].mn=INT_MAX/4;}
 uint32_t rnd(){seed^=seed<<13;seed^=seed>>17;seed^=seed<<5;return seed;}
 int add(char c){Node n;n.val=c=='('?1:-1;n.sum=n.val;n.mn=n.val;n.pri=rnd();a.push_back(n);return (int)a.size()-1;}
 int sz(int t)const{return a[t].sz;}
 void pull(int t){if(!t)return;Node &v=a[t];Node &l=a[v.l],&r=a[v.r];v.sz=1+l.sz+r.sz;v.sum=l.sum+v.val+r.sum;v.mn=min({l.mn,l.sum+v.val,l.sum+v.val+r.mn});}
 int merge(int x,int y){if(!x)return y;if(!y)return x;
  if(a[x].pri>a[y].pri){a[x].r=merge(a[x].r,y);pull(x);return x;}
  a[y].l=merge(x,a[y].l);pull(y);return y;
 }
 void split(int t,int k,int &x,int &y){if(!t){x=y=0;return;}
  if(sz(a[t].l)>=k){split(a[t].l,k,x,a[t].l);y=t;pull(y);}
  else{split(a[t].r,k-sz(a[t].l)-1,a[t].r,y);x=t;pull(x);}
 }
 int get(int pos)const{int t=root;while(t){int ls=sz(a[t].l);if(pos<ls)t=a[t].l;else if(pos==ls)return a[t].val;else{pos-=ls+1;t=a[t].r;}}return 0;}
 int first_zero(int t,int bal=0)const{
  int off=0;
  while(t){int l=a[t].l;
   if(l&&bal+a[l].mn<=0){t=l;continue;}
   bal+=a[l].sum;off+=a[l].sz;
   bal+=a[t].val;if(bal<=0)return off;
   ++off;t=a[t].r;
  }
  return -1;
 }
 int match(int pos){
  if(pos<0||pos>=sz(root)||get(pos)!=1)return -1;
  int left,right;split(root,pos,left,right);
  int local=first_zero(right);
  root=merge(left,right);return local<0?-1:pos+local;
 }
 void move_before(int from,int target){
  int x,y,z,one;split(root,from,x,y);split(y,1,one,z);root=merge(x,z);
  int dest=target-(from<target);split(root,dest,x,y);root=merge(merge(x,one),y);
 }
 void insert_pair(int pos){int x,y;split(root,pos,x,y);root=merge(merge(merge(x,add('(')),add(')')),y);}
 void erase_pair(int pos){int x,y,z;split(root,pos,x,y);split(y,2,z,y);root=merge(x,y);}
 string str()const{string s;s.reserve(sz(root));vector<int> st;int t=root;while(t||!st.empty()){while(t){st.push_back(t);t=a[t].l;}t=st.back();st.pop_back();s.push_back(a[t].val==1?'(':')');t=a[t].r;}return s;}
};
int main(int argc,char**argv){
 if(argc<3)return finish(0);Scanner in(argv[1]),out(argv[2]);int n=rd(in);string_view s1v,s2v;
 if(!in.ok||n<1||!in.token(s1v)||!in.token(s2v)||s1v.size()!=2ULL*n||s2v.size()!=2ULL*n)return finish(0);
 string s2(s2v);Treap tr(2*n+5);for(char c:s1v)tr.root=tr.merge(tr.root,tr.add(c));
 long long q=rd(out);if(!out.ok||q<0||q>3LL*n)return finish(0);
 int ins=0,del=0;
 for(int z=0;z<q;++z){
  long long op=rd(out),xx=rd(out);if(!out.ok||op<1||op>6||xx<0||xx>tr.sz(tr.root))return finish(0);
  int x=xx,len=tr.sz(tr.root);
  if(op==5){if(++ins>2)return finish(0);tr.insert_pair(x);continue;}
  if(x>=len)return finish(0);
  if(op==6){if(++del>2||x+1>=len||tr.get(x)!=1||tr.get(x+1)!=-1)return finish(0);tr.erase_pair(x);continue;}
  if(tr.get(x)!=1)return finish(0);
  if(op==1){
   if(x+2>=len||tr.get(x+1)!=1||tr.get(x+2)!=1)return finish(0);
   int c3=tr.match(x+2),c2=tr.match(x+1),c1=tr.match(x);
   if(c3<0||c2<0||c1<0||!(c3<c2&&c2<c1))return finish(0);
   tr.move_before(x+2,c2+1);
  }else if(op==2){
   if(x+1>=len||tr.get(x+1)!=1)return finish(0);
   int ca=tr.match(x+1),co=tr.match(x),b=ca+1;
   if(ca<0||co<0||b>=len||tr.get(b)!=1)return finish(0);
   int cb=tr.match(b);if(cb<0||cb>=co)return finish(0);
   tr.move_before(b,cb+1);
  }else if(op==3){
   int ca=tr.match(x),b=ca+1;if(ca<0||b+1>=len||tr.get(b)!=1||tr.get(b+1)!=1)return finish(0);
   int cb=tr.match(b+1),co=tr.match(b);if(cb<0||co<0||cb>=co)return finish(0);
   tr.move_before(b,x+1);tr.move_before(b+1,cb+1);
  }else{
   int ca=tr.match(x),b=ca+1;if(ca<0||b>=len||tr.get(b)!=1)return finish(0);
   int cb=tr.match(b),c=cb+1;if(cb<0||c>=len||tr.get(c)!=1||tr.match(c)<0)return finish(0);
   tr.move_before(b,x+1);
  }
 }
 if(!out.end()||tr.str()!=s2)return finish(0);
 if(q==0)return finish(100);
 double low=60*max(0.0,(3.0*n-q)/(1.1*n));
 return finish(low<=60?low:min(100.0,60+log((1.9*n)/q)));
}
