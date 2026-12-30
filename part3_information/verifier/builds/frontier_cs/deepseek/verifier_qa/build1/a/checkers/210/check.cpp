#include <bits/stdc++.h>
using namespace std;

struct Scanner {
    string data; size_t pos=0; bool truncated=false;
    explicit Scanner(const string& path, size_t cap=64u*1024*1024){
        FILE* f=fopen(path.c_str(),"rb"); if(!f) return;
        fseek(f,0,SEEK_END); long sz=ftell(f); fseek(f,0,SEEK_SET);
        if(sz<0){fclose(f);return;}
        if((size_t)sz>cap){truncated=true; sz=(long)cap;}
        data.resize((size_t)sz); size_t rd=fread(data.data(),1,(size_t)sz,f); data.resize(rd); fclose(f);
    }
    void skip(){while(pos<data.size()&&isspace((unsigned char)data[pos]))pos++;}
    bool eof(){skip();return pos>=data.size();}
    bool nextToken(string &t){
        skip(); if(pos>=data.size())return false;
        size_t i=pos; while(i<data.size()&&!isspace((unsigned char)data[i]))i++;
        t=data.substr(pos,i-pos); pos=i; return true;
    }
    bool nextInt(long long&v){
        skip(); if(pos>=data.size())return false; size_t i=pos; int sign=1;
        if(data[i]=='+'||data[i]=='-'){if(data[i]=='-')sign=-1;i++;}
        if(i>=data.size()||!isdigit((unsigned char)data[i]))return false;
        long long x=0;
        while(i<data.size()&&isdigit((unsigned char)data[i])){if(x>(LLONG_MAX-9)/10)return false;x=x*10+(data[i]-'0');i++;}
        v=sign*x;pos=i;return true;
    }
};

static bool parseIntToken(const string&s,long long&v){
    if(s.empty())return false;
    size_t i=0; int sign=1;
    if(s[i]=='+'||s[i]=='-'){if(s[i]=='-')sign=-1;i++;}
    if(i>=s.size())return false;
    long long x=0;
    for(;i<s.size();i++){ if(!isdigit((unsigned char)s[i]))return false; if(x>(LLONG_MAX-9)/10)return false; x=x*10+(s[i]-'0'); }
    v=sign*x;return true;
}

int main(int argc,char**argv){
    if(argc<3){printf("POINTS 0\n");return 0;}
    try{
        Scanner in(argv[1]);
        Scanner out(argv[2], 64u*1024*1024);
        if(out.truncated){printf("POINTS 0\n");return 0;}
        long long n,m;
        if(!in.nextInt(n)||!in.nextInt(m)||n<1||n>200||m<1||m>200){printf("POINTS 0\n");return 0;}
        vector<string> grid(n);
        for(long long i=0;i<n;i++){ string s; if(!in.nextToken(s)||(long long)s.size()!=m){printf("POINTS 0\n");return 0;} grid[i]=s; }

        struct Blue { int x,y; long long fuel,miss; };
        struct Red { int x,y; long long def,val,damage; bool destroyed; };
        vector<Blue> blues; vector<Red> reds;
        auto blueAt = vector<vector<int>>(n, vector<int>(m,-1));
        auto redAt  = vector<vector<int>>(n, vector<int>(m,-1));

        long long nb; if(!in.nextInt(nb)||nb<0||nb>100000){printf("POINTS 0\n");return 0;}
        for(long long i=0;i<nb;i++){
            long long x,y,g,c,d,v;
            if(!in.nextInt(x)||!in.nextInt(y)||!in.nextInt(g)||!in.nextInt(c)||!in.nextInt(d)||!in.nextInt(v)){printf("POINTS 0\n");return 0;}
            if(x<0||x>=n||y<0||y>=m){printf("POINTS 0\n");return 0;}
            int id=blues.size(); blues.push_back({(int)x,(int)y,g,c}); blueAt[x][y]=id;
        }
        long long nr; if(!in.nextInt(nr)||nr<0||nr>100000){printf("POINTS 0\n");return 0;}
        for(long long i=0;i<nr;i++){
            long long x,y,g,c,d,v;
            if(!in.nextInt(x)||!in.nextInt(y)||!in.nextInt(g)||!in.nextInt(c)||!in.nextInt(d)||!in.nextInt(v)){printf("POINTS 0\n");return 0;}
            if(x<0||x>=n||y<0||y>=m){printf("POINTS 0\n");return 0;}
            Red r; r.x=(int)x; r.y=(int)y; r.def=d; r.val=v; r.damage=0;
            r.destroyed=(d==0); // owner: defense 0 is destroyed from start
            int id=reds.size(); reds.push_back(r); redAt[x][y]=id;
        }
        long long k; if(!in.nextInt(k)||k<1||k>10){printf("POINTS 0\n");return 0;}
        struct Fighter { int x,y; long long fuel,miss,G,C; };
        vector<Fighter> fs(k);
        for(long long i=0;i<k;i++){
            long long x,y,G,C; if(!in.nextInt(x)||!in.nextInt(y)||!in.nextInt(G)||!in.nextInt(C)){printf("POINTS 0\n");return 0;}
            if(x<0||x>=n||y<0||y>=m){printf("POINTS 0\n");return 0;}
            fs[i]={ (int)x,(int)y,0,0,G,C };
        }
        long long W=0; for(auto&r:reds) W+=r.val;

        const int dx[4]={-1,1,0,0};
        const int dy[4]={0,0,-1,1};
        vector<char> moved(k,0);
        long long frames=0;
        bool limitReached=false;
        bool invalid=false;

        // process output lines
        auto processLine = [&](string line){
            // strip trailing CR (and any trailing whitespace for OK detection)
            while(!line.empty() && (line.back()=='\r'||line.back()=='\n')) line.pop_back();
            // determine if line is blank
            bool blank=true; for(char ch:line) if(!isspace((unsigned char)ch)){blank=false;break;}
            if(!blank){
                // trim for comparison
                size_t a=0,b=line.size();
                while(a<b&&isspace((unsigned char)line[a]))a++;
                while(b>a&&isspace((unsigned char)line[b-1]))b--;
                string trimmed=line.substr(a,b-a);
                if(trimmed=="OK"){
                    if(frames>=15000){ invalid=true; return; }
                    frames++;
                    fill(moved.begin(),moved.end(),0);
                    if(frames==15000) limitReached=true;
                    return;
                }
                if(limitReached){ invalid=true; return; }
                // parse command tokens
                vector<string> tok; size_t i=0;
                while(i<line.size()){
                    while(i<line.size()&&isspace((unsigned char)line[i]))i++;
                    if(i>=line.size())break;
                    size_t j=i; while(j<line.size()&&!isspace((unsigned char)line[j]))j++;
                    tok.push_back(line.substr(i,j-i)); i=j;
                }
                if(tok.empty()) return;
                if(tok[0]=="move" && tok.size()==3){
                    long long id,dir; if(!parseIntToken(tok[1],id)||!parseIntToken(tok[2],dir)) return;
                    if(id<0||id>=k||dir<0||dir>3) return;
                    if(moved[id]) return;
                    Fighter &f=fs[id];
                    int nx=f.x+dx[dir], ny=f.y+dy[dir];
                    if(nx<0||nx>=n||ny<0||ny>=m) return;
                    int ri=redAt[nx][ny];
                    if(ri!=-1 && !reds[ri].destroyed) return;
                    if(f.fuel<=0) return;
                    f.fuel--; f.x=nx; f.y=ny; moved[id]=1;
                } else if(tok[0]=="attack" && tok.size()==4){
                    long long id,dir,cnt; if(!parseIntToken(tok[1],id)||!parseIntToken(tok[2],dir)||!parseIntToken(tok[3],cnt)) return;
                    if(id<0||id>=k||dir<0||dir>3) return;
                    if(cnt<=0) return;
                    Fighter &f=fs[id];
                    if(cnt>f.miss) return;
                    int nx=f.x+dx[dir], ny=f.y+dy[dir];
                    if(nx<0||nx>=n||ny<0||ny>=m) return;
                    int ri=redAt[nx][ny];
                    if(ri<0 || reds[ri].destroyed) return;
                    Red &r=reds[ri];
                    f.miss-=cnt; r.damage+=cnt;
                    if(r.damage>=r.def){ r.destroyed=true; }
                } else if(tok[0]=="fuel" && tok.size()==3){
                    long long id,cnt; if(!parseIntToken(tok[1],id)||!parseIntToken(tok[2],cnt)) return;
                    if(id<0||id>=k||cnt<=0) return;
                    Fighter &f=fs[id];
                    int bi=blueAt[f.x][f.y];
                    if(bi<0) return;
                    Blue &b=blues[bi];
                    if(cnt<=b.fuel && cnt<=f.G-f.fuel){ b.fuel-=cnt; f.fuel+=cnt; }
                } else if(tok[0]=="missile" && tok.size()==3){
                    long long id,cnt; if(!parseIntToken(tok[1],id)||!parseIntToken(tok[2],cnt)) return;
                    if(id<0||id>=k||cnt<=0) return;
                    Fighter &f=fs[id];
                    int bi=blueAt[f.x][f.y];
                    if(bi<0) return;
                    Blue &b=blues[bi];
                    if(cnt<=b.miss && cnt<=f.C-f.miss){ b.miss-=cnt; f.miss+=cnt; }
                }
                // unknown/malformed lines ignored
            }
        };

        // split into lines
        size_t start=0;
        for(size_t i=0;i<=out.data.size();i++){
            if(i==out.data.size() || out.data[i]=='\n'){
                if(i>start) processLine(out.data.substr(start,i-start));
                else processLine(string());
                start=i+1;
                if(invalid) break;
            }
        }
        if(invalid){printf("POINTS 0\n");return 0;}

        long long V=0;
        for(auto&r:reds){ if(r.destroyed && r.def>0) V+=r.val; }
        double P=0;
        if(W>0){
            double Plow=100.0*(double)V/(double)W;
            if(Plow<=60.0) P=max(0.0,Plow);
            else {
                double a=0.6*(double)W;
                if(a>0 && V>0){ double rr=(double)V/a; P=60.0+log(rr); if(P>100.0)P=100.0; }
                else P=0;
            }
        }
        if(!std::isfinite(P))P=0;
        if(P<0)P=0;
        if(P>100)P=100;
        printf("POINTS %.6f\n",P);
    }catch(...){printf("POINTS 0\n");}
    return 0;
}
