// Checker for problem 11 (Palindrome Path). Usage: check <in> <out> <ref>
// ref file (optional): first token SOLVABLE or IMPOSSIBLE (extra knowledge); the checker also decides
// impossibility by itself: if a blank cell is unreachable from the start through blank cells, no walk can
// visit it, so "-1" is the (only) correct answer.
#include <bits/stdc++.h>
using namespace std;

static void finish(double p, const char* msg){
    if(p<0) p=0; if(p>100) p=100;
    if(msg && *msg) printf("%s\n", msg);
    printf("POINTS %.9f\n", p);
    exit(0);
}

int main(int argc, char** argv){
    if(argc<3) finish(0,"usage");
    FILE* fi=fopen(argv[1],"rb"); if(!fi) finish(0,"cannot open input");
    int n,m; if(fscanf(fi,"%d %d",&n,&m)!=2) finish(0,"bad input");
    vector<string> g(n);
    for(int i=0;i<n;i++){ char buf[128]; if(fscanf(fi,"%100s",buf)!=1) finish(0,"bad input"); g[i]=buf; if((int)g[i].size()!=m) finish(0,"bad input row"); }
    int sr,sc,er,ec; if(fscanf(fi,"%d %d %d %d",&sr,&sc,&er,&ec)!=4) finish(0,"bad input");
    fclose(fi);
    sr--;sc--;er--;ec--;
    int b=0; for(auto& r:g) for(char c:r) if(c=='1') b++;
    // reachability
    vector<vector<char>> seen(n,vector<char>(m,0));
    { vector<pair<int,int>> st={{sr,sc}}; seen[sr][sc]=1; int dx[4]={1,-1,0,0}, dy[4]={0,0,1,-1};
      while(!st.empty()){ auto [x,y]=st.back(); st.pop_back(); for(int d=0;d<4;d++){ int a=x+dx[d], c=y+dy[d]; if(a>=0&&a<n&&c>=0&&c<m&&g[a][c]=='1'&&!seen[a][c]){ seen[a][c]=1; st.push_back({a,c}); } } } }
    bool impossible=false;
    for(int i=0;i<n;i++) for(int j=0;j<m;j++) if(g[i][j]=='1' && !seen[i][j]) impossible=true;
    if(!seen[er][ec]) impossible=true;
    if(argc>=4){
        FILE* fr=fopen(argv[3],"rb");
        if(fr){ char buf[64]={0}; if(fscanf(fr,"%60s",buf)==1){ if(string(buf)=="IMPOSSIBLE") impossible=true; } fclose(fr); }
    }
    // read contestant output: at most one whitespace-separated token
    FILE* fo=fopen(argv[2],"rb"); if(!fo) finish(0,"cannot open output");
    string data; { char buf[1<<16]; size_t r; while((r=fread(buf,1,sizeof buf,fo))>0){ data.append(buf,r); if(data.size()>4000000) finish(0,"output too large"); } fclose(fo); }
    vector<string> toks; { string cur; for(char c:data){ if(c==' '||c=='\n'||c=='\r'||c=='\t'||c=='\v'||c=='\f'){ if(!cur.empty()){ toks.push_back(cur); cur.clear(); } } else cur.push_back(c); } if(!cur.empty()) toks.push_back(cur); }
    if(toks.size()>1) finish(0,"more than one token in the output");
    string S=toks.empty()?string():toks[0];
    if(S=="-1"){
        if(impossible) finish(100,"correct: impossibility");
        finish(0,"claimed impossible but a solution exists");
    }
    if(S.size()>1000000) finish(0,"too long");
    for(char c:S) if(c!='L'&&c!='R'&&c!='U'&&c!='D') finish(0,"invalid character");
    size_t k=S.size();
    for(size_t i=0;i<k/2;i++) if(S[i]!=S[k-1-i]) finish(0,"not a palindrome");
    vector<vector<char>> vis(n,vector<char>(m,0));
    int x=sr,y=sc; vis[x][y]=1; int cov=1;
    for(char c:S){
        int dx=0,dy=0; if(c=='L') dy=-1; else if(c=='R') dy=1; else if(c=='U') dx=-1; else dx=1;
        int a=x+dx, d=y+dy;
        if(a>=0&&a<n&&d>=0&&d<m&&g[a][d]=='1'){ x=a;y=d; if(!vis[x][y]){ vis[x][y]=1; cov++; } }
    }
    if(cov!=b) finish(0,"not all blank cells visited");
    if(x!=er||y!=ec) finish(0,"does not end at the exit");
    double xx=(double)k, B=12.0*b*max(n,m), P;
    if(k==0) P=100;
    else{
        double L=60*max(0.0,2-xx/B);
        if(L<=60) P=L; else P=min(100.0,60+log(B/xx));
    }
    finish(P,"ok");
}
