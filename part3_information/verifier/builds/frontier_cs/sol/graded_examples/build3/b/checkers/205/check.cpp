#include "../common.h"
struct Node{int l=0,r=0,sz=1,sum=0,mn=0;uint32_t pri=0;char c=0;};
vector<Node> tr(1);uint32_t seed=712367821;
uint32_t rnd(){seed^=seed<<13;seed^=seed>>17;seed^=seed<<5;return seed;}
int sz(int x){return x?tr[x].sz:0;}int sm(int x){return x?tr[x].sum:0;}int mn(int x){return x?tr[x].mn:0;}
void pull(int x){if(!x)return;auto &a=tr[x];int w=a.c=='('?1:-1;a.sz=1+sz(a.l)+sz(a.r);a.sum=sm(a.l)+w+sm(a.r);a.mn=min({mn(a.l),sm(a.l)+w,sm(a.l)+w+mn(a.r)});}
int merge(int a,int b){if(!a)return b;if(!b)return a;if(tr[a].pri<tr[b].pri){tr[a].r=merge(tr[a].r,b);pull(a);return a;}tr[b].l=merge(a,tr[b].l);pull(b);return b;}
void split(int t,int k,int &a,int &b){if(!t){a=b=0;return;}if(sz(tr[t].l)>=k){split(tr[t].l,k,a,tr[t].l);b=t;pull(b);}else{split(tr[t].r,k-sz(tr[t].l)-1,tr[t].r,b);a=t;pull(a);}}
int root=0;
char at(int t,int k){while(t){int z=sz(tr[t].l);if(k<z)t=tr[t].l;else if(k==z)return tr[t].c;else{k-=z+1;t=tr[t].r;}}return 0;}
int firstneg(int t,int acc){int off=0;while(t){int l=tr[t].l,w=tr[t].c=='('?1:-1;if(l&&acc+tr[l].mn<0){t=l;continue;}off+=sz(l);acc+=sm(l);if(acc+w<0)return off;acc+=w;off++;t=tr[t].r;}return -1;}
int matchat(int pos){if(pos<0||pos>=sz(root)||at(root,pos)!='(')return -1;int a,b;split(root,pos+1,a,b);int q=firstneg(b,0);root=merge(a,b);return q<0?-1:pos+1+q;}
void moveopen(int from,int to){int a,b,c,d;split(root,from,a,b);split(b,1,c,d);root=merge(a,d);split(root,to,a,b);root=merge(merge(a,c),b);}
string flatten(){string s;s.reserve(sz(root));vector<int> st;int t=root;while(t||!st.empty()){while(t){st.push_back(t);t=tr[t].l;}t=st.back();st.pop_back();s.push_back(tr[t].c);t=tr[t].r;}return s;}
int main(int argc,char**argv){
 if(argc<4){points(0);return 0;}ifstream in(argv[1]);int n;string s1,s2;if(!(in>>n>>s1>>s2)||s1.size()!=2ULL*n||s2.size()!=2ULL*n){points(0);return 0;}
 tr.reserve(2*n+5);for(char c:s1){Node q;q.c=c;q.pri=rnd();q.sum=c=='('?1:-1;q.mn=min(0,q.sum);tr.push_back(q);root=merge(root,tr.size()-1);}
 Tokens o(argv[2]);long long Q;if(!o.integer(Q)||Q<0||Q>3LL*n){points(0);return 0;}
 int ins=0,del=0;
 for(int z=0;z<Q;z++){
  long long op,x;if(!o.integer(op)||!o.integer(x)||op<1||op>6||x<0||x>sz(root)){points(0);return 0;}
  if(op==5){if(++ins>2){points(0);return 0;}Node a,b;a.c='(';b.c=')';a.pri=rnd();b.pri=rnd();a.sum=1;a.mn=0;b.sum=-1;b.mn=-1;tr.push_back(a);int u=tr.size()-1;tr.push_back(b);int v=tr.size()-1;int l,r;split(root,x,l,r);root=merge(merge(l,merge(u,v)),r);continue;}
  if(op==6){if(++del>2||x+1>=sz(root)||at(root,x)!='('||at(root,x+1)!=')'){points(0);return 0;}int a,b,c;split(root,x,a,b);split(b,2,c,b);root=merge(a,b);continue;}
  int len=sz(root);if(x>=len||at(root,x)!='('){points(0);return 0;}
  if(op==1){
   if(x+2>=len||at(root,x+1)!='('||at(root,x+2)!='('){points(0);return 0;}
   int pa=matchat(x+2),pb=matchat(x+1),pc=matchat(x);
   if(pa<0||pb<0||pc<0||!(pa<pb&&pb<pc)){points(0);return 0;}
   moveopen(x+2,pb);
  }else if(op==2){
   if(x+1>=len||at(root,x+1)!='('){points(0);return 0;}
   int pa=matchat(x+1),pc=matchat(x);if(pa<0||pa+1>=len||at(root,pa+1)!='('){points(0);return 0;}
   int pb=matchat(pa+1);if(pb<0||pc<0||!(pb<pc)){points(0);return 0;}
   moveopen(pa+1,pb);
  }else if(op==3){
   int pa=matchat(x);if(pa<0||pa+2>=len||at(root,pa+1)!='('||at(root,pa+2)!='('){points(0);return 0;}
   int pb=matchat(pa+2),pc=matchat(pa+1);if(pb<0||pc<0||!(pb<pc)){points(0);return 0;}
   moveopen(pa+2,x+1);moveopen(pa+2,pb);
  }else{
   int pa=matchat(x);if(pa<0||pa+1>=len||at(root,pa+1)!='('){points(0);return 0;}
   int pb=matchat(pa+1);if(pb<0||pb+1>=len||at(root,pb+1)!='('){points(0);return 0;}
   int pc=matchat(pb+1);if(pc<0){points(0);return 0;}
   moveopen(pa+1,x+1);
  }
 }
 if(!o.end()||flatten()!=s2){points(0);return 0;}
 double low=60*max(0.0,(3.0*n-Q)/(1.1*n));points(minscore(Q,1.9*n,low));
}
