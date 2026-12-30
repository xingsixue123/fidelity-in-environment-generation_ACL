#include <bits/stdc++.h>
using namespace std;
struct Scanner {
    string data; size_t pos=0; bool ok=true;
    static Scanner fromFile(const string& path, size_t cap){
        Scanner s; ifstream f(path, ios::binary);
        if(!f){ s.ok=false; return s; }
        f.seekg(0,ios::end); size_t sz=(size_t)f.tellg(); f.seekg(0,ios::beg);
        if(sz>cap){ s.ok=false; return s; }
        s.data.resize(sz); f.read(&s.data[0],sz);
        if(!f && sz) s.ok=false; return s;
    }
    bool hasNext(){ while(pos<data.size() && isspace((unsigned char)data[pos])) pos++; return pos<data.size(); }
    bool nextInt(long long &v){
        if(!hasNext()) return false;
        bool neg=false;
        if(data[pos]=='+'||data[pos]=='-'){neg=(data[pos]=='-');pos++;}
        if(pos>=data.size() || !isdigit((unsigned char)data[pos])){ok=false;return false;}
        long long x=0;
        while(pos<data.size() && isdigit((unsigned char)data[pos])){
            if(x>(LLONG_MAX-9)/10){ok=false;return false;}
            x=x*10+(data[pos]-'0');pos++;
        }
        v=neg?-x:x; return true;
    }
};
static double clampP(double v){if(!isfinite(v))return 0;return max(0.0,min(100.0,v));}
int main(int argc,char**argv){
    if(argc<4){printf("POINTS 0\n");return 0;}
    Scanner in=Scanner::fromFile(argv[1],64ull<<20);
    Scanner out=Scanner::fromFile(argv[2],4ull<<20);
    if(!in.ok||!out.ok){printf("POINTS 0\n");return 0;}
    long long n,m; if(!in.nextInt(n)||!in.nextInt(m)){printf("POINTS 0\n");return 0;}
    if(n<1||m<1||n>30||m>30){printf("POINTS 0\n");return 0;}
    vector<string> g(n);
    for(long long i=0;i<n;i++){
        string s; if(!in.hasNext()){printf("POINTS 0\n");return 0;}
        // read raw non-space token (grid rows contain only 0/1)
        size_t st=in.pos; while(in.pos<in.data.size() && !isspace((unsigned char)in.data[in.pos])) in.pos++;
        s=in.data.substr(st,in.pos-st);
        if((long long)s.size()!=m){printf("POINTS 0\n");return 0;}
        g[i]=s;
    }
    long long sr,sc,er,ec;
    if(!in.nextInt(sr)||!in.nextInt(sc)||!in.nextInt(er)||!in.nextInt(ec)){printf("POINTS 0\n");return 0;}
    if(sr<1||sr>n||sc<1||sc>m||er<1||er>n||ec<1||ec>m){printf("POINTS 0\n");return 0;}
    sr--;sc--;er--;ec--;
    vector<char> blank(n*m,0);
    long long b=0;
    for(long long i=0;i<n;i++) for(long long j=0;j<m;j++) if(g[i][j]=='1'){blank[i*m+j]=1;b++;}
    if(!blank[sr*m+sc] || !blank[er*m+ec]){printf("POINTS 0\n");return 0;}
    // connectivity: all blanks reachable from start?
    vector<char> vis(n*m,0);
    {
        vector<int> q; q.push_back((int)(sr*m+sc)); vis[sr*m+sc]=1;
        for(size_t qi=0;qi<q.size();qi++){
            int id=q[qi]; int x=id/m, y=id%m;
            static const int dx[4]={1,-1,0,0}, dy[4]={0,0,1,-1};
            for(int k=0;k<4;k++){
                int nx=x+dx[k], ny=y+dy[k];
                if(nx<0||nx>=n||ny<0||ny>=m)continue;
                int nid=nx*m+ny;
                if(blank[nid]&&!vis[nid]){vis[nid]=1;q.push_back(nid);}
            }
        }
    }
    bool feasible=true;
    for(long long i=0;i<n*m;i++) if(blank[i]&&!vis[i]){feasible=false;break;}
    // first line is the answer; all later lines must be blank
    string first;
    bool valid=true;
    {
        size_t e=out.data.find('\n');
        if(e==string::npos) first=out.data;
        else {
            first=out.data.substr(0,e);
            size_t p=e+1;
            while(p<out.data.size()){
                size_t q=out.data.find('\n',p);
                size_t en=(q==string::npos)?out.data.size():q;
                for(size_t k=p;k<en;k++){
                    char c=out.data[k];
                    if(c=='\r') continue;
                    if(!isspace((unsigned char)c)){valid=false;break;}
                }
                if(!valid) break;
                if(q==string::npos) break;
                p=q+1;
            }
        }
        if(!first.empty() && first.back()=='\r') first.pop_back();
    }
    if(!valid){printf("POINTS 0\n");return 0;}
    if(first=="-1"){
        if(!feasible){printf("POINTS 100.0000000000\n");return 0;}
        else {printf("POINTS 0\n");return 0;}
    }
    // Treat every character of the first line as a step; non-LRUD are no-ops.
    string seq=first;
    size_t x=seq.size();
    if(x>1000000){printf("POINTS 0\n");return 0;}
    // palindrome check over raw characters
    for(size_t i=0;i<x;i++) if(seq[i]!=seq[x-1-i]){valid=false;break;}
    if(!valid){printf("POINTS 0\n");return 0;}
    // simulate and check visit-all + end
    int cx=(int)sr, cy=(int)sc;
    vector<char> seen(n*m,0); seen[cx*m+cy]=1;
    long long visited=1;
    for(char c:seq){
        int nx=cx, ny=cy;
        if(c=='L') ny--;
        else if(c=='R') ny++;
        else if(c=='U') nx--;
        else if(c=='D') nx++;
        if(nx>=0&&nx<n&&ny>=0&&ny<m&&blank[nx*m+ny]){ cx=nx; cy=ny; }
        if(!seen[cx*m+cy]){seen[cx*m+cy]=1;visited++;}
    }
    if(!(cx==er&&cy==ec)){printf("POINTS 0\n");return 0;}
    if(visited!=b){printf("POINTS 0\n");return 0;}
    double B=12.0*(double)b*(double)max(n,m);
    double P;
    if(x==0) P=100.0;
    else {
        double L=60.0*max(0.0,2.0-(double)x/B);
        if(L<=60.0) P=max(0.0,L);
        else P=min(100.0,60.0+log(B/(double)x));
    }
    P=clampP(P);
    printf("POINTS %.10f\n",P);
    return 0;
}
