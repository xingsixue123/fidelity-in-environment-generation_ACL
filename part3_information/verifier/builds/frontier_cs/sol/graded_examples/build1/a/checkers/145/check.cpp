#include <bits/stdc++.h>
using namespace std;
const char *templ[12]={"?   ?   ??? ","?? ??  ?   ?","? ? ?  ?   ?","? ? ?  ???? ","? ? ?  ?    ","?   ?  ?    ","            ","?  ?   ?????","? ?      ?  ","??   ? ? ?  ","? ?  ? ? ?  ","?  ? ??? ?  "};
int ce[144][4],ve[169][4],vn[169],ev[312][2],ec[312][2],en[312],clue[144];int solutions=0;long long calls=0;chrono::steady_clock::time_point start;
struct State{signed char val[312];};
int H(int r,int c){return r*12+c;}int V(int r,int c){return 156+r*13+c;}
bool put(State &s,int e,int v,bool &change){if(s.val[e]>=0)return s.val[e]==v;s.val[e]=v;change=true;return true;}
bool propagate(State &s){bool change=true;while(change){change=false;
 for(int c=0;c<144;c++)if(clue[c]>=0){int one=0,unk=0;for(int e:ce[c]){one+=s.val[e]==1;unk+=s.val[e]<0;}if(one>clue[c]||one+unk<clue[c])return false;if(one==clue[c]||one+unk==clue[c])for(int e:ce[c])if(s.val[e]<0&&!put(s,e,one==clue[c]?0:1,change))return false;}
 for(int v=0;v<169;v++){int one=0,unk=0;for(int j=0;j<vn[v];j++){int x=s.val[ve[v][j]];one+=x==1;unk+=x<0;}if(one>2||one==1&&unk==0)return false;if(one==2||one==1&&unk==1||one==0&&unk==1){int target=one==1?1:0;for(int j=0;j<vn[v];j++){int e=ve[v][j];if(s.val[e]<0&&!put(s,e,target,change))return false;}}}
 }
 // detect closed cycle; selected graph has maximum degree two
 int parent[169],sz[169];iota(parent,parent+169,0);fill(sz,sz+169,1);auto root=[&](int x){while(parent[x]!=x)x=parent[x]=parent[parent[x]];return x;};bool cycle=false;int edges=0;
 for(int e=0;e<312;e++)if(s.val[e]==1){edges++;int a=root(ev[e][0]),b=root(ev[e][1]);if(a==b)cycle=true;else{parent[a]=b;sz[b]+=sz[a];}}
 if(cycle){int comp=-1;for(int e=0;e<312;e++)if(s.val[e]==1){int r=root(ev[e][0]);if(comp<0)comp=r;else if(comp!=r)return false;}bool ch=false;for(int e=0;e<312;e++)if(s.val[e]<0&&!put(s,e,0,ch))return false;if(ch)return propagate(s);}
 return true;}
void dfs(State s){if(solutions>=6)return;if((++calls&8191)==0&&chrono::duration<double>(chrono::steady_clock::now()-start).count()>8.5)return;if(!propagate(s))return;int best=-1,bs=-10000;for(int e=0;e<312;e++)if(s.val[e]<0){int score=0;for(int j=0;j<en[e];j++){int c=ec[e][j];int unknown=0,one=0;for(int x:ce[c]){unknown+=s.val[x]<0;one+=s.val[x]==1;}score+=100/unknown+clue[c]*2+one*3;}for(int v:ev[e]){int one=0;for(int j=0;j<vn[v];j++)one+=s.val[ve[v][j]]==1;score+=one*20;}if(score>bs)bs=score,best=e;}
 if(best<0){bool any=false;for(int e=0;e<312;e++)if(s.val[e]==1){any=true;break;}if(any)solutions++;return;}
 for(int v:{1,0}){State t=s;t.val[best]=v;dfs(t);if(solutions>=6)return;}}
int main(int argc,char**argv){auto fail=[](){puts("POINTS 0");return 0;};if(argc<4)return fail();ifstream in(argv[1]);int mode;if(!(in>>mode)||(mode!=0&&mode!=1))return fail();ifstream f(argv[2],ios::binary);f.seekg(0,ios::end);if(f.tellg()>1024)return fail();f.seekg(0);vector<string>rows;string line;while(getline(f,line)){if(!line.empty()&&line.back()=='\r')line.pop_back();rows.push_back(line);}if(rows.size()!=12)return fail();int ones=0;for(int r=0;r<12;r++){if(rows[r].size()!=12)return fail();for(int c=0;c<12;c++){char x=rows[r][c];if(templ[r][c]=='?'){if(x<'0'+mode||x>'3')return fail();clue[r*12+c]=x-'0';ones+=x=='1';}else{if(x!=' ')return fail();clue[r*12+c]=-1;}}}
 for(int r=0;r<12;r++)for(int c=0;c<12;c++){int i=r*12+c;ce[i][0]=H(r,c);ce[i][1]=H(r+1,c);ce[i][2]=V(r,c);ce[i][3]=V(r,c+1);for(int e:ce[i])ec[e][en[e]++]=i;}
 for(int r=0;r<=12;r++)for(int c=0;c<12;c++){int e=H(r,c),a=r*13+c,b=a+1;ev[e][0]=a;ev[e][1]=b;ve[a][vn[a]++]=e;ve[b][vn[b]++]=e;}
 for(int r=0;r<12;r++)for(int c=0;c<=12;c++){int e=V(r,c),a=r*13+c,b=a+13;ev[e][0]=a;ev[e][1]=b;ve[a][vn[a]++]=e;ve[b][vn[b]++]=e;}
 State s;memset(s.val,-1,sizeof(s.val));start=chrono::steady_clock::now();dfs(s);double u=ones/56.0,L=0;int c=solutions;if(c==0)L=0;else if(c>=6)L=1+9*u;else if(c==5)L=10+10*u;else if(c==4)L=20+10*u;else if(c==3)L=30+10*u;else if(c==2)L=40+10*u;else L=50+50*u;
 double p=L;if(c==1){double E=56-ones;if(E==0)p=100;else if(L>60)p=min(100.0,60+log(44.8/E));}printf("POINTS %.12f\n",p);}
