#include <bits/stdc++.h>
using namespace std;
struct LineReader{
    FILE*f;LineReader(const char*p){f=fopen(p,"rb");}~LineReader(){if(f)fclose(f);}
    bool get(string&s,bool&tooLong){s.clear();tooLong=false;if(!f)return false;char buf[4096];if(!fgets(buf,sizeof(buf),f))return false;s=buf;while(!s.empty()&&s.back()!='\n'&&!feof(f)){tooLong=true;if(!fgets(buf,sizeof(buf),f))break;}if(!s.empty()&&s.back()=='\n')s.pop_back();if(!s.empty()&&s.back()=='\r')s.pop_back();return true;}
};
int main(int argc,char**argv){
    if(argc<3){cout<<"POINTS 0\n";return 0;}ifstream in(argv[1]);int n,m;if(!(in>>n>>m)){cout<<"POINTS 0\n";return 0;}vector<string>grid(n);for(auto&s:grid)in>>s;
    struct Base{int x,y,g,c,d,v;};int nb;in>>nb;vector<Base>blue(nb);vector<vector<int>>blueAt(n,vector<int>(m,-1)),redAt(n,vector<int>(m,-1));
    for(int i=0;i<nb;i++){auto&b=blue[i];in>>b.x>>b.y>>b.g>>b.c>>b.d>>b.v;blueAt[b.x][b.y]=i;}
    int nr;in>>nr;vector<Base>red(nr);vector<char>dead(nr);long long W=0,V=0;
    for(int i=0;i<nr;i++){auto&b=red[i];in>>b.x>>b.y>>b.g>>b.c>>b.d>>b.v;redAt[b.x][b.y]=i;W+=b.v;if(b.d==0){dead[i]=1;V+=b.v;grid[b.x][b.y]='.';}}
    int k;in>>k;struct F{int x,y,G,C,f=0,c=0;};vector<F>fs(k);for(auto&f:fs)in>>f.x>>f.y>>f.G>>f.C;
    const int dx[4]={-1,1,0,0},dy[4]={0,0,-1,1};LineReader lr(argv[2]);string line;bool longLine;int frames=0;vector<char>moved(k);
    while(frames<15000&&lr.get(line,longLine)){
        if(longLine)continue;istringstream ss(line);string cmd;if(!(ss>>cmd))continue;
        if(cmd=="OK"){string extra;if(!(ss>>extra)){frames++;fill(moved.begin(),moved.end(),0);}continue;}
        long long id,a,b;bool hasB=bool(ss>>b);
        if(cmd=="move"||cmd=="attack"||cmd=="fuel"||cmd=="missile"){
            // Reparse to keep malformed numeric fields harmless.
            istringstream ps(line);string z;long long x,y,w=0;bool ok=bool(ps>>z>>x>>y);bool attack=(cmd=="attack");
            if(attack)ok=ok&&bool(ps>>w);string extra;ok=ok&&!(ps>>extra);
            if(!ok||x<0||x>=k)continue;auto&f=fs[x];
            if(cmd=="move"){
                if(y<0||y>3||moved[x])continue;int xx=f.x+dx[y],yy=f.y+dy[y];if(xx<0||xx>=n||yy<0||yy>=m||f.f<1)continue;
                int ri=redAt[xx][yy];if(ri>=0&&!dead[ri])continue;f.x=xx;f.y=yy;f.f--;moved[x]=1;
            }else if(attack){
                if(y<0||y>3||w<=0||f.c<w)continue;int xx=f.x+dx[y],yy=f.y+dy[y];if(xx<0||xx>=n||yy<0||yy>=m)continue;int ri=redAt[xx][yy];if(ri<0||dead[ri])continue;
                f.c-=w;red[ri].d-=min<long long>(red[ri].d,w);if(red[ri].d==0){dead[ri]=1;V+=red[ri].v;grid[xx][yy]='.';}
            }else{
                int bi=blueAt[f.x][f.y];if(bi<0||y<=0)continue;
                if(cmd=="fuel"){if(y>blue[bi].g||y>f.G-f.f)continue;blue[bi].g-=y;f.f+=y;}
                else{if(y>blue[bi].c||y>f.C-f.c)continue;blue[bi].c-=y;f.c+=y;}
            }
        }
    }
    double low=W?100.0*V/W:0,pts=low<=60?max(0.0,low):min(100.0,60+log(V/(0.6*W)));cout<<setprecision(12)<<"POINTS "<<pts<<"\n";
}
