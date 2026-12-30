#include <bits/stdc++.h>
using namespace std;

struct Constraint { vector<int> e; int target; bool vertex; };
vector<Constraint> cons;
vector<vector<int>> by_edge;
int ends1[312], ends2[312];
int found = 0;
long long nodes = 0;
bool timed_out = false;
chrono::steady_clock::time_point start_time;

bool propagate(array<int8_t,312>& s) {
    bool changed;
    do {
        changed = false;
        for (const auto &co: cons) {
            int one=0, unknown=0;
            for (int e: co.e) { one += s[e]==1; unknown += s[e]==-1; }
            if (!co.vertex) {
                if (one > co.target || one+unknown < co.target) return false;
                int force = -1;
                if (one == co.target) force=0;
                if (one+unknown == co.target) force=1;
                if (force >= 0) for (int e:co.e) if(s[e]==-1) s[e]=force,changed=true;
            } else {
                if (one > 2 || (one > 0 && one+unknown < 2)) return false;
                int force=-1;
                if (one==2 || (one==0 && unknown<=1)) force=0;
                if (one==1 && unknown==1) force=1;
                if (force>=0) for(int e:co.e) if(s[e]==-1) s[e]=force,changed=true;
            }
        }
    } while(changed);
    return true;
}

void dfs(array<int8_t,312> s) {
    if(found>=6 || timed_out) return;
    if ((++nodes & 4095)==0 && chrono::duration<double>(chrono::steady_clock::now()-start_time).count()>7.0) {
        timed_out=true; return;
    }
    if(!propagate(s)) return;
    int dsu[169],sz[169],selected=0,cycle=0;
    iota(dsu,dsu+169,0);
    fill(sz,sz+169,1);
    auto root=[&](int x) {while(dsu[x]!=x) x=dsu[x]=dsu[dsu[x]];return x;};
    for(int e=0;e<312;e++) if(s[e]==1) {
        selected++;
        int u=root(ends1[e]),v=root(ends2[e]);
        if(u==v) cycle=sz[u];
        else dsu[u]=v,sz[v]+=sz[u];
    }
    if(cycle) {
        if(selected!=cycle) return;
        for(int e=0;e<312;e++) if(s[e]==-1) s[e]=0;
        if(!propagate(s)) return;
    } else if(selected) {
        iota(dsu,dsu+169,0);
        for(int e=0;e<312;e++) if(s[e]!=0) {
            int u=root(ends1[e]),v=root(ends2[e]);
            if(u!=v) dsu[u]=v;
        }
        int component=-1;
        for(int e=0;e<312;e++) if(s[e]==1) {
            int u=root(ends1[e]);
            if(component<0) component=u;
            else if(component!=u) return;
        }
    }
    int chosen=-1, best=-100000;
    for(int e=0;e<312;e++) if(s[e]==-1) {
        int score=0;
        for(int ci:by_edge[e]) {
            const auto& co=cons[ci];
            int one=0, unknown=0;
            for(int ee:co.e) {one+=s[ee]==1; unknown+=s[ee]==-1;}
            if(!co.vertex) score += 40 + 8*(4-unknown) + 3*one;
            else score += 2*(4-unknown) + 2*one;
        }
        if(score>best) best=score,chosen=e;
    }
    if(chosen<0) {
        int total=0;
        vector<int> adj[169];
        for(int e=0;e<312;e++) if(s[e]==1) {
            total++;
            adj[ends1[e]].push_back(ends2[e]);
            adj[ends2[e]].push_back(ends1[e]);
        }
        if(!total) return;
        int first=-1;
        for(int i=0;i<169;i++) if(!adj[i].empty()) {first=i;break;}
        bool seen[169]={};
        queue<int> q; q.push(first);seen[first]=true;
        int vertices=0;
        while(!q.empty()) {
            int u=q.front();q.pop();vertices++;
            for(int v:adj[u]) if(!seen[v]) seen[v]=true,q.push(v);
        }
        if(vertices==total) found++;
        return;
    }
    s[chosen]=0;dfs(s);
    s[chosen]=1;dfs(s);
}

int main(int argc,char**argv) {
    auto zero=[](){cout << "POINTS 0\n";};
    if(argc<4) {zero();return 0;}
    ifstream input(argv[1]), output(argv[2]);
    output.seekg(0,ios::end);
    if(output.tellg()>1000) {zero();return 0;}
    output.seekg(0);
    int task;
    if(!(input>>task) || (task!=0 && task!=1)) {zero();return 0;}
    const vector<string> templ={
        "?   ?   ??? ","?? ??  ?   ?","? ? ?  ?   ?","? ? ?  ???? ",
        "? ? ?  ?    ","?   ?  ?    ","            ","?  ?   ?????",
        "? ?      ?  ","??   ? ? ?  ","? ?  ? ? ?  ","?  ? ??? ?  "};
    vector<string> lines;
    string line;
    while(getline(output,line)) {
        if(!line.empty() && line.back()=='\r') line.pop_back();
        lines.push_back(line);
        if(lines.size()>12) {zero();return 0;}
    }
    if(lines.size()!=12) {zero();return 0;}
    int ones=0;
    for(int r=0;r<12;r++) {
        if(lines[r].size()!=12) {zero();return 0;}
        for(int c=0;c<12;c++) {
            char v=lines[r][c];
            if(templ[r][c]=='?' ? (v<'0'+task || v>'3') : v!=' ') {zero();return 0;}
            ones+=v=='1';
        }
    }
    auto H=[](int r,int c){return r*12+c;};
    auto V=[](int r,int c){return 156+r*13+c;};
    for(int r=0;r<13;r++) for(int c=0;c<12;c++) ends1[H(r,c)]=r*13+c,ends2[H(r,c)]=r*13+c+1;
    for(int r=0;r<12;r++) for(int c=0;c<13;c++) ends1[V(r,c)]=r*13+c,ends2[V(r,c)]=(r+1)*13+c;
    for(int r=0;r<13;r++) for(int c=0;c<13;c++) {
        Constraint co;co.vertex=true;co.target=0;
        if(c>0) co.e.push_back(H(r,c-1));
        if(c<12) co.e.push_back(H(r,c));
        if(r>0) co.e.push_back(V(r-1,c));
        if(r<12) co.e.push_back(V(r,c));
        cons.push_back(co);
    }
    for(int r=0;r<12;r++) for(int c=0;c<12;c++) if(templ[r][c]=='?') {
        cons.push_back({{H(r,c),H(r+1,c),V(r,c),V(r,c+1)},lines[r][c]-'0',false});
    }
    by_edge.resize(312);
    for(int i=0;i<(int)cons.size();i++) for(int e:cons[i].e) by_edge[e].push_back(i);
    array<int8_t,312> state;state.fill(-1);
    start_time=chrono::steady_clock::now();
    dfs(state);
    if(timed_out) {zero();return 0;}
    double u=ones/56.0,L=0;
    if(found>=6) L=1+9*u;
    else if(found==5) L=10+10*u;
    else if(found==4) L=20+10*u;
    else if(found==3) L=30+10*u;
    else if(found==2) L=40+10*u;
    else if(found==1) {
        L=50+50*u;
        if(L>60) {
            int E=56-ones;
            L=E==0?100:min(100.0,60+log(44.8/E));
        }
    }
    cout<<fixed<<setprecision(12)<<"POINTS "<<L<<"\n";
}
