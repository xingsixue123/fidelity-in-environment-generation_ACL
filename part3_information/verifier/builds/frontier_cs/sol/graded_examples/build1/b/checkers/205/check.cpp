#include "common.h"
struct Node{int l=0,r=0,sz=1,sum=0,mn=0;unsigned pri=0;char c=0;};
vector<Node> tr(1);unsigned seedv=71236721;
unsigned rng(){seedv^=seedv<<13;seedv^=seedv>>17;seedv^=seedv<<5;return seedv;}
int sz(int a){return a?tr[a].sz:0;}int sm(int a){return a?tr[a].sum:0;}int mn(int a){return a?tr[a].mn:0;}
int node(char c){Node x;x.c=c;x.sum=c=='('?1:-1;x.mn=min(0,x.sum);x.pri=rng();tr.push_back(x);return tr.size()-1;}
void pull(int a){Node &x=tr[a];x.sz=1+sz(x.l)+sz(x.r);int v=x.c=='('?1:-1;x.sum=sm(x.l)+v+sm(x.r);x.mn=min({mn(x.l),sm(x.l)+v,sm(x.l)+v+mn(x.r)});}
int merge(int a,int b){if(!a)return b;if(!b)return a;if(tr[a].pri<tr[b].pri){tr[a].r=merge(tr[a].r,b);pull(a);return a;}tr[b].l=merge(a,tr[b].l);pull(b);return b;}
void split(int a,int k,int &l,int &r){if(!a){l=r=0;return;}if(sz(tr[a].l)>=k){split(tr[a].l,k,l,tr[a].l);pull(a);r=a;}else{split(tr[a].r,k-sz(tr[a].l)-1,tr[a].r,r);pull(a);l=a;}}
char at(int a,int p){while(a){int left=sz(tr[a].l);if(p<left)a=tr[a].l;else if(p==left)return tr[a].c;else p-=left+1,a=tr[a].r;}return 0;}
int findclose(int a,int bal){if(!a||bal+mn(a)>0)return -1;int left=tr[a].l;if(left&&bal+mn(left)<=0)return findclose(left,bal);bal+=sm(left);if(bal+(tr[a].c=='('?1:-1)<=0)return sz(left);bal+=tr[a].c=='('?1:-1;int q=findclose(tr[a].r,bal);return q<0?-1:sz(left)+1+q;}
int match(int &root,int p){if(p<0||p>=sz(root)||at(root,p)!='(')return -1;int a,b;split(root,p+1,a,b);int q=findclose(b,1);root=merge(a,b);return q<0?-1:p+1+q;}
void collect(int a,string &s){if(!a)return;collect(tr[a].l,s);s+=tr[a].c;collect(tr[a].r,s);}
int main(int argc,char**argv){if(argc!=4){result(0);return 0;}Reader in(argv[1],500000),out(argv[2],10000000);long long n,Q;if(!in.integer(n)||n<1||n>100000){result(0);return 0;}string start,target;if(!in.token(start)||!in.token(target)||start.size()!=2*n||target.size()!=2*n||!out.integer(Q)||Q<0||Q>3*n){result(0);return 0;}tr.reserve(2*n+6*Q+10);int root=0;for(char c:start)root=merge(root,node(c));int count5=0,count6=0;for(int k=0;k<Q;k++){long long op,x;if(!out.integer(op)||!out.integer(x)||op<1||op>6||x<0||x>sz(root)){result(0);return 0;}int p=x;if(op==5){if(++count5>2){result(0);return 0;}int l,r;split(root,p,l,r);root=merge(merge(merge(l,node('(')),node(')')),r);continue;}if(op==6){if(++count6>2||p+1>=sz(root)||at(root,p)!='('||at(root,p+1)!=')'){result(0);return 0;}int l,r,t,u;split(root,p,l,r);split(r,2,t,u);root=merge(l,u);continue;}
 int ca=-1,cb=-1,cc=-1,d=-1;int as=-1,ae=-1,bs=-1,be=-1,cs=-1,ce=-1,end=-1;
 if(op==1){if(p+2>=sz(root)||at(root,p)!='('||at(root,p+1)!='('||at(root,p+2)!='('){result(0);return 0;}ca=match(root,p+2);cb=match(root,p+1);cc=match(root,p);if(ca<0||cb<=ca||cc<=cb){result(0);return 0;}as=p+3;ae=ca;bs=ca+1;be=cb;cs=cb+1;ce=cc;end=cc+1;}
 if(op==2){if(p+1>=sz(root)||at(root,p)!='('||at(root,p+1)!='('){result(0);return 0;}ca=match(root,p+1);if(ca<0||ca+1>=sz(root)||at(root,ca+1)!='('){result(0);return 0;}cb=match(root,ca+1);cc=match(root,p);if(cb<0||cc<=cb){result(0);return 0;}as=p+2;ae=ca;bs=ca+2;be=cb;cs=cb+1;ce=cc;end=cc+1;}
 if(op==3){if(at(root,p)!='('){result(0);return 0;}ca=match(root,p);if(ca<0||ca+2>=sz(root)||at(root,ca+1)!='('||at(root,ca+2)!='('){result(0);return 0;}cb=match(root,ca+2);cc=match(root,ca+1);if(cb<0||cc<=cb){result(0);return 0;}as=p+1;ae=ca;bs=ca+3;be=cb;cs=cb+1;ce=cc;end=cc+1;}
 if(op==4){if(at(root,p)!='('){result(0);return 0;}ca=match(root,p);if(ca<0||ca+1>=sz(root)||at(root,ca+1)!='('){result(0);return 0;}cb=match(root,ca+1);if(cb<0||cb+1>=sz(root)||at(root,cb+1)!='('){result(0);return 0;}cc=match(root,cb+1);if(cc<0){result(0);return 0;}as=p+1;ae=ca;bs=ca+2;be=cb;cs=cb+2;ce=cc;end=cc+1;}
 if(!(p<=as&&as<=ae&&ae<=bs&&bs<=be&&be<=cs&&cs<=ce&&ce<end&&end<=sz(root))){result(0);return 0;}
 int left,t,right;split(root,p,left,t);split(t,end-p,t,right);int junk,A,B,C,rest;split(t,as-p,junk,rest);split(rest,ae-as,A,rest);split(rest,bs-ae,junk,rest);split(rest,be-bs,B,rest);split(rest,cs-be,junk,rest);split(rest,ce-cs,C,rest);
 int v=node('(');v=merge(v,node('('));v=merge(v,A);v=merge(v,node(')'));v=merge(v,B);v=merge(v,node(')'));v=merge(v,node('('));v=merge(v,C);v=merge(v,node(')'));root=merge(merge(left,v),right);
 }
 if(!out.end()||sz(root)!=target.size()){result(0);return 0;}string actual;actual.reserve(sz(root));collect(root,actual);if(actual!=target){result(0);return 0;}if(Q==0){result(100);return 0;}double low=60*max(0.0,(3.0*n-Q)/(1.1*n));result(low<=60?low:min(100.0,60+log(1.9*n/Q)));}
