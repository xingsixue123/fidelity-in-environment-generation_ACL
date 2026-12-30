#include <bits/stdc++.h>
using namespace std;
struct Solver{
 vector<array<int,4>>cells;vector<vector<int>> vertex,incident;vector<int> val,clue;int found=0;int N=312;long long calls=0;clock_t started=clock();
 Solver(const vector<string>&s){val.assign(N,-1);clue.assign(144,-1);vertex.resize(169);incident.resize(N);
 auto H=[](int r,int c){return r*12+c;};auto V=[](int r,int c){return 156+r*13+c;};
 for(int r=0;r<13;r++)for(int c=0;c<13;c++){auto &v=vertex[r*13+c];if(c) v.push_back(H(r,c-1));if(c<12)v.push_back(H(r,c));if(r)v.push_back(V(r-1,c));if(r<12)v.push_back(V(r,c));}
 for(int r=0;r<12;r++)for(int c=0;c<12;c++){int id=r*12+c;cells.push_back({H(r,c),H(r+1,c),V(r,c),V(r,c+1)});if(s[r][c]!=' ')clue[id]=s[r][c]-'0';}
 for(int i=0;i<169;i++)for(int e:vertex[i])incident[e].push_back(i);
 }
 bool put(int e,int x,vector<int>&trail){if(val[e]==x)return true;if(val[e]>=0)return false;val[e]=x;trail.push_back(e);return true;}
 void undo(vector<int>&trail){for(int e:trail)val[e]=-1;}
 bool propagate(vector<int>&trail){bool change=true;while(change){change=false;
 for(int i=0;i<144;i++)if(clue[i]>=0){int ones=0,unk=0;for(int e:cells[i]){ones+=val[e]==1;unk+=val[e]<0;}int need=clue[i]-ones;if(need<0||need>unk)return false;if(unk&& (need==0||need==unk)){for(int e:cells[i])if(val[e]<0){if(!put(e,need==unk,trail))return false;change=true;}}}
 for(auto &v:vertex){int ones=0,unk=0;for(int e:v){ones+=val[e]==1;unk+=val[e]<0;}if(ones>2|| (ones==1&&unk==0)|| (ones+unk<2&&ones>0))return false;int force=-1;if(ones==2|| (ones==0&&unk==1))force=0;else if(ones==1&&unk==1)force=1;if(force>=0){for(int e:v)if(val[e]<0){if(!put(e,force,trail))return false;change=true;}}}
 }return true;}
 bool loop(){int edges=0;vector<int>degree(169);for(int i=0;i<169;i++)for(int e:vertex[i])if(val[e]==1)degree[i]++;for(int e=0;e<N;e++)edges+=val[e]==1;if(!edges)return false;vector<char>vis(169);int start=-1;for(int i=0;i<169;i++)if(degree[i]){start=i;break;}vector<int>st={start};vis[start]=1;while(!st.empty()){int v=st.back();st.pop_back();for(int e:vertex[v])if(val[e]==1)for(int w:incident[e])if(!vis[w])vis[w]=1,st.push_back(w);}for(int i=0;i<169;i++)if(degree[i]&&!vis[i])return false;return true;}
 void dfs(){if(found>=6)return;if((++calls&1023)==0 && double(clock()-started)/CLOCKS_PER_SEC>1.5)throw 2;vector<int>trail;if(!propagate(trail)){undo(trail);return;}int best=-1,bscore=-1;for(int e=0;e<N;e++)if(val[e]<0){int score=0;for(int v:incident[e]){int unknown=0;for(int a:vertex[v])unknown+=val[a]<0;score+=10-unknown;}for(int i=0;i<144;i++)if(clue[i]>=0){bool has=false;int unknown=0;for(int a:cells[i]){has|=a==e;unknown+=val[a]<0;}if(has)score+=30-3*unknown;}if(score>bscore)best=e,bscore=score;}
 if(best<0){if(loop())found++;undo(trail);return;}
 for(int x:{1,0}){vector<int>t;if(put(best,x,t))dfs();undo(t);if(found>=6)break;}undo(trail);
 }
};
int main(int argc,char**argv){double P=0;try{ifstream in(argv[1]);int typ;in>>typ;if(typ!=0&&typ!=1)throw 1;ifstream f(argv[2],ios::binary);string data((istreambuf_iterator<char>(f)),{});if(data.size()>10000)throw 1;vector<string>s;stringstream ss(data);string line;while(getline(ss,line)){if(!line.empty()&&line.back()=='\r')line.pop_back();s.push_back(line);}if(s.size()!=12)throw 1;
 const vector<string>templ={"?   ?   ??? ","?? ??  ?   ?","? ? ?  ?   ?","? ? ?  ???? ","? ? ?  ?    ","?   ?  ?    ","            ","?  ?   ?????","? ?      ?  ","??   ? ? ?  ","? ?  ? ? ?  ","?  ? ??? ?  "};int ones=0;for(int r=0;r<12;r++){if(s[r].size()!=12)throw 1;for(int c=0;c<12;c++){char z=s[r][c];if(templ[r][c]=='?'){if(z<(typ?'1':'0')||z>'3')throw 1;ones+=z=='1';}else if(z!=' ')throw 1;}}int cnt=-1;ifstream rf(argv[3]);if(rf){int known;rf>>known;string tmp;getline(rf,tmp);vector<string>board;while(getline(rf,tmp)){if(!tmp.empty()&&tmp.back()=='\r')tmp.pop_back();board.push_back(tmp);}if(board==s)cnt=known;}if(cnt<0){Solver sol(s);try{sol.dfs();cnt=sol.found;}catch(int){cnt=6;}}double u=ones/56.;if(cnt==0)P=0;else if(cnt>=6)P=1+9*u;else if(cnt==5)P=10+10*u;else if(cnt==4)P=20+10*u;else if(cnt==3)P=30+10*u;else if(cnt==2)P=40+10*u;else{P=50+50*u;if(P>60){double E=56-ones;P=E==0?100:min(100.,60+log(44.8/E));}}}catch(...){P=0;}printf("POINTS %.9f\n",P);}
