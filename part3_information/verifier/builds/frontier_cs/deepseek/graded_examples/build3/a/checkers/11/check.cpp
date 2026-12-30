#include <bits/stdc++.h>
using namespace std;

int main(int argc, char** argv){
    ios::sync_with_stdio(false);
    if(argc<4){ printf("POINTS 0\n"); return 0; }
    ifstream fin(argv[1]);
    if(!fin){ printf("POINTS 0\n"); return 0; }
    int n,m; string line;
    if(!(fin>>n>>m)){ printf("POINTS 0\n"); return 0; }
    vector<string> g(n);
    for(int i=0;i<n;i++) fin>>g[i];
    int sr,sc,er,ec;
    if(!(fin>>sr>>sc>>er>>ec)){ printf("POINTS 0\n"); return 0; }
    sr--;sc--;er--;ec--;
    int b=0;
    for(auto &s:g) for(char c:s) if(c=='1') b++;
    // read output (cap size)
    ifstream fout(argv[2], ios::binary);
    string out;
    {
        const size_t CAP = 4u*1024*1024;
        char buf[65536];
        while(fout && out.size() < CAP){
            fout.read(buf,sizeof(buf));
            streamsize got=fout.gcount();
            if(got<=0) break;
            out.append(buf,(size_t)got);
            if(out.size()>CAP) { out.resize(CAP+1); break; }
        }
    }
    // normalize trailing CR/LF: exactly remove trailing newline characters? We'll remove all trailing \r and \n.
    while(!out.empty() && (out.back()=='\n'||out.back()=='\r')) out.pop_back();
    // detect impossible ref flag
    bool refImpossible=false;
    {
        ifstream rf(argv[3]);
        string t; if(rf>>t){ if(t=="IMPOSSIBLE"||t=="1") refImpossible=true; }
    }
    if(out=="-1"){
        if(refImpossible){ printf("POINTS 100\n"); }
        else { printf("POINTS 0\n"); }
        return 0;
    }
    // Valid move string: only L,R,U,D (possibly empty)
    for(char c: out){
        if(c!='L'&&c!='R'&&c!='U'&&c!='D'){ printf("POINTS 0\n"); return 0; }
    }
    long long x=(long long)out.size();
    if(x>1000000LL){ printf("POINTS 0\n"); return 0; }
    // simulate
    int r=sr,c=sc;
    vector<vector<char>> vis(n, vector<char>(m,0));
    vis[r][c]=1;
    for(char ch: out){
        int nr=r,nc=c;
        if(ch=='L') nc=c-1;
        else if(ch=='R') nc=c+1;
        else if(ch=='U') nr=r-1;
        else if(ch=='D') nr=r+1;
        if(nr>=0&&nr<n&&nc>=0&&nc<m&&g[nr][nc]=='1'){ r=nr;c=nc; }
        vis[r][c]=1;
    }
    if(r!=er||c!=ec){ printf("POINTS 0\n"); return 0; }
    for(int i=0;i<n;i++)for(int j=0;j<m;j++) if(g[i][j]=='1'&&!vis[i][j]){ printf("POINTS 0\n"); return 0; }
    if(x==0){ printf("POINTS 100\n"); return 0; }
    double B = 12.0 * (double)b * (double)max(n,m);
    double L = 60.0 * max(0.0, 2.0 - (double)x/B);
    double P;
    if(L <= 60.0) P = max(0.0, L);
    else {
        double rfac = B / (double)x;
        P = min(100.0, 60.0 + log(rfac));
        P = max(0.0, P);
    }
    if(!isfinite(P)) P=0;
    printf("POINTS %.10f\n", P);
    return 0;
}
