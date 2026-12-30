#include <bits/stdc++.h>
using namespace std;
struct Node{int l=0,r=0,sz=1,sum=0,mn=0;uint32_t pr;char c;};
vector<Node> t(1);int root=0;uint32_t seedv=123456789;
uint32_t rnd(){seedv^=seedv<<13;seedv^=seedv>>17;seedv^=seedv<<5;return seedv;}
int sizeOf(int a){return a?t[a].sz:0;}int sumOf(int a){return a?t[a].sum:0;}int minOf(int a){return a?t[a].mn:0;}
int makeNode(char c){Node v;v.c=c;v.pr=rnd();v.sum=c=='('?1:-1;v.mn=min(0,v.sum);t.push_back(v);return (int)t.size()-1;}
void upd(int a){if(!a)return;auto &v=t[a];int ls=sumOf(v.l),val=v.c=='('?1:-1;v.sz=1+sizeOf(v.l)+sizeOf(v.r);v.sum=ls+val+sumOf(v.r);v.mn=min({0,minOf(v.l),ls+val,ls+val+minOf(v.r)});}
int mergeT(int a,int b){if(!a)return b;if(!b)return a;if(t[a].pr>t[b].pr){t[a].r=mergeT(t[a].r,b);upd(a);return a;}t[b].l=mergeT(a,t[b].l);upd(b);return b;}
void splitT(int a,int k,int &l,int &r){if(!a){l=r=0;return;}int sl=sizeOf(t[a].l);if(k<=sl){splitT(t[a].l,k,l,t[a].l);r=a;upd(r);}else{splitT(t[a].r,k-sl-1,t[a].r,r);l=a;upd(l);}}
char at(int pos){int a=root;while(a){int sl=sizeOf(t[a].l);if(pos<sl)a=t[a].l;else if(pos==sl)return t[a].c;else pos-=sl+1,a=t[a].r;}return 0;}
int firstNeg(int a,int pref){int l=t[a].l;if(l&&pref+minOf(l)<=-1)return firstNeg(l,pref);pref+=sumOf(l);int v=t[a].c=='('?1:-1;if(pref+v<=-1)return sizeOf(l);return sizeOf(l)+1+firstNeg(t[a].r,pref+v);}
int matchClose(int pos){if(pos<0||pos>=sizeOf(root)||at(pos)!='(')return -1;int a,b;splitT(root,pos+1,a,b);int ans=(b&&minOf(b)<=-1)?pos+1+firstNeg(b,0):-1;root=mergeT(a,b);return ans;}
void moveChar(int from,int dest){int a,b,c,d;splitT(root,from,a,b);splitT(b,1,c,d);root=mergeT(a,d);if(from<dest)dest--;splitT(root,dest,a,b);root=mergeT(mergeT(a,c),b);}
void insertPair(int pos){int a,b;splitT(root,pos,a,b);root=mergeT(mergeT(a,mergeT(makeNode('('),makeNode(')'))),b);}
void erasePair(int pos){int a,b,c,d;splitT(root,pos,a,b);splitT(b,2,c,d);root=mergeT(a,d);}
void build(const string&s){vector<int> stack;stack.reserve(s.size());for(char c:s){int u=makeNode(c),last=0;while(!stack.empty()&&t[stack.back()].pr<t[u].pr){last=stack.back();stack.pop_back();}t[u].l=last;if(!stack.empty())t[stack.back()].r=u;stack.push_back(u);}root=stack.empty()?0:stack.front();vector<pair<int,bool>> st{{root,false}};while(!st.empty()){auto [a,done]=st.back();st.pop_back();if(!a)continue;if(done)upd(a);else{st.push_back({a,true});st.push_back({t[a].r,false});st.push_back({t[a].l,false});}}}
bool operation(int op,int x){int len=sizeOf(root);if(x<0||x>=len)return false;
 if(op==1){if(x+2>=len||at(x+1)!='('||at(x+2)!='(')return false;int c3=matchClose(x+2),c2=matchClose(x+1),c1=matchClose(x);if(c3<0||c2<=c3||c1<=c2)return false;moveChar(x+2,c2+1);return true;}
 if(op==2){if(x+1>=len||at(x+1)!='(')return false;int c1=matchClose(x),cA=matchClose(x+1);if(cA<0||cA+1>=len||at(cA+1)!='(')return false;int cB=matchClose(cA+1);if(cB<0||cB>=c1)return false;moveChar(cA+1,cB+1);return true;}
 if(op==3){int cA=matchClose(x);if(cA<0||cA+2>=len||at(cA+1)!='('||at(cA+2)!='(')return false;int cOuter=matchClose(cA+1),cB=matchClose(cA+2);if(cB<0||cOuter<=cB)return false;moveChar(cA+1,x+1);moveChar(cA+2,cB+1);return true;}
 if(op==4){int cA=matchClose(x);if(cA<0||cA+1>=len||at(cA+1)!='(')return false;int cB=matchClose(cA+1);if(cB<0||cB+1>=len||at(cB+1)!='('||matchClose(cB+1)<0)return false;moveChar(cA+1,x+1);return true;}
 return false;
}
string dump(){string s;s.reserve(sizeOf(root));vector<int> st;int a=root;while(a||!st.empty()){while(a){st.push_back(a);a=t[a].l;}a=st.back();st.pop_back();s.push_back(t[a].c);a=t[a].r;}return s;}
int main(int argc,char**argv){double P=0;try{if(argc<4||filesystem::file_size(argv[2])>16000000)throw 1;ifstream in(argv[1]),out(argv[2]);int n;string s1,s2;if(!(in>>n>>s1>>s2)||n<1||n>100000||s1.size()!=2u*n||s2.size()!=2u*n)throw 1;int Q;if(!(out>>Q)||Q<0||Q>3*n)throw 1;build(s1);int ins=0,del=0;for(int k=0;k<Q;k++){int op,x;if(!(out>>op>>x))throw 1;int len=sizeOf(root);if(op==5){if(++ins>2||x<0||x>len)throw 1;insertPair(x);}else if(op==6){if(++del>2||x<0||x+1>=len||at(x)!='('||at(x+1)!=')')throw 1;erasePair(x);}else if(op>=1&&op<=4){if(!operation(op,x))throw 1;}else throw 1;}string extra;if(out>>extra)throw 1;if(dump()!=s2)throw 1;if(Q==0)P=100;else{double low=60*max(0.0,(3.0*n-Q)/(1.1*n));P=low<=60?low:min(100.0,60+log(1.9*n/Q));}}catch(...){P=0;}cout<<setprecision(15)<<"POINTS "<<clamp(P,0.0,100.0)<<'\n';}
