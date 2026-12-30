#include "common.hpp"
struct Constraint{array<int,4> e{};int n=0;uint16_t allowed=0;};
struct State{array<int8_t,312> v;array<uint16_t,225>d;State(){v.fill(-1);d.fill(0);}};
struct Solver{
    vector<Constraint>cs;array<vector<pair<int,int>>,312>adj;
    array<int,312>eu,ev;int edges=0,solutions=0;uint64_t nodes=0;clock_t start=clock();
    uint16_t support[4][2]{};
    Solver(){for(int j=0;j<4;j++)for(int mask=0;mask<16;mask++)support[j][(mask>>j)&1]|=1u<<mask;}
    void constraint(vector<int> es,int clue){
        Constraint c;c.n=es.size();copy(es.begin(),es.end(),c.e.begin());
        for(int mask=0;mask<(1<<c.n);mask++){int cnt=__builtin_popcount((unsigned)mask);if(clue<0?(cnt==0||cnt==2):(cnt==clue))c.allowed|=1u<<mask;}
        for(int j=0;j<c.n;j++)adj[c.e[j]].push_back({cs.size(),j});cs.push_back(c);
    }
    bool assign(State&s,int e,int v,vector<int>&q){
        if(s.v[e]>=0)return s.v[e]==v;s.v[e]=v;
        for(auto [c,j]:adj[e]){uint16_t d=s.d[c]&support[j][v];if(!d)return false;if(d!=s.d[c]){s.d[c]=d;q.push_back(c);}}return true;
    }
    bool propagate(State&s,vector<int>&q){
        for(size_t i=0;i<q.size();i++){
            int c=q[i];for(int j=0;j<cs[c].n;j++)if(s.v[cs[c].e[j]]<0){
                if(!(s.d[c]&support[j][0])){if(!assign(s,cs[c].e[j],1,q))return false;}
                else if(!(s.d[c]&support[j][1])){if(!assign(s,cs[c].e[j],0,q))return false;}
            }
        }return true;
    }
    void dfs(State s,vector<int> q){
        if(solutions>=6)return;
        if((++nodes&1023)==0)require(double(clock()-start)/CLOCKS_PER_SEC<8.0);
        if(!propagate(s,q))return;
        // Any closed selected component must already be the entire eventual loop.
        DSU dsu(169);int cycle=-1;
        for(int e=0;e<edges;e++)if(s.v[e]==1&&!dsu.join(eu[e],ev[e]))cycle=eu[e];
        if(cycle>=0){
            int root=dsu.find(cycle);for(int e=0;e<edges;e++)if(s.v[e]==1&&dsu.find(eu[e])!=root)return;
            q.clear();for(int e=0;e<edges;e++)if(s.v[e]<0&&!assign(s,e,0,q))return;
            if(propagate(s,q))++solutions;return;
        }
        int best=-1,options=100;double bestTie=-1;
        for(size_t c=0;c<cs.size();c++){
            int num=__builtin_popcount(s.d[c]);if(num<=1)continue;
            double tie=0;for(int j=0;j<cs[c].n;j++)if(s.v[cs[c].e[j]]<0){int e=cs[c].e[j];for(auto [cc,jj]:adj[e])tie+=1.0/__builtin_popcount(s.d[cc]);}
            if(num<options||(num==options&&tie>bestTie)){best=c;options=num;bestTie=tie;}
        }
        if(best<0)return; // all-zero edge assignment is not a loop
        uint16_t choices=s.d[best];
        while(choices&&solutions<6){int mask=__builtin_ctz((unsigned)choices);choices&=choices-1;State child=s;q.clear();bool ok=true;
            for(int j=0;j<cs[best].n;j++)if(!assign(child,cs[best].e[j],(mask>>j)&1,q)){ok=false;break;}
            if(ok)dfs(child,move(q));
        }
    }
};
double check(int argc,char**argv){
    require(argc==4);Reader in(argv[1]),out(argv[2],4096);int mode=in.integer(0,1);
    vector<string>pat={"?   ?   ??? ","?? ??  ?   ?","? ? ?  ?   ?","? ? ?  ???? ","? ? ?  ?    ","?   ?  ?    ","            ","?  ?   ?????","? ?      ?  ","??   ? ? ?  ","? ?  ? ? ?  ","?  ? ??? ?  "};
    vector<string>a(12);int ones=0;
    for(int i=0;i<12;i++){require(out.line(a[i],12));require(a[i].size()==12);for(int j=0;j<12;j++)if(pat[i][j]==' '){require(a[i][j]==' ');}else{require(a[i][j]>='0'+mode&&a[i][j]<='3');ones+=a[i][j]=='1';}}
    require(out.get()==EOF);Solver s;int H[13][12],V[12][13];vector<int>inc[169];
    auto edge=[&](int u,int v){int e=s.edges++;s.eu[e]=u;s.ev[e]=v;inc[u].push_back(e);inc[v].push_back(e);return e;};
    for(int r=0;r<=12;r++)for(int c=0;c<12;c++)H[r][c]=edge(r*13+c,r*13+c+1);
    for(int r=0;r<12;r++)for(int c=0;c<=12;c++)V[r][c]=edge(r*13+c,(r+1)*13+c);
    for(auto&es:inc)s.constraint(es,-1);
    for(int r=0;r<12;r++)for(int c=0;c<12;c++)if(pat[r][c]=='?')s.constraint({H[r][c],H[r+1][c],V[r][c],V[r][c+1]},a[r][c]-'0');
    State st;vector<int>q;for(size_t i=0;i<s.cs.size();i++){st.d[i]=s.cs[i].allowed;q.push_back(i);}s.dfs(st,move(q));
    int c=s.solutions;double u=ones/56.0;
    if(!c)return 0;if(c>=6)return 1+9*u;if(c>=2)return (6-c)*10+10*u;
    double low=50+50*u;return minimizing(56-ones,44.8,low);
}
int main(int argc,char**argv){try{points(check(argc,argv));}catch(...){points(0);}}
