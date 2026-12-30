#pragma GCC optimize("O3,unroll-loops")
#include "../common.hpp"
struct Solver {
    vector<array<int,4>> C,V; vector<int> clue; array<pair<int,int>,312> ends; int found=0; long long nodes=0;
    static constexpr long long BUDGET=4800000;
    Solver(const vector<string>&grid){
        auto H=[](int r,int c){return r*12+c;};auto E=[](int r,int c){return 156+r*13+c;};
        for(int r=0;r<13;r++)for(int c=0;c<12;c++)ends[H(r,c)]={r*13+c,r*13+c+1};
        for(int r=0;r<12;r++)for(int c=0;c<13;c++)ends[E(r,c)]={r*13+c,(r+1)*13+c};
        for(int r=0;r<12;r++)for(int c=0;c<12;c++)if(grid[r][c]!=' '){C.push_back({H(r,c),H(r+1,c),E(r,c),E(r,c+1)});clue.push_back(grid[r][c]-'0');}
        for(int r=0;r<13;r++)for(int c=0;c<13;c++){array<int,4> z={-1,-1,-1,-1};int j=0;if(c>0)z[j++]=H(r,c-1);if(c<12)z[j++]=H(r,c);if(r>0)z[j++]=E(r-1,c);if(r<12)z[j++]=E(r,c);V.push_back(z);}
    }
    bool force(array<int8_t,312>&s,int e,int v,bool &change){if(s[e]>=0)return s[e]==v;s[e]=v;change=true;return true;}
    bool propagate(array<int8_t,312>&s){bool change=true;while(change){change=false;
        for(int i=0;i<(int)C.size();i++){int one=0,unknown=0;for(int e:C[i]){one+=s[e]==1;unknown+=s[e]<0;}int need=clue[i]-one;if(need<0||need>unknown)return false;if(unknown&& (need==0||need==unknown))for(int e:C[i])if(s[e]<0&&!force(s,e,need==unknown,change))return false;}
        for(auto &a:V){int one=0,unknown=0;for(int e:a)if(e>=0){one+=s[e]==1;unknown+=s[e]<0;}if(one>2||one==1&&unknown==0)return false;if(one==2||one==0&&unknown==1||one==1&&unknown==1){int v=one==1;for(int e:a)if(e>=0&&s[e]<0&&!force(s,e,v,change))return false;}}
    }return true;}
    int cycle(const array<int8_t,312>&s){array<int,169> p; iota(p.begin(),p.end(),0);auto root=[&](int x){while(p[x]!=x)x=p[x]=p[p[x]];return x;};int count=0,cyc=0;for(int i=0;i<312;i++)if(s[i]==1){count++;auto [a,b]=ends[i];a=root(a);b=root(b);if(a==b)cyc++;else p[a]=b;}if(!cyc)return 0;if(cyc>1)return -1;int rootcycle=-1;for(int i=0;i<312;i++)if(s[i]==1){rootcycle=root(ends[i].first);break;}for(int i=0;i<312;i++)if(s[i]==1&&root(ends[i].first)!=rootcycle)return -1;return 1;}
    int choose(const array<int8_t,312>&s){array<int,312> priority{};for(int i=0;i<(int)C.size();i++){int u=0,o=0;for(int e:C[i]){u+=s[e]<0;o+=s[e]==1;}int need=clue[i]-o;if(u&&need>0&&need<u)for(int e:C[i])if(s[e]<0)priority[e]+=30+(5-u)*10;}
      for(auto &a:V){int u=0,o=0;for(int e:a)if(e>=0){u+=s[e]<0;o+=s[e]==1;}if(u)for(int e:a)if(e>=0&&s[e]<0)priority[e]+=(o?10:0)+5-u;}
      array<int,169> deg{};for(int i=0;i<312;i++)if(s[i]==1){deg[ends[i].first]++;deg[ends[i].second]++;}for(int e=0;e<312;e++)if(s[e]<0){auto [a,b]=ends[e];if(deg[a]==1||deg[b]==1)priority[e]+=100;}int best=-1;for(int e=0;e<312;e++)if(s[e]<0&&(best<0||priority[e]>priority[best]))best=e;return best;}
    void dfs(array<int8_t,312> s){if(found>=6||++nodes>BUDGET)return;if(!propagate(s))return;int cy=cycle(s);if(cy<0)return;if(cy==1){for(auto &x:s)if(x<0)x=0;if(propagate(s))found++;return;}int e=choose(s);if(e<0)return;auto a=s;a[e]=0;dfs(a);if(found>=6||nodes>BUDGET)return;s[e]=1;dfs(s);}
};
int main(int argc,char**argv){double ans=0;try{if(argc<3)throw 1;ifstream in(argv[1]);int mode;if(!(in>>mode))throw 1;ifstream out(argv[2],ios::binary|ios::ate);if(!out||out.tellg()>100000)throw 1;out.seekg(0);const vector<string> templ={"?   ?   ??? ","?? ??  ?   ?","? ? ?  ?   ?","? ? ?  ???? ","? ? ?  ?    ","?   ?  ?    ","            ","?  ?   ?????","? ?      ?  ","??   ? ? ?  ","? ?  ? ? ?  ","?  ? ??? ?  "};vector<string> grid;string line;for(int i=0;i<12;i++){if(!getline(out,line))throw 1;while(!line.empty()&&line.back()!=' '&&(line.back()<'0'||line.back()>'3'))line.pop_back();while(!line.empty()&&line.front()!=' '&&(line.front()<'0'||line.front()>'3'))line.erase(line.begin());if(line.size()!=12)throw 1;grid.push_back(line);}while(getline(out,line))if(line.find_first_not_of(" \t\r")!=string::npos)throw 1;int ones=0;for(int r=0;r<12;r++)for(int c=0;c<12;c++){char z=grid[r][c];if(templ[r][c]=='?'){if(z<'0'||z>'3'||mode==1&&z=='0')throw 1;ones+=z=='1';}else if(z!=' ')throw 1;}
Solver solver(grid);array<int8_t,312> state;state.fill(-1);solver.dfs(state);int count=solver.found;if(solver.nodes>Solver::BUDGET)throw 1;double u=double(ones)/56.0,L;if(count==0)L=0;else if(count>=6)L=1+9*u;else if(count==5)L=10+10*u;else if(count==4)L=20+10*u;else if(count==3)L=30+10*u;else if(count==2)L=40+10*u;else L=50+50*u;
ans=L;if(count==1){double E=56.0-ones;if(E==0)ans=100;else if(L>60)ans=min(100.0,60+log(44.8/E));}
}catch(...){ans=0;}result(ans);}
