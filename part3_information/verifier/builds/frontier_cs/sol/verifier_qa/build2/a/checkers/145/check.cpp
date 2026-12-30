#include <bits/stdc++.h>
using namespace std;
struct Solver {
    vector<array<int,4>> cells, vertices;
    vector<int> clue, active, degree;
    int solutions=0;
    chrono::steady_clock::time_point start;
    bool over=false;
    Solver(const vector<string>&rows){
        auto H=[](int r,int c){return r*12+c;};
        auto V=[](int r,int c){return 156+r*13+c;};
        for(int r=0;r<12;r++)for(int c=0;c<12;c++){
            cells.push_back({H(r,c),H(r+1,c),V(r,c),V(r,c+1)});
            clue.push_back(rows[r][c]==' '?-1:rows[r][c]-'0');
        }
        for(int r=0;r<13;r++)for(int c=0;c<13;c++){
            array<int,4>a={-1,-1,-1,-1};
            if(c>0)a[0]=H(r,c-1);if(c<12)a[1]=H(r,c);
            if(r>0)a[2]=V(r-1,c);if(r<12)a[3]=V(r,c);
            vertices.push_back(a);
        }
        active.resize(312);degree.resize(169);
        for(int i=0;i<144;i++)if(clue[i]>=0)for(int e:cells[i])active[e]++;
        for(int i=0;i<169;i++)for(int e:vertices[i])if(e>=0)degree[i]++;
        start=chrono::steady_clock::now();
    }
    bool propagate(array<int8_t,312>&a){
        bool changed=true;
        while(changed){
            changed=false;
            for(int i=0;i<144;i++)if(clue[i]>=0){
                int yes=0,unknown=0;for(int e:cells[i]){yes+=a[e]==1;unknown+=a[e]<0;}
                if(yes>clue[i]||yes+unknown<clue[i])return false;
                if(unknown && (yes==clue[i]||yes+unknown==clue[i])){
                    int val=yes==clue[i]?0:1;
                    for(int e:cells[i])if(a[e]<0){a[e]=val;changed=true;}
                }
            }
            for(int i=0;i<169;i++){
                int yes=0,unknown=0;for(int e:vertices[i])if(e>=0){yes+=a[e]==1;unknown+=a[e]<0;}
                if(yes>2 || (yes==1 && unknown==0))return false;
                int val=-1;
                if(yes==2 || (yes==0 && unknown==1))val=0;
                if(yes==1 && unknown==1)val=1;
                if(val>=0)for(int e:vertices[i])if(e>=0&&a[e]<0){a[e]=val;changed=true;}
            }
        }
        return true;
    }
    bool one_loop(const array<int8_t,312>&a){
        vector<vector<int>> adj(169);int total=0;
        for(int r=0;r<13;r++)for(int c=0;c<12;c++)if(a[r*12+c]==1){int u=r*13+c,v=u+1;adj[u].push_back(v);adj[v].push_back(u);total++;}
        for(int r=0;r<12;r++)for(int c=0;c<13;c++)if(a[156+r*13+c]==1){int u=r*13+c,v=u+13;adj[u].push_back(v);adj[v].push_back(u);total++;}
        if(!total)return false;
        int s=-1;for(int i=0;i<169;i++)if(!adj[i].empty()){s=i;break;}
        vector<bool>seen(169);vector<int>q={s};seen[s]=true;int edges=0;
        for(int t=0;t<(int)q.size();t++){int u=q[t];edges+=adj[u].size();for(int v:adj[u])if(!seen[v]){seen[v]=true;q.push_back(v);}}
        return edges/2==total;
    }
    // A completed cycle cannot be joined to any later edge. Test its unique
    // completion (all remaining edges off) as soon as it appears.
    int closed_cycle(const array<int8_t,312>&a){
        int parent[169],rank[169]={};iota(parent,parent+169,0);
        auto get=[&](int x){while(parent[x]!=x){parent[x]=parent[parent[x]];x=parent[x];}return x;};
        bool cycle=false;int cycleRoot=-1;
        auto add=[&](int u,int v){u=get(u);v=get(v);if(u==v){cycle=true;cycleRoot=u;}else {if(rank[u]<rank[v])swap(u,v);parent[v]=u;if(rank[u]==rank[v])rank[u]++;}};
        for(int r=0;r<13;r++)for(int c=0;c<12;c++)if(a[r*12+c]==1)add(r*13+c,r*13+c+1);
        for(int r=0;r<12;r++)for(int c=0;c<13;c++)if(a[156+r*13+c]==1)add(r*13+c,(r+1)*13+c);
        if(!cycle)return -1;
        int root=get(cycleRoot);
        for(int r=0;r<13;r++)for(int c=0;c<12;c++)if(a[r*12+c]==1&&get(r*13+c)!=root)return 0;
        for(int r=0;r<12;r++)for(int c=0;c<13;c++)if(a[156+r*13+c]==1&&get(r*13+c)!=root)return 0;
        for(int i=0;i<144;i++)if(clue[i]>=0){int yes=0;for(int e:cells[i])yes+=a[e]==1;if(yes!=clue[i])return 0;}
        return 1;
    }
    void dfs(array<int8_t,312>a){
        if(solutions>=6||over)return;
        if(chrono::duration<double>(chrono::steady_clock::now()-start).count()>8.5){over=true;return;}
        if(!propagate(a))return;
        int closed=closed_cycle(a);
        if(closed>=0){solutions+=closed;return;}
        int best=-1,bestWeight=-1;
        for(int e=0;e<312;e++)if(a[e]<0){int w=active[e]*100;
            if(e<156){int r=e/12,c=e%12;w+=degree[r*13+c]+degree[r*13+c+1];}
            else {int id=e-156,r=id/13,c=id%13;w+=degree[r*13+c]+degree[(r+1)*13+c];}
            if(w>bestWeight){bestWeight=w;best=e;}
        }
        if(best<0){if(one_loop(a))solutions++;return;}
        a[best]=1;dfs(a);a[best]=0;dfs(a);
    }
};
int main(int argc,char**argv){
    if(argc<4){cout<<"POINTS 0\n";return 0;}
    ifstream in(argv[1]);int mode;if(!(in>>mode))return 1;
    ifstream out(argv[2],ios::binary);out.seekg(0,ios::end);
    if(out.tellg()>1000000){cout<<"POINTS 0\n";return 0;}
    out.seekg(0);vector<string>rows;string line;
    while(getline(out,line)){
        if(!line.empty()&&line.back()=='\r')line.pop_back();
        if(rows.size()>=12){if(!line.empty()){cout<<"POINTS 0\n";return 0;}continue;}
        while(!line.empty()&&line.front()!=' '&&(line.front()<'0'||line.front()>'3'))line.erase(line.begin());
        while(!line.empty()&&line.back()!=' '&&(line.back()<'0'||line.back()>'3'))line.pop_back();
        rows.push_back(line);
    }
    const vector<string> tmpl={"?   ?   ??? ","?? ??  ?   ?","? ? ?  ?   ?","? ? ?  ???? ","? ? ?  ?    ","?   ?  ?    ","            ","?  ?   ?????","? ?      ?  ","??   ? ? ?  ","? ?  ? ? ?  ","?  ? ??? ?  "};
    if(rows.size()!=12){cout<<"POINTS 0\n";return 0;}
    int ones=0;
    for(int i=0;i<12;i++){
        if(rows[i].size()!=12){cout<<"POINTS 0\n";return 0;}
        for(int j=0;j<12;j++){
            char c=rows[i][j];
            if(tmpl[i][j]==' '){if(c!=' '){cout<<"POINTS 0\n";return 0;}}
            else if(c<(mode?'1':'0')||c>'3'){cout<<"POINTS 0\n";return 0;}
            ones+=c=='1';
        }
    }
    Solver sol(rows);array<int8_t,312>a;a.fill(-1);sol.dfs(a);
    if(sol.over){cout<<"POINTS 0\n";return 0;}
    int c=sol.solutions;double u=ones/56.0,score=0;
    if(c>=6)score=1+9*u;
    else if(c==5)score=10+10*u;
    else if(c==4)score=20+10*u;
    else if(c==3)score=30+10*u;
    else if(c==2)score=40+10*u;
    else if(c==1){double L=50+50*u,E=56*(1-u);score=E==0?100:(L<=60?L:min(100.0,60+log(44.8/E)));}
    cout<<fixed<<setprecision(12)<<"POINTS "<<score<<'\n';
}
