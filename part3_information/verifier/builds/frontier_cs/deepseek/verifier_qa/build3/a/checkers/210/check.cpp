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
    bool nextLong(long long &v){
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
    Scanner out=Scanner::fromFile(argv[2],8ull<<20);
    if(!in.ok||!out.ok){printf("POINTS 0\n");return 0;}
    long long n,m; if(!in.nextLong(n)||!in.nextLong(m)){printf("POINTS 0\n");return 0;}
    if(n<1||n>200||m<1||m>200){printf("POINTS 0\n");return 0;}
    vector<string> grid(n);
    for(long long i=0;i<n;i++){
        if(!in.hasNext()){printf("POINTS 0\n");return 0;}
        size_t st=in.pos; while(in.pos<in.data.size() && !isspace((unsigned char)in.data[in.pos])) in.pos++;
        grid[i]=in.data.substr(st,in.pos-st);
        if((long long)grid[i].size()!=m){printf("POINTS 0\n");return 0;}
    }
    struct Base { int x,y; long long g,c,d,v; };
    auto readBases=[&](vector<Base>& bs)->bool{
        long long cnt; if(!in.nextLong(cnt)||cnt<0||cnt>200000) return false;
        bs.resize(cnt);
        for(long long i=0;i<cnt;i++){
            long long x,y,g,c,d,v;
            if(!in.nextLong(x)||!in.nextLong(y)||!in.nextLong(g)||!in.nextLong(c)||!in.nextLong(d)||!in.nextLong(v)) return false;
            if(x<0||x>=n||y<0||y>=m) return false;
            if(g<0||g>1000||c<0||c>2000||d<0||d>10||v<0||v>1000000000LL) return false;
            bs[i]={(int)x,(int)y,g,c,d,v};
        }
        return true;
    };
    vector<Base> blue, red;
    if(!readBases(blue)||!readBases(red)){printf("POINTS 0\n");return 0;}
    long long k; if(!in.nextLong(k)||k<1||k>10){printf("POINTS 0\n");return 0;}
    struct Fighter { int x,y; long long G,C,fuel,miss; bool moved; };
    vector<Fighter> f(k);
    for(long long i=0;i<k;i++){
        long long x,y,G,C;
        if(!in.nextLong(x)||!in.nextLong(y)||!in.nextLong(G)||!in.nextLong(C)){printf("POINTS 0\n");return 0;}
        if(x<0||x>=n||y<0||y>=m||G<1||C<1) {printf("POINTS 0\n");return 0;}
        f[i]={(int)x,(int)y,G,C,0,0,false};
    }
    // lookups
    int NM=(int)(n*m);
    vector<int> blueAt(NM,-1), redAt(NM,-1);
    for(int i=0;i<(int)blue.size();i++){ int id=blue[i].x*(int)m+blue[i].y; if(blueAt[id]<0) blueAt[id]=i; }
    for(int i=0;i<(int)red.size();i++){ int id=red[i].x*(int)m+red[i].y; if(redAt[id]<0) redAt[id]=i; }
    vector<char> destroyed(red.size(),0);
    long long W=0,V=0;
    for(size_t i=0;i<red.size();i++){ W+=red[i].v; if(red[i].d==0){ destroyed[i]=1; } }
    vector<long long> hp(red.size());
    for(size_t i=0;i<red.size();i++) hp[i]=red[i].d;

    // split output into lines
    vector<string_view> lines;
    {
        const string &d=out.data;
        size_t p=0;
        while(p<d.size()){
            size_t e=d.find('\n',p);
            if(e==string::npos){ lines.push_back(string_view(d.data()+p,d.size()-p)); break; }
            size_t len=e-p;
            if(len>0 && d[e-1]=='\r') len--;
            lines.push_back(string_view(d.data()+p,len));
            p=e+1;
        }
    }
    auto isWS=[](char c){ return (unsigned char)c<=32; };
    long long frameCount=0;
    bool invalid=false;
    // helper parse integer token
    auto parseInt=[](string_view s,long long &v)->bool{
        if(s.empty()) return false;
        size_t i=0; bool neg=false;
        if(s[i]=='+'||s[i]=='-'){ neg=(s[i]=='-'); i++; }
        if(i==s.size()) return false;
        unsigned long long x=0;
        for(;i<s.size();i++){ if(s[i]<'0'||s[i]>'9') return false; if(x>(ULLONG_MAX-9)/10) return false; x=x*10+(s[i]-'0'); }
        v=neg?-(long long)x:(long long)x; return true;
    };
    auto splitTokens=[&isWS](string_view s, vector<string_view>& tok){
        tok.clear();
        size_t i=0;
        while(i<s.size()){
            while(i<s.size() && isWS(s[i])) i++;
            if(i>=s.size()) break;
            size_t st=i; while(i<s.size() && !isWS(s[i])) i++;
            tok.push_back(s.substr(st,i-st));
        }
    };
    vector<string_view> tok; tok.reserve(8);
    for(string_view line: lines){
        // handle frame cap
        if(frameCount>=15000){
            bool nonws=false;
            for(char c:line) if(!isWS(c)){ nonws=true; break; }
            if(nonws){ invalid=true; break; }
            continue;
        }
        splitTokens(line,tok);
        if(tok.empty()) continue;
        if(tok[0]=="OK"){
            if(tok.size()==1){
                frameCount++;
                for(auto &ff:f) ff.moved=false;
            }
            continue; // malformed OK with extra tokens ignored
        }
        string_view cmd=tok[0];
        if(cmd=="move"){
            if(tok.size()!=3) continue;
            long long id,dir; if(!parseInt(tok[1],id)||!parseInt(tok[2],dir)) continue;
            if(id<0||id>=k||dir<0||dir>3) continue;
            Fighter &ff=f[id];
            if(ff.moved) continue;
            int nx=ff.x, ny=ff.y;
            if(dir==0) nx--; else if(dir==1) nx++; else if(dir==2) ny--; else ny++;
            if(nx<0||nx>=n||ny<0||ny>=m) continue;
            int cell=nx*(int)m+ny;
            int ri=redAt[cell];
            if(ri>=0 && !destroyed[ri]) continue; // cannot enter living red base
            if(ff.fuel<=0) continue;
            ff.fuel--; ff.x=nx; ff.y=ny; ff.moved=true;
        } else if(cmd=="fuel" || cmd=="missile"){
            if(tok.size()!=3) continue;
            long long id,count; if(!parseInt(tok[1],id)||!parseInt(tok[2],count)) continue;
            if(id<0||id>=k||count<=0) continue;
            Fighter &ff=f[id];
            int cell=ff.x*(int)m+ff.y;
            int bi=blueAt[cell];
            if(bi<0) continue;
            if(cmd=="fuel"){
                long long freecap=ff.G-ff.fuel;
                if(count>blue[bi].g || count>freecap) continue;
                blue[bi].g-=count; ff.fuel+=count;
            } else {
                long long freecap=ff.C-ff.miss;
                if(count>blue[bi].c || count>freecap) continue;
                blue[bi].c-=count; ff.miss+=count;
            }
        } else if(cmd=="attack"){
            if(tok.size()!=4) continue;
            long long id,dir,count; if(!parseInt(tok[1],id)||!parseInt(tok[2],dir)||!parseInt(tok[3],count)) continue;
            if(id<0||id>=k||dir<0||dir>3||count<=0) continue;
            Fighter &ff=f[id];
            if(ff.miss<count) continue;
            int nx=ff.x, ny=ff.y;
            if(dir==0) nx--; else if(dir==1) nx++; else if(dir==2) ny--; else ny++;
            if(nx<0||nx>=n||ny<0||ny>=m) continue;
            int ri=redAt[nx*(int)m+ny];
            if(ri<0 || destroyed[ri]) continue;
            ff.miss-=count;
            hp[ri]-=count;
            if(hp[ri]<=0){ destroyed[ri]=1; V+=red[ri].v; }
        }
        // unknown commands ignored
    }
    if(invalid){printf("POINTS 0\n");return 0;}
    double P;
    if(W<=0){ P=0; }
    else {
        double Plow=100.0*(double)V/(double)W;
        if(Plow<=60.0) P=max(0.0,Plow);
        else {
            double a=0.6*(double)W;
            double r=(double)V/a;
            P=min(100.0,60.0+log(r));
        }
    }
    printf("POINTS %.10f\n",clampP(P));
    return 0;
}
