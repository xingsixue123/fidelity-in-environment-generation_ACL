#pragma once
#include "sat.h"
// Count connected nonempty degree-two edge sets, stopping at six.
inline int count_loops(const vector<pair<int,int>>& ends,const vector<vector<int>>& vertex,
                       const vector<array<int,4>>& cell,const vector<int>& clues){
    SAT sat(ends.size());
    auto constraint=[&](const vector<int>& e,int d){
        for(int mask=0;mask<(1<<(int)e.size());mask++){
            int cnt=__builtin_popcount((unsigned)mask);if(d<0?(cnt==0||cnt==2):cnt==d)continue;
            vector<int> clause;for(int j=0;j<(int)e.size();j++)clause.push_back(2*e[j]+((mask>>j)&1));sat.add(move(clause));
        }
    };
    for(auto& e:vertex)constraint(e,-1);
    for(size_t i=0;i<clues.size();i++)if(clues[i]>=0)constraint(vector<int>(cell[i].begin(),cell[i].end()),clues[i]);
    vector<int> nonempty;for(int i=0;i<(int)ends.size();i++)nonempty.push_back(2*i);sat.add(move(nonempty));
    int count=0;
    while(count<6&&sat.solve()){
        vector<char> seen(vertex.size());
        for(int start=0;start<(int)vertex.size()&&count<6;start++){
            bool selected=false;for(int e:vertex[start])selected|=sat.value[e]==1;if(seen[start]||!selected)continue;
            vector<int> q{start},component;vector<char> present(ends.size());seen[start]=1;
            for(size_t i=0;i<q.size();i++)for(int e:vertex[q[i]])if(sat.value[e]==1){
                if(!present[e]){present[e]=1;component.push_back(e);}
                auto [u,v]=ends[e];int next=u^v^q[i];if(!seen[next]){seen[next]=1;q.push_back(next);}
            }
            bool valid=true;for(size_t i=0;i<clues.size();i++)if(clues[i]>=0){int d=0;for(int e:cell[i])d+=present[e];if(d!=clues[i]){valid=false;break;}}
            if(valid)count++;
            // Any single-loop solution containing this complete cycle must equal
            // this cycle. It has now either been counted or proved clue-invalid.
            vector<int> block;for(int e:component)block.push_back(2*e+1);sat.add(move(block));
        }
    }
    return count;
}
