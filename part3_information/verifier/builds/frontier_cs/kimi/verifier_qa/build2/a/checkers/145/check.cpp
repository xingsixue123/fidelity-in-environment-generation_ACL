#include <bits/stdc++.h>
using namespace std;
#include "frontier_dp.hpp"

struct LoopCounter {
    static constexpr int N=12, V=13, E=312;
    vector<array<int,2>> ends;
    vector<array<int,4>> cellEdges;
    vector<int> clue, value, parent, dsuSize;
    vector<array<int,4>> incident;
    vector<unsigned char> degree;
    vector<pair<int,int>> changes;
    vector<array<int,4>> unions;
    int assigned=0, selected=0, solutions=0;
    unsigned visits = 0;
    bool aborted = false;
    bool closing=false;

    LoopCounter(const vector<string> &grid) : cellEdges(144), clue(144,-1), value(E,-1), parent(169), dsuSize(169,1), incident(169), degree(169) {
        auto edge = [&](int a,int b) { int id=ends.size(); ends.push_back({a,b}); return id; };
        vector<vector<int>> horizontal(13,vector<int>(12)), vertical(12,vector<int>(13));
        for (int r=0;r<13;++r) for (int c=0;c<12;++c) horizontal[r][c]=edge(r*13+c,r*13+c+1);
        for (int r=0;r<12;++r) for (int c=0;c<13;++c) vertical[r][c]=edge(r*13+c,(r+1)*13+c);
        for (int r=0;r<12;++r) for (int c=0;c<12;++c) {
            int z=r*12+c;
            cellEdges[z]={horizontal[r][c],vertical[r][c+1],horizontal[r+1][c],vertical[r][c]};
            if (grid[r][c]!=' ') clue[z]=grid[r][c]-'0';
        }
        for (int e=0;e<E;++e) for (int side=0;side<2;++side) {
            int v=ends[e][side]; incident[v][degree[v]++]=e;
        }
        iota(parent.begin(),parent.end(),0);
    }
    int root(int x) { while (parent[x]!=x) x=parent[x]; return x; }
    bool setEdge(int e,int v) {
        if (value[e]>=0) return value[e]==v;
        changes.push_back({e,value[e]}); value[e]=v; ++assigned;
        if (!v) return true;
        ++selected;
        int a=root(ends[e][0]),b=root(ends[e][1]);
        if (a==b) { closing=true; return true; }
        if (dsuSize[a]<dsuSize[b]) swap(a,b);
        unions.push_back({b,parent[b],a,dsuSize[a]});
        parent[b]=a; dsuSize[a]+=dsuSize[b];
        return true;
    }
    bool propagate() {
        bool changed=true;
        bool wasClosing=closing;
        while (changed) {
            changed=false;
            if (closing && !wasClosing) for (int e=0;e<E;++e) if (value[e]<0) {
                if (!setEdge(e,0)) return false;
                changed=true;
            }
            for (int z=0;z<144;++z) if (clue[z]>=0) {
                int ones=0,unknown=0;
                for (int e:cellEdges[z]) ones+=value[e]==1, unknown+=value[e]<0;
                if (ones>clue[z] || ones+unknown<clue[z]) return false;
                if (unknown && (ones==clue[z] || ones+unknown==clue[z])) {
                    int v=ones==clue[z]?0:1;
                    for (int e:cellEdges[z]) if (value[e]<0) if (!setEdge(e,v)) return false;
                    changed=true;
                }
            }
            for (int v=0;v<169;++v) {
                int ones=0,unknown=0;
                int sz=degree[v];
                for (int i=0;i<sz;++i) {
                    int e=incident[v][i]; ones+=value[e]==1; unknown+=value[e]<0;
                }
                if (ones>2 || (ones==1 && unknown==0)) return false;
                int forced=-1;
                if (ones==2 || (ones==0 && unknown==1)) forced=0;
                if (ones==1 && unknown==1) forced=1;
                if (forced>=0 && unknown) {
                    for (int i=0;i<sz;++i) if (value[incident[v][i]]<0) if (!setEdge(incident[v][i],forced)) return false;
                    changed=true;
                }
            }
        }
        return true;
    }
    bool connectable() {
        array<int,169> possible;
        iota(possible.begin(),possible.end(),0);
        auto find=[&](int x){while(possible[x]!=x){possible[x]=possible[possible[x]];x=possible[x];}return x;};
        for(int e=0;e<E;++e)if(value[e]!=0){
            int a=find(ends[e][0]),b=find(ends[e][1]);
            if(a!=b)possible[b]=a;
        }
        int selectedRoot=-1;
        for(int e=0;e<E;++e)if(value[e]==1){
            int r=find(ends[e][0]);
            if(selectedRoot<0)selectedRoot=r;
            else if(selectedRoot!=r)return false;
        }
        return true;
    }
    void search() {
        if (solutions>=6) return;
        if (++visits > 200000) { aborted = true; return; }
        size_t changeMark=changes.size(),unionMark=unions.size();
        int assignedMark=assigned,selectedMark=selected; bool closingMark=closing;
        if (propagate() && connectable()) {
            if (assigned==E) {
                if (selected>0 && closing) ++solutions;
            } else {
                int best=-1,bestScore=-1;
                for (int z=0;z<144;++z) if (clue[z]>=0) {
                    int ones=0,unknown=0;
                    for (int e:cellEdges[z]) ones+=value[e]==1,unknown+=value[e]<0;
                    if (unknown) {
                        int score=100-abs(2*(clue[z]-ones)-unknown);
                        for (int e:cellEdges[z]) if (value[e]<0 && score>bestScore) best=e,bestScore=score;
                    }
                }
                if (best<0) for (int e=0;e<E;++e) if (value[e]<0) { best=e; break; }
                setEdge(best,1); search(); rollback(changeMark,unionMark,assignedMark,selectedMark,closingMark);
                if (aborted) { rollback(changeMark,unionMark,assignedMark,selectedMark,closingMark); return; }
                setEdge(best,0); search();
            }
        }
        rollback(changeMark,unionMark,assignedMark,selectedMark,closingMark);
    }
    void rollback(size_t cm,size_t um,int am,int sm,bool closingMark) {
        while (changes.size()>cm) { auto [e,v]=changes.back();changes.pop_back();value[e]=v; }
        while (unions.size()>um) { auto u=unions.back();unions.pop_back();parent[u[0]]=u[1];dsuSize[u[2]]=u[3]; }
        assigned=am;selected=sm;closing=closingMark;
    }
    int count() { search(); return solutions; }
};

int main(int argc,char **argv) {
    auto fail=[]{puts("POINTS 0");return 0;};
    if (argc<3) return fail();
    ifstream in(argv[1]);int mode;if(!(in>>mode))return fail();
    static const char *templ[12]={
        "?   ?   ??? ","?? ??  ?   ?","? ? ?  ?   ?","? ? ?  ???? ",
        "? ? ?  ?    ","?   ?  ?    ","            ","?  ?   ?????",
        "? ?      ?  ","??   ? ? ?  ","? ?  ? ? ?  ","?  ? ??? ?  "};
    ifstream out(argv[2],ios::binary);vector<string> grid(12);string line;
    for(int r=0;r<12;++r){
        if(!getline(out,line))return fail();
        if(!line.empty()&&line.back()=='\r')line.pop_back();
        auto allowed=[](char c){return c==' '||(c>='0'&&c<='3');};
        size_t first=0,last=line.size();
        while(first<last&&!allowed(line[first]))++first;
        while(last>first&&!allowed(line[last-1]))--last;
        line=line.substr(first,last-first);
        if(line.size()!=12)return fail();
        grid[r]=line;
    }
    while(getline(out,line)){if(!line.empty()&&line.back()=='\r')line.pop_back();if(!line.empty())return fail();}
    int ones=0;
    for(int r=0;r<12;++r)for(int c=0;c<12;++c){
        char expected=templ[r][c],got=grid[r][c];
        if(expected==' '){if(got!=' ')return fail();}
        else if(got<'0'+mode||got>'3')return fail();else ones+=got=='1';
    }
    LoopCounter counter(grid);int c=counter.count();
    if (counter.aborted) {
        FrontierLoopCounter fallback(grid);
        c = fallback.count();
    }
    double u=ones/56.0,points;
    if(c==0)points=0;
    else if(c>=6)points=1+9*u;
    else if(c==5)points=10+10*u;else if(c==4)points=20+10*u;
    else if(c==3)points=30+10*u;else if(c==2)points=40+10*u;
    else {
        double low=50+50*u,E=56-ones;
        points=E==0?100:(low<=60?low:min(100.0,60+log(44.8/E)));
    }
    printf("POINTS %.10f\n",points);
}
