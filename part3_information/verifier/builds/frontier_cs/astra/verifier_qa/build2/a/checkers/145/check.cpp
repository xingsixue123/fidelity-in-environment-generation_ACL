#include "common.hpp"
#include "sat.hpp"
struct Solver {
    SAT sat{312};
    vector<array<int,4>> clueEdges;
    vector<int> clues;
    array<pair<int,int>,312> ends;
    int solutions=0;bool exhausted=false;
    int h(int r,int c){return r*12+c;}
    int v(int r,int c){return 156+r*13+c;}
    void cardinality(const vector<int>&edges,int allowed){
        for(int mask=0;mask<(1<<edges.size());++mask)if(!(allowed&(1<<__builtin_popcount(unsigned(mask))))){
            vector<int> clause;for(int j=0;j<int(edges.size());++j)clause.push_back(2*edges[j]+((mask>>j)&1));sat.add(move(clause));
        }
    }
    Solver(const vector<string>&p){
        for(int r=0;r<=12;++r)for(int c=0;c<12;++c)ends[h(r,c)]={r*13+c,r*13+c+1};
        for(int r=0;r<12;++r)for(int c=0;c<=12;++c)ends[v(r,c)]={r*13+c,(r+1)*13+c};
        for(int r=0;r<=12;++r)for(int c=0;c<=12;++c){vector<int> e;
            if(c>0)e.push_back(h(r,c-1));
            if(c<12)e.push_back(h(r,c));
            if(r>0)e.push_back(v(r-1,c));
            if(r<12)e.push_back(v(r,c));
            cardinality(e,(1<<0)|(1<<2));
        }
        for(int r=0;r<12;++r)for(int c=0;c<12;++c)if(p[r][c]!=' '){
            array<int,4>a={h(r,c),h(r+1,c),v(r,c),v(r,c+1)};
            clueEdges.push_back(a);clues.push_back(p[r][c]-'0');cardinality(vector<int>(a.begin(),a.end()),1<<(p[r][c]-'0'));
        }
        vector<int> nonempty;for(int i=0;i<312;++i)nonempty.push_back(2*i);sat.add(move(nonempty));
    }
    void search(){
        while(solutions<6&&sat.solve()){
            DSU d(169);for(int i=0;i<312;++i)if(sat.value[i])d.join(ends[i].first,ends[i].second);
            vector<vector<int>> cycles(169);
            for(int i=0;i<312;++i)if(sat.value[i])cycles[d.find(ends[i].first)].push_back(i);
            for(const auto &cycle:cycles)if(!cycle.empty()){
                array<bool,312> selected{};for(int e:cycle)selected[e]=true;bool valid=true;
                for(size_t j=0;j<clues.size();++j){int count=0;for(int e:clueEdges[j])count+=selected[e];if(count!=clues[j]){valid=false;break;}}
                if(valid)++solutions;
                // A fixed closed component cannot coexist with any other edges
                // in a single-loop solution. It is now counted or proved invalid.
                vector<int> block;for(int e:cycle)block.push_back(2*e+1);sat.add(move(block));
                if(solutions>=6)break;
            }
        }
        exhausted=sat.exhausted&&solutions<6;
    }
};
double check(const char *ip,const char *op,const char*) {
    Reader in(ip),out(op,1ull<<20);int mode=in.integer(0,1);
    vector<string>templ={"?   ?   ??? ","?? ??  ?   ?","? ? ?  ?   ?","? ? ?  ???? ","? ? ?  ?    ","?   ?  ?    ","            ","?  ?   ?????","? ?      ?  ","??   ? ? ?  ","? ?  ? ? ?  ","?  ? ??? ?  "};
    vector<string>p(12);int ones=0;
    auto allowed=[](char c){return c==' '||(c>='0'&&c<='3');};
    for(int r=0;r<12;++r){string s;require(out.line(s,1<<20));size_t a=0,b=s.size();while(a<b&&!allowed(s[a]))++a;while(b>a&&!allowed(s[b-1]))--b;p[r]=s.substr(a,b-a);require(p[r].size()==12);
        for(int c=0;c<12;++c){char ch=p[r][c];if(templ[r][c]==' ')require(ch==' ');else{require(ch>='0'+mode&&ch<='3');ones+=ch=='1';}}}
    string extra;while(out.line(extra,1<<20))require(extra.empty());
    Solver solver(p);solver.search();
    if(solver.exhausted){cerr<<"CHECKER_LIMIT: exact loop count did not finish; awarding zero\n";return 0;}
    int c=solver.solutions;double u=ones/56.0;
    if(c==0)return 0;if(c>=6)return 1+9*u;if(c>=2)return 60-10*c+10*u;
    return minimize_score(56-ones,44.8,50+50*u);
}
