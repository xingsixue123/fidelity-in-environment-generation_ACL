// Checker for problem 210 (military exercise, blue side). Usage: check <in> <out> <ref>
// Simulates the per-frame commands; score from the total value V of destroyed red bases.
#include <bits/stdc++.h>
using namespace std;
// ---- tiny buffered token reader (no dependency, robust to garbage) ----
struct Reader {
    FILE* f; unsigned char buf[1<<16]; size_t pos=0, len=0; bool eof=false;
    explicit Reader(FILE* ff):f(ff){}
    int get(){ if(pos==len){ if(eof) return -1; len=fread(buf,1,sizeof buf,f); pos=0; if(len==0){eof=true;return -1;} } return buf[pos++]; }
    int peek(){ int c=get(); if(c>=0) pos--; return c; }
    // reads next whitespace separated token (max maxlen chars). returns false at EOF or if too long.
    bool token(std::string& s, size_t maxlen=64){
        s.clear(); int c;
        while((c=get())>=0 && (c==' '||c=='\n'||c=='\r'||c=='\t'||c=='\v'||c=='\f')) {}
        if(c<0) return false;
        bool ok=true;
        while(c>=0 && !(c==' '||c=='\n'||c=='\r'||c=='\t'||c=='\v'||c=='\f')){ if(s.size()<maxlen) s.push_back((char)c); else ok=false; c=get(); }
        return ok;
    }
    // strict integer: optional sign, digits only. false on EOF/garbage/overflow of long long
    bool readInt(long long& v){
        std::string s; if(!token(s,24)) return false;
        size_t i=0; bool neg=false; if(s[0]=='-'||s[0]=='+'){neg=s[0]=='-'; i=1;}
        if(i>=s.size()) return false;
        unsigned long long x=0;
        for(;i<s.size();i++){ if(s[i]<'0'||s[i]>'9') return false; if(x>(unsigned long long)1e18) return false; x=x*10+(s[i]-'0'); }
        if(x>(unsigned long long)4e18) return false;
        v=neg?-(long long)x:(long long)x; return true;
    }
    bool atEof(){ int c; while((c=peek())>=0 && (c==' '||c=='\n'||c=='\r'||c=='\t'||c=='\v'||c=='\f')) get(); return c<0; }
};

static void finish(double p, const char* msg){
    if(!(p>=0)) p=0; if(p>100) p=100;
    if(msg && *msg) printf("%s\n", msg);
    printf("POINTS %.9f\n", p);
    exit(0);
}

struct Blue{ long long fuel, missile; };
struct Red{ long long d, v, got; bool dead; };
struct Fighter{ int x,y; long long G,C,fuel,missile; };

static bool parseInt(const string& s, long long& v){
    if(s.empty()||s.size()>18) return false;
    size_t i=0; bool neg=false; if(s[0]=='-'||s[0]=='+'){ neg=s[0]=='-'; i=1; }
    if(i>=s.size()) return false;
    long long x=0; for(;i<s.size();i++){ if(s[i]<'0'||s[i]>'9') return false; x=x*10+(s[i]-'0'); }
    v=neg?-x:x; return true;
}

int main(int argc, char** argv){
    if(argc<3) finish(0,"usage");
    FILE* fi=fopen(argv[1],"rb"); if(!fi) finish(0,"cannot open input");
    Reader in(fi);
    long long n,m; if(!in.readInt(n)||!in.readInt(m)) finish(0,"bad input");
    for(long long i=0;i<n;i++){ string row; if(!in.token(row,100000)) finish(0,"bad input"); }
    vector<int> blueAt(n*m,-1), redAt(n*m,-1);
    vector<Blue> blue; vector<Red> red; vector<Fighter> fs;
    long long nb; if(!in.readInt(nb)) finish(0,"bad input");
    for(long long i=0;i<nb;i++){ long long x,y,g,c,d,v; if(!in.readInt(x)||!in.readInt(y)||!in.readInt(g)||!in.readInt(c)||!in.readInt(d)||!in.readInt(v)) finish(0,"bad input");
        blue.push_back({g,c}); if(x>=0&&x<n&&y>=0&&y<m) blueAt[x*m+y]=(int)blue.size()-1; }
    long long nr; if(!in.readInt(nr)) finish(0,"bad input");
    long long W=0;
    for(long long i=0;i<nr;i++){ long long x,y,g,c,d,v; if(!in.readInt(x)||!in.readInt(y)||!in.readInt(g)||!in.readInt(c)||!in.readInt(d)||!in.readInt(v)) finish(0,"bad input");
        red.push_back({d,v,0,false}); W+=v; if(x>=0&&x<n&&y>=0&&y<m) redAt[x*m+y]=(int)red.size()-1; }
    long long k; if(!in.readInt(k)) finish(0,"bad input");
    for(long long i=0;i<k;i++){ long long x,y,G,C; if(!in.readInt(x)||!in.readInt(y)||!in.readInt(G)||!in.readInt(C)) finish(0,"bad input"); fs.push_back({(int)x,(int)y,G,C,0,0}); }
    fclose(fi);

    FILE* fo=fopen(argv[2],"rb"); if(!fo) finish(0,"cannot open output");
    const int DX[4]={-1,1,0,0}, DY[4]={0,0,-1,1};
    const long long MAXBYTES=96LL<<20;
    long long frames=0, bytes=0;
    vector<char> moved(k,0);
    vector<int> movedList;
    string line; bool tooLong=false;
    auto handle=[&](const string& ln)->bool{ // returns true when frame ends
        // tokenise
        vector<string> t; { string cur; for(char c:ln){ if(c==' '||c=='\t'||c=='\r'||c=='\v'||c=='\f'){ if(!cur.empty()){ t.push_back(cur); cur.clear(); } if(t.size()>5) break; } else cur.push_back(c);} if(!cur.empty()) t.push_back(cur); }
        if(t.empty()) return false;
        if(t[0]=="OK"){ return t.size()==1; }
        long long id,a,b;
        if(t[0]=="move" && t.size()==3){
            if(!parseInt(t[1],id)||!parseInt(t[2],a)) return false;
            if(id<0||id>=k||a<0||a>3) return false;
            Fighter& f=fs[id];
            if(moved[id]) return false;                 // at most one move per fighter per frame
            if(f.fuel<1) return false;
            int nx=f.x+DX[a], ny=f.y+DY[a];
            if(nx<0||nx>=n||ny<0||ny>=m) return false;
            int r=redAt[(long long)nx*m+ny]; if(r>=0 && !red[r].dead) return false;
            f.x=nx; f.y=ny; f.fuel--; moved[id]=1; movedList.push_back((int)id);
        } else if(t[0]=="attack" && t.size()==4){
            if(!parseInt(t[1],id)||!parseInt(t[2],a)||!parseInt(t[3],b)) return false;
            if(id<0||id>=k||a<0||a>3||b<=0) return false;
            Fighter& f=fs[id];
            int tx=f.x+DX[a], ty=f.y+DY[a];
            if(tx<0||tx>=n||ty<0||ty>=m) return false;
            int r=redAt[(long long)tx*m+ty]; if(r<0||red[r].dead) return false;
            if(b>f.missile) return false;
            f.missile-=b; red[r].got+=b; if(red[r].got>=red[r].d) red[r].dead=true;
        } else if((t[0]=="fuel"||t[0]=="missile") && t.size()==3){
            if(!parseInt(t[1],id)||!parseInt(t[2],a)) return false;
            if(id<0||id>=k||a<=0) return false;
            Fighter& f=fs[id];
            if(f.x<0||f.x>=n||f.y<0||f.y>=m) return false;
            int bi=blueAt[(long long)f.x*m+f.y]; if(bi<0) return false;
            if(t[0]=="fuel"){ long long q=min(a,min(blue[bi].fuel,f.G-f.fuel)); if(q>0){ blue[bi].fuel-=q; f.fuel+=q; } }
            else { long long q=min(a,min(blue[bi].missile,f.C-f.missile)); if(q>0){ blue[bi].missile-=q; f.missile+=q; } }
        }
        return false;
    };
    {
        int ch; line.clear();
        bool stop=false;
        char buf[1<<16]; size_t got;
        while(!stop && (got=fread(buf,1,sizeof buf,fo))>0){
            for(size_t i=0;i<got && !stop;i++){
                char c=buf[i]; bytes++;
                if(bytes>MAXBYTES){ stop=true; break; }
                if(c=='\n'){
                    bool endFrame=false;
                    if(!tooLong) endFrame=handle(line);
                    line.clear(); tooLong=false;
                    if(endFrame){
                        frames++;
                        for(int id:movedList) moved[id]=0; movedList.clear();
                        if(frames>=15000) stop=true;
                    }
                } else {
                    if(line.size()<256) line.push_back(c); else tooLong=true;
                }
            }
        }
        (void)ch;
    }
    fclose(fo);
    // an unterminated last frame (no OK line) is not executed
    long long V=0; for(auto& r:red) if(r.dead) V+=r.v;
    double P=0;
    if(W>0){
        double Pl=100.0*(double)V/(double)W;
        if(Pl<=60) P=max(0.0,Pl);
        else{ double a=0.6*(double)W; P=min(100.0,60+log((double)V/a)); }
    }
    char msg[120]; snprintf(msg,sizeof msg,"V=%lld W=%lld frames=%lld",V,W,frames);
    finish(P,msg);
}
