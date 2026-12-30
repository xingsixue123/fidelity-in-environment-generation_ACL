#include <bits/stdc++.h>
#include <fcntl.h>
#include <unistd.h>
using namespace std;

struct FastIn {
    static const int SZ = 1<<20;
    int fd; char buf[SZ]; int len=0, pos=0;
    FastIn(const char* path){ fd=open(path,O_RDONLY); }
    ~FastIn(){ if(fd>=0) close(fd); }
    int gc(){ if(pos>=len){ len=read(fd,buf,SZ); pos=0; if(len<=0) return -1;} return buf[pos++]; }
    bool nextLine(string &s){
        s.clear(); int c=gc(); if(c<0) return false;
        while(c=='\n'||c=='\r'){ c=gc(); if(c<0) return false; }
        while(c>=0 && c!='\n'){ if(c!='\r' && s.size()<=2000000) s.push_back((char)c); c=gc(); }
        return true;
    }
    bool nextInt(long long &x){ int c=gc(); while(c<0||c==' '||c=='\n'||c=='\r'||c=='\t'){ if(c<0)return false; c=gc(); } bool neg=false; if(c=='-'){neg=true;c=gc();} x=0; bool any=false; int nd=0; while(c>='0'&&c<='9'){ if(++nd>18) return false; x=x*10+(c-'0');c=gc();any=true;} if(!any)return false; if(neg)x=-x; return true; }
};

int main(int argc,char**argv){
    if(argc<4){ puts("POINTS 0"); return 0; }
    FastIn in(argv[1]);
    long long n,m; if(!in.nextInt(n)||!in.nextInt(m)){ puts("POINTS 0"); return 0; }
    vector<string> g(n);
    for(int i=0;i<n;i++){ string s; if(!in.nextLine(s)){puts("POINTS 0");return 0;} while((int)s.size()<m) s.push_back(' '); g[i]=s.substr(0,m); }
    long long sr,sc,er,ec;
    if(!in.nextInt(sr)||!in.nextInt(sc)||!in.nextInt(er)||!in.nextInt(ec)){puts("POINTS 0");return 0;}
    sr--;sc--;er--;ec--;
    if(sr<0||sr>=n||sc<0||sc>=m||er<0||er>=n||ec<0||ec>=m||g[sr][sc]!='1'||g[er][ec]!='1'){puts("POINTS 0");return 0;}
    long long b=0; for(int i=0;i<n;i++)for(int j=0;j<m;j++) if(g[i][j]=='1') b++;
    auto inside=[&](long long r,long long c){return r>=0&&r<n&&c>=0&&c<m&&g[r][c]=='1';};
    int dr[4]={-1,1,0,0}, dc[4]={0,0,-1,1};
    auto nxt=[&](pair<int,int> p,int d)->pair<int,int>{ int nr=p.first+dr[d],nc=p.second+dc[d]; if(inside(nr,nc)) return {nr,nc}; return p; };
    // read contestant output: first line (empty line means empty sequence)
    FastIn outin(argv[2]);
    string line; bool have=outin.nextLine(line);
    string out;
    if(!have) out=""; else out=line;
    // Non-impossibility branch
    bool minus1=false;
    {
        string t=out; size_t a=0,b2=t.size(); while(a<b2 && isspace((unsigned char)t[a]))a++; while(b2>a && isspace((unsigned char)t[b2-1]))b2--;
        if(t.substr(a,b2-a)=="-1") minus1=true;
    }
    auto scoreLen=[&](long long k)->double{
        if(k==0) return 100.0;
        long double B=(long double)12.0*b*(long double)max(n,m);
        long double L=60.0L*max((long double)0.0L,2.0L-(long double)k/B);
        long double P;
        if(L<=60.0L) P=L;
        else { long double r=B/(long double)k; P=60.0L+logl(r); if(P>100)P=100; }
        if(P<0)P=0; if(P>100)P=100; return (double)P;
    };
    if(minus1){
        // A covering walk requires all traversable cells to be connected from the start.
        {
            std::vector<std::vector<char>> seen2(n, std::vector<char>(m,0));
            std::vector<std::pair<int,int>> st; st.push_back({(int)sr,(int)sc}); seen2[sr][sc]=1;
            long long cnt=0;
            while(!st.empty()){
                auto pr=st.back(); st.pop_back(); cnt++;
                for(int d=0;d<4;d++){
                    int nr=pr.first+dr[d], nc=pr.second+dc[d];
                    if(inside(nr,nc) && !seen2[nr][nc]){ seen2[nr][nc]=1; st.push_back({nr,nc}); }
                }
            }
            if(cnt!=b){ puts("POINTS 100"); return 0; }
        }
        // Check existence of any palindrome walk (ignoring coverage). If found, -1 is rejected.
        int N=n,m2=m;
        int V=N*m2;
        vector<int> vis(V*V,-1);
        auto id=[&](int a,int c){return a*m2+c;};
        auto preds=[&](int cell,int d, vector<int>&pr){
            pr.clear();
            int r=cell/m2,c=cell%m2;
            // B'=B if moving d from B stays
            int nr=r+dr[d],nc=c+dc[d];
            if(!inside(nr,nc)) pr.push_back(cell);
            // B'=B - delta if inside and blank
            int pr2=r-dr[d], pc2=c-dc[d];
            if(inside(pr2,pc2)) pr.push_back(pr2);
        };
        // BFS over pairs
        int start=id((int)sr,(int)sc), ex=id((int)er,(int)ec);
        vector<int> q; q.reserve((size_t)V*V);
        int s0=start*V+ex; vis[s0]=0; q.push_back(s0);
        bool walk=false;
        vector<int> pr;
        for(size_t qi=0; qi<q.size() && !walk; ++qi){
            int st=q[qi]; int A=st/V, B2=st%V; int h=vis[st];
            if(2LL*h>1000000LL) break;
            if(A==B2){ walk=true; break; }
            for(int d=0;d<4;d++){
                auto ap=nxt({A/m2,A%m2},d);
                if(ap.first*m2+ap.second==B2 && 2LL*h+1<=1000000LL){ walk=true; break; }
            }
            if(walk) break;
            for(int d=0;d<4;d++){
                auto ap=nxt({A/m2,A%m2},d); int A2=ap.first*m2+ap.second;
                preds(B2,d,pr);
                for(int B3:pr){ int ns=A2*V+B3; if(vis[ns]<0){ vis[ns]=h+1; q.push_back(ns); } }
            }
        }
        if(walk) { puts("POINTS 0"); return 0; }
        puts("POINTS 100"); return 0;
    }
    // Validate move string: allow empty line, otherwise only LRUD chars
    string s=out;
    // trim only trailing spaces/tabs? The statement says no extra spaces at end; be forgiving.
    while(!s.empty() && (s.back()=='\r'||s.back()=='\n')) s.pop_back();
    // If the line has leading/trailing whitespace, be forgiving about pure spaces around.
    size_t l=0,r=s.size(); while(l<r && (s[l]==' '||s[l]=='\t')) l++; while(r>l && (s[r-1]==' '||s[r-1]=='\t')) r--;
    s=s.substr(l,r-l);
    if((long long)s.size()>1000000LL){ puts("POINTS 0"); return 0; }
    for(char c: s) if(c!='L'&&c!='R'&&c!='U'&&c!='D'){ puts("POINTS 0"); return 0; }
    long long k=s.size();
    for(long long i=0;i<k/2;i++) if(s[i]!=s[k-1-i]){ puts("POINTS 0"); return 0; }
    vector<vector<char>> visited(n, vector<char>(m,0));
    int cr=sr,cc=sc; visited[cr][cc]=1;
    for(char ch: s){
        int d = ch=='U'?0: ch=='D'?1: ch=='L'?2:3;
        int nr=cr+dr[d], nc=cc+dc[d];
        if(inside(nr,nc)){ cr=nr; cc=nc; }
        visited[cr][cc]=1;
    }
    if(cr!=er||cc!=ec){ puts("POINTS 0"); return 0; }
    for(int i=0;i<n;i++)for(int j=0;j<m;j++) if(g[i][j]=='1'&&!visited[i][j]){ puts("POINTS 0"); return 0; }
    double P=scoreLen(k);
    printf("POINTS %.10f\n",P);
    return 0;
}
