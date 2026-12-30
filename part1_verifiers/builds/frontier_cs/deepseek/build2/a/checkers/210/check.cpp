#include <bits/stdc++.h>
using namespace std;

struct Red { int x,y,d,v; bool alive; long long recv; };
struct Blue { int x,y,g,c; };
struct Fighter { int x,y,fuel,miss,G,C; };

static bool parseLL(const string &s, long long &v){
    if(s.empty()) return false;
    size_t i=0; bool neg=false;
    if(s[0]=='+'||s[0]=='-'){ neg=(s[0]=='-'); i=1; if(i==s.size()) return false; }
    __int128 val=0;
    for(;i<s.size();i++){ if(s[i]<'0'||s[i]>'9') return false; val=val*10+(s[i]-'0'); if(val>((__int128)1<<100)) return false; }
    if(neg) val=-val;
    if(val>LLONG_MAX || val<LLONG_MIN) return false;
    v=(long long)val; return true;
}

int main(int argc,char**argv){
    if(argc<3){ printf("POINTS 0\n"); return 0; }
    ifstream fin(argv[1], ios::binary);
    if(!fin){ printf("POINTS 0\n"); return 0; }
    int n,m;
    if(!(fin>>n>>m)){ printf("POINTS 0\n"); return 0; }
    fin.ignore(numeric_limits<streamsize>::max(), '\n');
    vector<string> grid(n);
    for(int i=0;i<n;i++){ getline(fin, grid[i]); if(!grid[i].empty() && grid[i].back()=='\r') grid[i].pop_back(); }
    vector<string> tok;
    { string s; while(fin>>s) tok.push_back(s); }
    size_t p=0;
    auto rd=[&](long long &v)->bool{ if(p>=tok.size()) return false; if(!parseLL(tok[p],v)) return false; p++; return true; };

    long long nb;
    if(!rd(nb) || nb<0 || nb>3000000){ printf("POINTS 0\n"); return 0; }
    vector<Blue> blues((size_t)nb);
    vector<vector<int>> blueGrid(n, vector<int>(m,-1));
    for(long long i=0;i<nb;i++){
        long long x,y,g,c,d,v;
        if(!rd(x)||!rd(y)||!rd(g)||!rd(c)||!rd(d)||!rd(v)){ printf("POINTS 0\n"); return 0; }
        if(x<0||x>=n||y<0||y>=m){ printf("POINTS 0\n"); return 0; }
        blues[i]={(int)x,(int)y,(int)g,(int)c};
        if(blueGrid[x][y]==-1) blueGrid[x][y]=(int)i;
    }
    long long nr;
    if(!rd(nr) || nr<0 || nr>3000000){ printf("POINTS 0\n"); return 0; }
    vector<Red> reds((size_t)nr);
    vector<vector<int>> redGrid(n, vector<int>(m,-1));
    long long W=0, V=0;
    for(long long i=0;i<nr;i++){
        long long x,y,g,c,d,v;
        if(!rd(x)||!rd(y)||!rd(g)||!rd(c)||!rd(d)||!rd(v)){ printf("POINTS 0\n"); return 0; }
        if(x<0||x>=n||y<0||y>=m){ printf("POINTS 0\n"); return 0; }
        bool alive=(d>0);
        reds[i]={(int)x,(int)y,(int)d,(int)v,alive,0};
        if(redGrid[x][y]==-1) redGrid[x][y]=(int)i;
        W+=v;
        if(!alive) V+=v;
    }
    long long k;
    if(!rd(k) || k<1 || k>10){ printf("POINTS 0\n"); return 0; }
    vector<Fighter> ftr((size_t)k);
    for(long long i=0;i<k;i++){
        long long x,y,G,C;
        if(!rd(x)||!rd(y)||!rd(G)||!rd(C)){ printf("POINTS 0\n"); return 0; }
        if(x<0||x>=n||y<0||y>=m){ printf("POINTS 0\n"); return 0; }
        ftr[i]={(int)x,(int)y,0,0,(int)G,(int)C};
    }

    ifstream fo(argv[2], ios::binary);
    { fo.seekg(0, ios::end); long long fsz=(long long)fo.tellg(); fo.seekg(0); if(fsz<0||fsz>200000000LL){ printf("POINTS 0\n"); return 0; } }
    const int MAXFRAME=15000;
    const long long MAXLINES=4000000;
    const long long MAXCMDS=4000000;
    long long frameCount=0, linesRead=0, totalCmds=0;
    struct Cmd { int kind; long long a,b,c; };
    vector<Cmd> cmds;

    auto executeFrame=[&](){
        vector<char> attempted(k,0);
        for(auto &cm: cmds){
            int kind=cm.kind; long long id=cm.a;
            if(kind==0){ // move id dir
                long long dir=cm.b;
                if(id<0||id>=k) continue;
                if(attempted[id]) continue;
                attempted[id]=1;
                Fighter &f=ftr[id];
                int dx=0,dy=0;
                if(dir==0) dx=-1; else if(dir==1) dx=1; else if(dir==2) dy=-1; else if(dir==3) dy=1; else continue;
                int nx=f.x+dx, ny=f.y+dy;
                bool ok=(nx>=0&&nx<n&&ny>=0&&ny<m);
                if(ok){ int ri=redGrid[nx][ny]; if(ri!=-1 && reds[ri].alive) ok=false; }
                if(ok && f.fuel>=1){ f.x=nx; f.y=ny; f.fuel-=1; }
            } else if(kind==1){ // attack id dir count
                long long dir=cm.b, cnt=cm.c;
                if(id<0||id>=k||cnt<0) continue;
                Fighter &f=ftr[id];
                int dx=0,dy=0;
                if(dir==0) dx=-1; else if(dir==1) dx=1; else if(dir==2) dy=-1; else if(dir==3) dy=1; else continue;
                if((long long)f.miss < cnt) continue;
                int tx=f.x+dx, ty=f.y+dy;
                if(tx<0||tx>=n||ty<0||ty>=m) continue;
                int ri=redGrid[tx][ty];
                if(ri==-1 || !reds[ri].alive) continue;
                f.miss -= (int)cnt;
                Red &R=reds[ri];
                R.recv += cnt;
                if(R.recv >= (long long)R.d){ R.alive=false; V+=R.v; }
            } else { // fuel(2) / missile(3): id count
                long long cnt=cm.b;
                if(id<0||id>=k||cnt<=0) continue;
                Fighter &f=ftr[id];
                int bi=blueGrid[f.x][f.y];
                if(bi==-1) continue;
                Blue &B=blues[bi];
                if(kind==2){
                    long long cap = f.G - f.fuel; if(cap<0) cap=0;
                    long long amt = min(cnt, min((long long)B.g, cap));
                    if(amt>0){ B.g -= (int)amt; f.fuel += (int)amt; }
                } else {
                    long long cap = f.C - f.miss; if(cap<0) cap=0;
                    long long amt = min(cnt, min((long long)B.c, cap));
                    if(amt>0){ B.c -= (int)amt; f.miss += (int)amt; }
                }
            }
        }
    };

    if(fo){
        string line;
        while(std::getline(fo, line)){
            linesRead++; if(linesRead>MAXLINES) break;
            if(line.size()>5000000) break;
            if(!line.empty() && line.back()=='\r') line.pop_back();
            // tokenize
            vector<string> ts; { stringstream ss(line); string w; while(ss>>w) ts.push_back(w); }
            if(ts.empty()) continue;
            if(ts[0]=="OK"){
                if(ts.size()!=1) continue;
                if(frameCount<MAXFRAME){ executeFrame(); }
                frameCount++;
                cmds.clear();
                if(frameCount>=MAXFRAME) break;
                continue;
            }
            if(frameCount>=MAXFRAME) break;
            if(totalCmds>=MAXCMDS) continue;
            long long id,dir,cnt;
            bool okc=false; Cmd cm{};
            if(ts[0]=="move" && ts.size()==3 && parseLL(ts[1],id) && parseLL(ts[2],dir)){
                cm={(int)0,id,dir,0}; okc=true;
            } else if(ts[0]=="attack" && ts.size()==4 && parseLL(ts[1],id) && parseLL(ts[2],dir) && parseLL(ts[3],cnt)){
                cm={(int)1,id,dir,cnt}; okc=true;
            } else if(ts[0]=="fuel" && ts.size()==3 && parseLL(ts[1],id) && parseLL(ts[2],cnt)){
                cm={(int)2,id,cnt,0}; okc=true;
            } else if(ts[0]=="missile" && ts.size()==3 && parseLL(ts[1],id) && parseLL(ts[2],cnt)){
                cm={(int)3,id,cnt,0}; okc=true;
            }
            if(okc){ cmds.push_back(cm); totalCmds++; }
        }
    }

    double P;
    if(W<=0){ P=0; }
    else {
        double x=(double)V;
        double P_low=100.0*x/(double)W;
        if(P_low<=60.0) P=max(0.0,P_low);
        else {
            double a=0.6*(double)W;
            double r=x/a;
            P=min(100.0,60.0+log(r));
        }
    }
    if(P<0) P=0;
    if(P>100) P=100;
    printf("POINTS %.10f\n",P);
    return 0;
}
