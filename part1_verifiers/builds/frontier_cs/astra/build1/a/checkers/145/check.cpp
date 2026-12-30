#include "common.h"
#include "sat.h"
static const vector<string> pattern={
"?   ?   ??? ","?? ??  ?   ?","? ? ?  ?   ?","? ? ?  ???? ",
"? ? ?  ?    ","?   ?  ?    ","            ","?  ?   ?????",
"? ?      ?  ","??   ? ? ?  ","? ?  ? ? ?  ","?  ? ??? ?  "};
int count_loops(const vector<string>& puzzle){
    const int E=312;SAT sat(E);vector<pair<int,int>> ends(1);vector<vector<int>> vertex(169);array<array<int,4>,144> cell;
    auto h=[](int r,int c){return r*12+c+1;};auto v=[](int r,int c){return 156+r*13+c+1;};
    for(int r=0;r<=12;r++)for(int c=0;c<12;c++)ends.push_back({r*13+c,r*13+c+1});
    for(int r=0;r<12;r++)for(int c=0;c<=12;c++)ends.push_back({r*13+c,(r+1)*13+c});
    for(int e=1;e<=E;e++){auto [a,b]=ends[e];vertex[a].push_back(e);vertex[b].push_back(e);}
    auto cardinality=[&](const vector<int>& es,int target,bool degree){
        for(int mask=0;mask<(1<<es.size());mask++){int c=__builtin_popcount((unsigned)mask);if(degree?(c==0||c==2):(c==target))continue;
            vector<int> clause;for(size_t j=0;j<es.size();j++)clause.push_back((mask>>j&1)?-es[j]:es[j]);sat.add(move(clause));}
    };
    for(auto& es:vertex)cardinality(es,0,true);
    for(int r=0;r<12;r++)for(int c=0;c<12;c++){
        cell[r*12+c]={h(r,c),h(r+1,c),v(r,c),v(r,c+1)};
        if(puzzle[r][c]!=' ')cardinality(vector<int>(cell[r*12+c].begin(),cell[r*12+c].end()),puzzle[r][c]-'0',false);
    }
    vector<int> nonempty(E);iota(nonempty.begin(),nonempty.end(),1);sat.add(move(nonempty));int count=0;
    while(sat.solve()){
        vector<bool> used(E+1),model(E+1);for(int e=1;e<=E;e++)model[e]=sat.selected(e);
        vector<vector<int>> cuts;
        for(int e=1;e<=E;e++)if(model[e]&&!used[e]){
            vector<int> loop={e};used[e]=true;
            for(size_t i=0;i<loop.size();i++)for(int x:{ends[loop[i]].first,ends[loop[i]].second})for(int t:vertex[x])if(model[t]&&!used[t]){used[t]=true;loop.push_back(t);}
            vector<bool> in(E+1);for(int t:loop)in[t]=true;bool valid=true;
            for(int r=0;r<12;r++)for(int c=0;c<12;c++)if(puzzle[r][c]!=' '){int num=0;for(int t:cell[r*12+c])num+=in[t];if(num!=puzzle[r][c]-'0')valid=false;}
            if(valid&&++count==6)return 6;
            for(int& t:loop)t=-t;cuts.push_back(move(loop));
        }
        // A degree-two cycle can never be part of a larger single cycle.
        // Block it after either counting it, or proving it violates a clue.
        for(auto& cut:cuts)sat.add(move(cut));
    }
    return count;
}
int main(int argc,char** argv){return checker_main(argc,argv,[](char** a){
    Tokens in(a[1]);int mode=in.integer(0,1);in.end();auto p=lines(read_file(a[2],512));require(p.size()==12);int ones=0;
    for(int r=0;r<12;r++){require(p[r].size()==12);for(int c=0;c<12;c++){
        if(pattern[r][c]==' ')require(p[r][c]==' ');else{require(p[r][c]>='0'+mode&&p[r][c]<='3');ones+=p[r][c]=='1';}}}
    int count=count_loops(p);double u=ones/56.0;
    if(count==0)return 0.0;if(count>=6)return 1+9*u;
    if(count>=2)return (6-count)*10+10*u;
    double low=50+50*u;return minimizing(56-ones,44.8,low);
});}
