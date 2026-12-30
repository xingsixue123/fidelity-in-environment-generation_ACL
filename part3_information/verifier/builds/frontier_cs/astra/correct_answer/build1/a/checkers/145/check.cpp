#include "common.hpp"
#include "sat.hpp"
// Grid incidence model used by the exact capped solution counter.
struct LoopModel {
    struct Constraint {vector<int> e; int target;}; // -1: vertex degree 0 or 2
    vector<Constraint> cons;
    array<int,312> from,to;
    LoopModel(const vector<string>& board) {
        auto h=[](int r,int c){return r*12+c;};
        auto v=[](int r,int c){return 156+r*13+c;};
        for(int r=0;r<=12;++r)for(int c=0;c<12;++c){int e=h(r,c); from[e]=r*13+c; to[e]=r*13+c+1;}
        for(int r=0;r<12;++r)for(int c=0;c<=12;++c){int e=v(r,c); from[e]=r*13+c; to[e]=(r+1)*13+c;}
        for(int r=0;r<=12;++r)for(int c=0;c<=12;++c) {
            Constraint z; z.target=-1;
            if(r)z.e.push_back(v(r-1,c));
            if(r<12)z.e.push_back(v(r,c));
            if(c)z.e.push_back(h(r,c-1));
            if(c<12)z.e.push_back(h(r,c));
            cons.push_back(z);
        }
        for(int r=0;r<12;++r)for(int c=0;c<12;++c)if(board[r][c]!=' ')cons.push_back({{h(r,c),h(r+1,c),v(r,c),v(r,c+1)},board[r][c]-'0'});
    }
};
pair<int,bool> count_solutions(const vector<string>& b,const vector<pair<int,int>>& forced={}) {
    LoopModel model(b); SAT sat(312);
    for(auto& constraint:model.cons) {
        int k=constraint.e.size();
        for(int mask=0;mask<(1<<k);++mask) {
            int count=__builtin_popcount((unsigned)mask);
            if(constraint.target<0?(count==0||count==2):count==constraint.target)continue;
            vector<int> clause;for(int j=0;j<k;++j)clause.push_back(2*constraint.e[j]+((mask>>j)&1));sat.add(move(clause));
        }
    }
    vector<int> nonempty;for(int e=0;e<312;++e)nonempty.push_back(2*e);sat.add(move(nonempty));
    for(auto [e,value]:forced)sat.add({2*e+(value?0:1)});
    int c=0;
    while(c<6&&sat.solve()) {
        auto selected=sat.value;
        array<int,169> p;iota(p.begin(),p.end(),0);
        auto root=[&](int u){while(p[u]!=u){p[u]=p[p[u]];u=p[u];}return u;};
        for(int e=0;e<312;++e)if(selected[e])p[root(model.from[e])]=root(model.to[e]);
        map<int,vector<int>> components;
        for(int e=0;e<312;++e)if(selected[e])components[root(model.from[e])].push_back(e);
        if(components.size()==1) {
            ++c;vector<int> block;for(int e=0;e<312;++e)block.push_back(2*e+selected[e]);sat.add(move(block));
        } else {
            // A closed component cannot coexist with any selected outside edge.
            // These clauses still allow that component to be the only loop.
            for(auto& [r,edges]:components) {
                vector<int> clause;for(int e:edges)clause.push_back(2*e+1);
                for(int e=0;e<312;++e)if(selected[e]&&root(model.from[e])!=r){clause.push_back(2*e+1);sat.add(clause);clause.pop_back();}
            }
        }
    }
    return {c,sat.exhausted};
}
long double solve(char** av) {
    Tokens in(av[1],32); int mode=in.integer(0,1); in.finish();
    vector<string> b=lines(read_file(av[2],168)); need(b.size()==12);
    vector<string> pattern={"?   ?   ??? ","?? ??  ?   ?","? ? ?  ?   ?","? ? ?  ???? ","? ? ?  ?    ","?   ?  ?    ","            ","?  ?   ?????","? ?      ?  ","??   ? ? ?  ","? ?  ? ? ?  ","?  ? ??? ?  "};
    int ones=0;
    for(int r=0;r<12;++r){need(b[r].size()==12);for(int c=0;c<12;++c){if(pattern[r][c]==' ')need(b[r][c]==' ');else {need(b[r][c]>='0'+mode&&b[r][c]<='3');ones+=b[r][c]=='1';}}}
    auto [c,exhausted]=count_solutions(b);
    if(exhausted){cerr<<"Solution count unresolved within search budget\n";return 0;}
    long double u=ones/56.L;
    if(c==0)return 0;
    if(c>=6)return 1+9*u;
    if(c>=2)return (6-c)*10+10*u;
    long double low=50+50*u; return minimize_score(56-ones,44.8L,low);
}
int main(int c,char** v){return run_checker(c,v,solve);}
