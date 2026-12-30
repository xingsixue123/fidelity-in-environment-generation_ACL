#include "common.hpp"
#include "sat.hpp"
// Degree/clue constraints are CNF. Lazy cycle implications enforce one component.
struct LoopCounter {
    SAT sat;
    vector<pair<int,int>> ends;
    vector<vector<int>> incident;
    int rows,cols,E,V;
    int h(int r,int c){return r*cols+c;}
    int v(int r,int c){return (rows+1)*cols+r*(cols+1)+c;}
    void cardinality(const vector<int>&es,int target){
        int n=es.size();
        for(int mask=1;mask<(1<<n);mask++){
            int bits=__builtin_popcount((unsigned)mask);
            if(bits==target+1){vector<int>c;for(int i=0;i<n;i++)if(mask>>i&1)c.push_back(2*es[i]+1);sat.add(c);}
            if(bits==n-target+1){vector<int>c;for(int i=0;i<n;i++)if(mask>>i&1)c.push_back(2*es[i]);sat.add(c);}
        }
    }
    LoopCounter(const vector<string>&g):rows(g.size()),cols(g[0].size()){
        E=(rows+1)*cols+rows*(cols+1);V=(rows+1)*(cols+1);ends.resize(E);incident.resize(V);
        for(int e=0;e<E;e++)sat.variable();
        for(int r=0;r<=rows;r++)for(int c=0;c<cols;c++)ends[h(r,c)]={r*(cols+1)+c,r*(cols+1)+c+1};
        for(int r=0;r<rows;r++)for(int c=0;c<=cols;c++)ends[v(r,c)]={r*(cols+1)+c,(r+1)*(cols+1)+c};
        for(int e=0;e<E;e++){auto[a,b]=ends[e];incident[a].push_back(e);incident[b].push_back(e);}
        for(auto&es:incident){
            for(int e:es){vector<int>c{2*e+1};for(int f:es)if(e!=f)c.push_back(2*f);sat.add(c);}
            for(int i=0;i<(int)es.size();i++)for(int j=0;j<i;j++)for(int k=0;k<j;k++)sat.add({2*es[i]+1,2*es[j]+1,2*es[k]+1});
        }
        for(int r=0;r<rows;r++)for(int c=0;c<cols;c++)if(g[r][c]!=' ')cardinality({h(r,c),h(r+1,c),v(r,c),v(r,c+1)},g[r][c]-'0');
        vector<int>nonempty;for(int e=0;e<E;e++)nonempty.push_back(2*e);sat.add(nonempty);
    }
    int count_solutions(){
        int count=0;set<vector<int>>constrained;
        while(count<6&&sat.solve()){
            DSU d(V);vector<int>selected;
            for(int e=0;e<E;e++)if(sat.selected(e)){selected.push_back(e);d.join(ends[e].first,ends[e].second);}
            map<int,vector<int>>components;for(int e:selected)components[d.find(ends[e].first)].push_back(e);
            if(components.size()==1){count++;vector<int>block;for(int e:selected)block.push_back(2*e+1);sat.add(block);}
            else for(auto&[root,es]:components){
                if(!constrained.insert(es).second)continue;
                int z=sat.variable();vector<int>clause{2*z};vector<bool>inside(E);
                for(int e:es){clause.push_back(2*e+1);inside[e]=true;}sat.add(clause);
                for(int e=0;e<E;e++)if(!inside[e])sat.add({2*z+1,2*e+1});
            }
        }return count;
    }
};
int main(int argc,char**argv){return checked(argc,argv,[](char**v)->long double{
    static const vector<string>templ={"?   ?   ??? ","?? ??  ?   ?","? ? ?  ?   ?","? ? ?  ???? ","? ? ?  ?    ","?   ?  ?    ","            ","?  ?   ?????","? ?      ?  ","??   ? ? ?  ","? ?  ? ? ?  ","?  ? ??? ?  "};
    Reader in(v[1]),out(v[2],1024);int mode=in.integer(0,1),ones=0;vector<string>g(12);
    for(int r=0;r<12;r++){need(out.line(g[r],13));need(g[r].size()==12);for(int c=0;c<12;c++){
        if(templ[r][c]==' ')need(g[r][c]==' ');else{need(g[r][c]>='0'+mode&&g[r][c]<='3');ones+=g[r][c]=='1';}}}
    string extra;need(!out.line(extra,1));LoopCounter solver(g);int c=solver.count_solutions();long double u=ones/56.L;
    if(c==0)return 0;if(c>=6)return 1+9*u;if(c>=2)return 60-10*c+10*u;
    long double low=50+50*u,E=56-ones;return minimize_score(E,44.8L,low);
});}
