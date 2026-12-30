#include "common.hpp"
#include "sat.hpp"
// Enumerate exact single-loop solutions using incremental SAT, capped at six.
struct LoopSolver {
    struct Constraint {vector<int> edges;int want;}; // -1 means degree 0 or 2
    int h,w,nv,nf,ne,solutions=0;clock_t start=clock();
    vector<array<int,2>> endpoints,faces;
    vector<Constraint> constraints;
    vector<vector<int>> incident;
    explicit LoopSolver(int h=12,int w=12):h(h),w(w),nv((h+1)*(w+1)),nf(h*w+1),ne((h+1)*w+h*(w+1)),incident(nv) {
        require(ne<=312);
        auto face=[&](int r,int c){return r<0||r>=h||c<0||c>=w?h*w:r*w+c;};
        auto add=[&](int u,int v,int f,int g){int id=endpoints.size();endpoints.push_back({u,v});faces.push_back({f,g});incident[u].push_back(id);incident[v].push_back(id);};
        for(int r=0;r<=h;++r)for(int c=0;c<w;++c)add(r*(w+1)+c,r*(w+1)+c+1,face(r-1,c),face(r,c));
        for(int r=0;r<h;++r)for(int c=0;c<=w;++c)add(r*(w+1)+c,(r+1)*(w+1)+c,face(r,c-1),face(r,c));
        for(auto es:incident)addConstraint(es,-1);
    }
    void addConstraint(vector<int> es,int want){constraints.push_back({move(es),want});}
    void clue(int r,int c,int d){addConstraint({r*w+c,(r+1)*w+c,(h+1)*w+r*(w+1)+c,(h+1)*w+r*(w+1)+c+1},d);}
    int count(){
        SAT sat(ne,start);
        for(const auto &c:constraints){int size=c.edges.size();for(int mask=0;mask<(1<<size);++mask){int on=__builtin_popcount((unsigned)mask);
            if(c.want<0?(on==0||on==2):on==c.want)continue;
            vector<int> clause;for(int i=0;i<size;++i)clause.push_back((mask>>i&1)?-c.edges[i]-1:c.edges[i]+1);sat.add(move(clause));}}
        vector<int> nonempty(ne);iota(nonempty.begin(),nonempty.end(),1);sat.add(nonempty);
        while(sat.solve()){
            auto model=sat.model();DSU dsu(nv);for(int e=0;e<ne;++e)if(model[e])dsu.join(endpoints[e][0],endpoints[e][1]);
            map<int,vector<int>> loops;for(int e=0;e<ne;++e)if(model[e])loops[dsu.find(endpoints[e][0])].push_back(e);
            for(auto &[root,edges]:loops){bool valid=true;vector<char> chosen(ne);vector<int> block;for(int e:edges){chosen[e]=1;block.push_back(-e-1);}
                for(const auto &c:constraints)if(c.want>=0){int on=0;for(int e:c.edges)on+=chosen[e];if(on!=c.want){valid=false;break;}}
                if(valid && ++solutions>=6)return solutions;
                // A single-loop solution containing this closed component must
                // equal it. Count it if valid, then exclude it in either case.
                sat.add(move(block));
            }
        }
        return solutions;
    }
};
const vector<string> puzzleTemplate={
    "?   ?   ??? ","?? ??  ?   ?","? ? ?  ?   ?","? ? ?  ???? ",
    "? ? ?  ?    ","?   ?  ?    ","            ","?  ?   ?????",
    "? ?      ?  ","??   ? ? ?  ","? ?  ? ? ?  ","?  ? ??? ?  "};
#ifndef LOOP_SOLVER_LIBRARY
int main(int argc,char **argv){return run_checker(argc,argv,[](char **a){
    Reader in(a[1]),out(a[2]);int mode=in.integer(0,1),ones=0;LoopSolver solver;
    auto allowed=[](char c){return c==' '||(c>='0'&&c<='3');};
    for(int r=0;r<12;++r){string line;require(out.line(line,1<<20));size_t begin=0,end=line.size();while(begin<end&&!allowed(line[begin]))++begin;while(end>begin&&!allowed(line[end-1]))--end;require(end-begin==12);
        for(int c=0;c<12;++c){char ch=line[begin+c];if(puzzleTemplate[r][c]==' ')require(ch==' ');else{require(ch>='0'+mode&&ch<='3');solver.clue(r,c,ch-'0');ones+=ch=='1';}}}
    string tail;while(out.line(tail,1<<20))require(tail.empty());
    int count=solver.count();double u=ones/56.0;if(count==0)return 0.0;if(count>=6)return 1+9*u;
    if(count>1)return (6-count)*10+10*u;
    double lower=50+50*u;return minimizing(56-ones,44.8,lower);
});}
#endif
