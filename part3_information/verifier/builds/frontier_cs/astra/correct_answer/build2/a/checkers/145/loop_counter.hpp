#pragma once
#include "sat.hpp"
// Return min(6, number of undirected, nonempty single-loop edge sets).
inline int count_loops(int height,int width,const vector<int>&clues){
    SAT sat;vector<pair<int,int>>edges;int vertices=(height+1)*(width+1);
    vector<vector<int>>inc(vertices),H(height+1,vector<int>(width)),V(height,vector<int>(width+1));
    auto edge=[&](int x,int y){int id=sat.new_var();edges.emplace_back(x,y);inc[x].push_back(id);inc[y].push_back(id);return id;};
    for(int r=0;r<=height;++r)for(int c=0;c<width;++c)H[r][c]=edge(r*(width+1)+c,r*(width+1)+c+1);
    for(int r=0;r<height;++r)for(int c=0;c<=width;++c)V[r][c]=edge(r*(width+1)+c,(r+1)*(width+1)+c);
    auto constraint=[&](const vector<int>&es,int target){
        for(int mask=0;mask<(1<<es.size());++mask){
            int cnt=__builtin_popcount(unsigned(mask));if(target<0?(cnt==0||cnt==2):cnt==target)continue;
            vector<int>cl;for(size_t i=0;i<es.size();++i)cl.push_back(mask>>i&1?-es[i]:es[i]);sat.add(move(cl));
        }
    };
    for(auto&es:inc)constraint(es,-1);
    for(int r=0;r<height;++r)for(int c=0;c<width;++c)if(clues[r*width+c]>=0)
        constraint({H[r][c],H[r+1][c],V[r][c],V[r][c+1]},clues[r*width+c]);
    int edge_count=edges.size();vector<int>nonempty(edge_count);iota(nonempty.begin(),nonempty.end(),1);sat.add(nonempty);
    int count=0;vector<int>model;
    while(count<6&&sat.solve(model)){
        DSU d(vertices);for(int e=0;e<edge_count;++e)if(model[e])d.join(edges[e].first,edges[e].second);
        map<int,vector<int>>cycles;for(int e=0;e<edge_count;++e)if(model[e])cycles[d.root(edges[e].first)].push_back(e+1);
        if(cycles.size()==1){
            ++count;vector<int>block;for(int e:cycles.begin()->second)block.push_back(-e);sat.add(move(block));
        }else{
            // If every edge of a cycle is present, every edge outside it must
            // be absent. This excludes multiple loops without excluding a
            // legitimate solution equal to this cycle alone.
            for(auto&kv:cycles){
                int z=sat.new_var();vector<int>cl={z};vector<bool>member(edge_count+1);
                for(int e:kv.second){cl.push_back(-e);member[e]=true;}sat.add(move(cl));
                for(int e=1;e<=edge_count;++e)if(!member[e])sat.add({-z,-e});
            }
        }
    }
    return count;
}
