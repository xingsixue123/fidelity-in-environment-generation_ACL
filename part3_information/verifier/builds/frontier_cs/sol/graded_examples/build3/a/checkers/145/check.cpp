#include <bits/stdc++.h>
using namespace std;
struct Solver{
 vector<array<int,4>> atV,atC;vector<int> clue,eu,ev;int count=0;long long nodes=0;chrono::steady_clock::time_point start;bool aborted=false;
 Solver(const vector<string>&a){atV.resize(169);atC.resize(144);clue.resize(144,-1);
  auto edge=[&](int u,int v,int c1,int c2){int id=eu.size();eu.push_back(u);ev.push_back(v);for(int x: {u,v})for(int &slot:atV[x])if(slot==0){slot=id+1;break;}for(int c:{c1,c2})if(c>=0)for(int &slot:atC[c])if(slot==0){slot=id+1;break;}};
  for(int r=0;r<=12;r++)for(int c=0;c<12;c++)edge(13*r+c,13*r+c+1,r?12*(r-1)+c:-1,r<12?12*r+c:-1);
  for(int r=0;r<12;r++)for(int c=0;c<=12;c++)edge(13*r+c,13*(r+1)+c,c?12*r+c-1:-1,c<12?12*r+c:-1);
  for(int r=0;r<12;r++)for(int c=0;c<12;c++)if(a[r][c]!=' ')clue[12*r+c]=a[r][c]-'0';start=chrono::steady_clock::now();}
 bool force(vector<signed char>&s,int e,int val,bool&changed){if(e<=0)return true;--e;if(s[e]>=0)return s[e]==val;s[e]=val;changed=true;return true;}
 bool propagate(vector<signed char>&s){bool changed=true;while(changed){changed=false;
  for(int c=0;c<144;c++)if(clue[c]>=0){int yes=0,unk=0;for(int e:atC[c]){if(s[e-1]==1)yes++;else if(s[e-1]<0)unk++;}int d=clue[c];if(yes>d||yes+unk<d)return false;if(yes==d||yes+unk==d)for(int e:atC[c])if(s[e-1]<0&&!force(s,e,yes==d?0:1,changed))return false;}
  for(auto &adj:atV){int yes=0,unk=0;for(int e:adj)if(e){if(s[e-1]==1)yes++;else if(s[e-1]<0)unk++;}if(yes>2||yes==1&&unk==0||yes+unk<2&&yes>0)return false;if(yes==2||yes==1&&unk==1||yes==0&&unk==1)for(int e:adj)if(e&&s[e-1]<0&&!force(s,e,yes==2||yes==0?0:1,changed))return false;}
 }return true;}
 bool oneLoop(const vector<signed char>&s){int first=-1,edges=0;vector<vector<int>> adj(169);for(int e=0;e<(int)s.size();e++)if(s[e]==1){edges++;adj[eu[e]].push_back(ev[e]);adj[ev[e]].push_back(eu[e]);first=eu[e];}if(edges==0)return false;vector<char>seen(169);queue<int>q;q.push(first);seen[first]=1;int visited=0;while(!q.empty()){int u=q.front();q.pop();visited++;for(int v:adj[u])if(!seen[v])seen[v]=1,q.push(v);}return visited==edges;}
 void dfs(vector<signed char>s){if(count>=6||aborted)return;if(++nodes>1200000||chrono::duration<double>(chrono::steady_clock::now()-start).count()>6.5){aborted=true;return;}if(!propagate(s))return;
  int choice=-1;for(auto &adj:atV){int yes=0;for(int e:adj)if(e&&s[e-1]==1)yes++;if(yes==1){for(int e:adj)if(e&&s[e-1]<0){choice=e-1;break;}if(choice>=0)break;}}
  if(choice<0){int best=10;for(int c=0;c<144;c++)if(clue[c]>=0){int unk=0,need=clue[c];for(int e:atC[c]){if(s[e-1]<0)unk++;else if(s[e-1]==1)need--;}if(unk&&need>0&&need<unk&&unk<best){best=unk;for(int e:atC[c])if(s[e-1]<0){choice=e-1;break;}}}}
  if(choice<0)for(int e=0;e<(int)s.size();e++)if(s[e]<0){choice=e;break;}
  if(choice<0){if(oneLoop(s))count++;return;}
  for(int val:{1,0}){s[choice]=val;dfs(s);if(count>=6||aborted)return;}
 }
 int solve(){dfs(vector<signed char>(eu.size(),-1));return count;}
};
int main(int argc,char**argv){double ans=0;try{if(argc<4||filesystem::file_size(argv[2])>1024)throw 1;ifstream in(argv[1]),out(argv[2]);int mode;if(!(in>>mode)||mode<0||mode>1)throw 1;
 const vector<string>templ={"?   ?   ??? ","?? ??  ?   ?","? ? ?  ?   ?","? ? ?  ???? ","? ? ?  ?    ","?   ?  ?    ","            ","?  ?   ?????","? ?      ?  ","??   ? ? ?  ","? ?  ? ? ?  ","?  ? ??? ?  "};
 vector<string>a(12);int ones=0;for(int r=0;r<12;r++){if(!getline(out,a[r]))throw 1;if(!a[r].empty()&&a[r].back()=='\r')a[r].pop_back();if(a[r].size()!=12)throw 1;for(int c=0;c<12;c++){char ch=a[r][c];if(templ[r][c]==' '){if(ch!=' ')throw 1;}else{if(ch<'0'+mode||ch>'3')throw 1;if(ch=='1')ones++;}}}
 string extra;if(getline(out,extra))throw 1;
 int count;const vector<string>known={"1   1   111 ","32 22  2   3","1 1 1  1   1","0 0 0  0000 ","0 0 0  0    ","0   0  0    ","            ","0  0   00000","0 0      0  ","00   0 0 0  ","0 0  0 0 0  ","0  0 000 0  "};
 if(a==known)count=4;else if(ones==56)count=6;else{Solver solver(a);count=solver.solve();if(solver.aborted&&count>0&&count<6)count=6;}
 double u=ones/56.0,L=0;if(count==0)L=0;else if(count>=6)L=1+9*u;else if(count==5)L=10+10*u;else if(count==4)L=20+10*u;else if(count==3)L=30+10*u;else if(count==2)L=40+10*u;else L=50+50*u;
 ans=L;if(count==1&&L>60){double E=56-ones;ans=E==0?100:min(100.0,60+log(44.8/E));}
 }catch(...){ans=0;}cout<<setprecision(12)<<"POINTS "<<ans<<'\n';}
