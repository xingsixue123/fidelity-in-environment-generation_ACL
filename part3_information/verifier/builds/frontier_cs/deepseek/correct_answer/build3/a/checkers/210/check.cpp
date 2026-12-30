#include <bits/stdc++.h>
using namespace std;
struct Scan {
    FILE* f; int c;
    Scan(const char* p){ f=fopen(p,"rb"); c=0; }
    ~Scan(){ if(f) fclose(f); }
    int readch(){ if(c){ int r=c; c=0; return r; } return fgetc(f); }
    bool nextInt(long long &x){
        int ch=readch();
        while(ch!=EOF && (ch==' '||ch=='\n'||ch=='\r'||ch=='\t')) ch=fgetc(f);
        if(ch==EOF) return false;
        bool neg=false; if(ch=='-'){ neg=true; ch=fgetc(f);} if(ch<'0'||ch>'9') return false;
        x=0; int nd=0; while(ch>='0'&&ch<='9'){ if(++nd>18) return false; x=x*10+(ch-'0'); ch=fgetc(f);} if(ch!=EOF)c=ch; if(neg)x=-x; return true;
    }
    bool nextToken(string &s){
        s.clear(); int ch=readch();
        while(ch!=EOF && (ch==' '||ch=='\n'||ch=='\r'||ch=='\t')) ch=fgetc(f);
        if(ch==EOF) return false;
        while(ch!=EOF && !(ch==' '||ch=='\n'||ch=='\r'||ch=='\t')){ s.push_back((char)ch); ch=fgetc(f);} if(ch!=EOF)c=ch; return true;
    }
};
struct Base { int r,c; long long fuel, mis, def, val; };
struct Fighter { int r,c; long long G,C,fuel,mis; };
int main(int argc,char**argv){
    if(argc<4){ puts("POINTS 0"); return 0; }
    Scan in(argv[1]);
    long long n,m; if(!in.nextInt(n)||!in.nextInt(m)||n<1||n>200||m<1||m>200){ puts("POINTS 0"); return 0; }
    vector<string> grid(n);
    for(int i=0;i<n;i++){ string s; if(!in.nextToken(s) || (int)s.size()<m){ puts("POINTS 0"); return 0; } grid[i]=s.substr(0,m); }
    int nb; { long long v; if(!in.nextInt(v)||v<0||v>100000){puts("POINTS 0");return 0;} nb=(int)v; }
    vector<Base> blue(nb);
    for(int i=0;i<nb;i++){ long long r,c,g,cc,d,v; if(!in.nextInt(r)||!in.nextInt(c)||!in.nextInt(g)||!in.nextInt(cc)||!in.nextInt(d)||!in.nextInt(v)){puts("POINTS 0");return 0;} blue[i]={ (int)r,(int)c,g,cc,d,v }; }
    int nr; { long long v; if(!in.nextInt(v)||v<0||v>100000){puts("POINTS 0");return 0;} nr=(int)v; }
    vector<Base> red(nr);
    for(int i=0;i<nr;i++){ long long r,c,g,cc,d,v; if(!in.nextInt(r)||!in.nextInt(c)||!in.nextInt(g)||!in.nextInt(cc)||!in.nextInt(d)||!in.nextInt(v)){puts("POINTS 0");return 0;} red[i]={ (int)r,(int)c,g,cc,d,v }; }
    int k; { long long v; if(!in.nextInt(v)||v<1||v>10){puts("POINTS 0");return 0;} k=(int)v; }
    vector<Fighter> f(k);
    for(int i=0;i<k;i++){ long long r,c,G,C; if(!in.nextInt(r)||!in.nextInt(c)||!in.nextInt(G)||!in.nextInt(C)){puts("POINTS 0");return 0;} f[i]={ (int)r,(int)c,G,C,0,0 }; }
    // maps
    int NM=n*m;
    vector<vector<int>> blueAt(NM), redAt(NM);
    for(int i=0;i<nb;i++){ int p=blue[i].r*m+blue[i].c; if(p>=0&&p<NM) blueAt[p].push_back(i); }
    for(int i=0;i<nr;i++){ int p=red[i].r*m+red[i].c; if(p>=0&&p<NM) redAt[p].push_back(i); red[i].def=red[i].def; }
    vector<char> destroyed(nr,0);
    for(int i=0;i<nr;i++) if(red[i].def<=0) destroyed[i]=1;
    auto liveRedAt=[&](int p)->int{ for(int id: redAt[p]) if(!destroyed[id]) return id; return -1; };
    vector<char> moved(k,0);
    int dr[4]={-1,1,0,0}, dc[4]={0,0,-1,1};
    ifstream fo(argv[2]);
    if(!fo){ puts("POINTS 0"); return 0; }
    string line;
    int frames=0; long long totalLines=0;
    auto readLine=[&](string& outLine)->int{
        outLine.clear(); char ch; bool over=false;
        while(fo.get(ch)){
            if(ch=='\n') return over?-1:1;
            if(outLine.size()<1000000) outLine.push_back(ch); else over=true;
        }
        if(over) return -1;
        return outLine.empty()?0:1;
    };
    while(true){
        int rr=readLine(line); if(rr==0) break;
        if(++totalLines>3000000LL) break;
        if(rr<0) continue;
        // trim
        size_t a=0,b=line.size(); while(a<b && (line[a]==' '||line[a]=='\t'||line[a]=='\r')) a++; while(b>a && (line[b-1]==' '||line[b-1]=='\t'||line[b-1]=='\r')) b--;
        if(a>=b) continue;
        string t=line.substr(a,b-a);
        if(t=="OK" || (t.size()>2 && t[0]=='O'&&t[1]=='K' && (t[2]==' '||t[2]=='\t'))){
            frames++; for(int i=0;i<k;i++) moved[i]=0;
            if(frames>=15000) break;
            continue;
        }
        bool hugeNum=false; int runLen=0;
        for(char ch: t){ if(ch>='0'&&ch<='9'){ if(++runLen>18){ hugeNum=true; break; } } else runLen=0; }
        if(hugeNum) continue;
        char cmd[16]; int id,dir; long long cnt;
        int got=sscanf(t.c_str(),"%15s",cmd);
        if(got!=1) continue;
        string c0(cmd);
        if(c0=="move"){
            if(sscanf(t.c_str(),"move %d %d",&id,&dir)!=2) continue;
            if(id<0||id>=k||dir<0||dir>3) continue;
            if(moved[id]||f[id].fuel<=0) continue;
            int nr2=f[id].r+dr[dir], nc2=f[id].c+dc[dir];
            if(nr2<0||nr2>=n||nc2<0||nc2>=m) continue;
            int p=nr2*m+nc2;
            if(liveRedAt(p)!=-1) continue;
            f[id].r=nr2; f[id].c=nc2; f[id].fuel--; moved[id]=1;
        } else if(c0=="attack"){
            if(sscanf(t.c_str(),"attack %d %d %lld",&id,&dir,&cnt)!=3) continue;
            if(id<0||id>=k||dir<0||dir>3||cnt<=0) continue;
            int nr2=f[id].r+dr[dir], nc2=f[id].c+dc[dir];
            if(nr2<0||nr2>=n||nc2<0||nc2>=m) continue;
            int p=nr2*m+nc2;
            int rid=liveRedAt(p);
            if(rid==-1) continue;
            if(f[id].mis<cnt) continue;
            f[id].mis-=cnt; red[rid].def-=cnt;
            if(red[rid].def<=0) destroyed[rid]=1;
        } else if(c0=="fuel"){
            if(sscanf(t.c_str(),"fuel %d %lld",&id,&cnt)!=2) continue;
            if(id<0||id>=k||cnt<=0) continue;
            int p=f[id].r*m+f[id].c;
            if(p<0||p>=NM) continue;
            for(int bid: blueAt[p]){
                long long space=f[id].G-f[id].fuel; if(space<=0) break;
                long long tr=min(cnt, min(blue[bid].fuel, space));
                if(tr>0){ blue[bid].fuel-=tr; f[id].fuel+=tr; break; }
            }
        } else if(c0=="missile"){
            if(sscanf(t.c_str(),"missile %d %lld",&id,&cnt)!=2) continue;
            if(id<0||id>=k||cnt<=0) continue;
            int p=f[id].r*m+f[id].c;
            if(p<0||p>=NM) continue;
            for(int bid: blueAt[p]){
                long long space=f[id].C-f[id].mis; if(space<=0) break;
                long long tr=min(cnt, min(blue[bid].mis, space));
                if(tr>0){ blue[bid].mis-=tr; f[id].mis+=tr; break; }
            }
        }
    }
    long long W=0, V=0;
    for(int i=0;i<nr;i++){ W+=red[i].val; if(destroyed[i]) V+=red[i].val; }
    double P=0;
    if(W>0){
        double Plow=100.0*(double)V/(double)W;
        if(Plow<=60.0) P=max(0.0,Plow);
        else { double a=0.6*(double)W; double r=(double)V/a; P=60.0+log(r); if(P>100.0)P=100.0; }
    }
    if(P<0)P=0; if(P>100)P=100;
    printf("POINTS %.10f\n",P);
    return 0;
}
