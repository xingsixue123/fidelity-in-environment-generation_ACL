#include <bits/stdc++.h>
using namespace std;
struct Red{int x,y,g,c,d,v; long long recv; bool dead;};
struct Fighter{int x,y,G,C; int fuel,mis;};
int main(int argc,char**argv){
    if(argc<4){printf("POINTS 0\n");return 0;}
    ifstream fin(argv[1]); if(!fin){printf("POINTS 0\n");return 0;}
    int n,m; if(!(fin>>n>>m)){printf("POINTS 0\n");return 0;}
    if(n<1||n>200||m<1||m>200){printf("POINTS 0\n");return 0;}
    vector<string> grid(n);
    for(int i=0;i<n;i++) if(!(fin>>grid[i])){printf("POINTS 0\n");return 0;}
    int nb; if(!(fin>>nb)){printf("POINTS 0\n");return 0;}
    struct Blue{int x,y,g,c;};
    vector<Blue> blue(nb);
    for(int i=0;i<nb;i++){
        int x,y,g,c,d,v;
        if(!(fin>>x>>y>>g>>c>>d>>v)){printf("POINTS 0\n");return 0;}
        blue[i]={x,y,g,c};
    }
    int nr; if(!(fin>>nr)){printf("POINTS 0\n");return 0;}
    vector<Red> red(nr);
    long long W=0;
    for(int i=0;i<nr;i++){
        int x,y,g,c,d,v;
        if(!(fin>>x>>y>>g>>c>>d>>v)){printf("POINTS 0\n");return 0;}
        red[i]={x,y,g,c,d,v,0,false};
        W+=v;
    }
    int k; if(!(fin>>k)){printf("POINTS 0\n");return 0;}
    vector<Fighter> f(k);
    for(int i=0;i<k;i++){
        int x,y,G,C; if(!(fin>>x>>y>>G>>C)){printf("POINTS 0\n");return 0;}
        f[i]={x,y,G,C,0,0};
    }
    unordered_map<long long,int> redAt, blueAt;
    auto key=[&](int x,int y)->long long{return (long long)x*(m+1)+y;};
    for(int i=0;i<nr;i++) redAt[key(red[i].x,red[i].y)]=i;
    for(int i=0;i<nb;i++) blueAt[key(blue[i].x,blue[i].y)]=i;
    auto dirs=[](int d,int &dx,int &dy)->bool{
        if(d==0){dx=-1;dy=0;return true;}
        if(d==1){dx=1;dy=0;return true;}
        if(d==2){dx=0;dy=-1;return true;}
        if(d==3){dx=0;dy=1;return true;}
        return false;
    };
    auto trim=[](string &s){
        size_t a=0,b=s.size();
        while(a<b && isspace((unsigned char)s[a])) a++;
        while(b>a && isspace((unsigned char)s[b-1])) b--;
        s=s.substr(a,b-a);
    };
    auto processCmd=[&](const string &cmd){
        istringstream ss(cmd);
        string op; ss>>op;
        if(!ss) return;
        if(op=="move"){
            long long id,d; string extra;
            if(!(ss>>id>>d)) return;
            if(ss>>extra) return;
            if(id<0||id>=k) return;
            int dx,dy; if(!dirs((int)d,dx,dy)) return;
            Fighter &ft=f[id];
            if(ft.fuel<=0) return;
            int nx=ft.x+dx, ny=ft.y+dy;
            if(nx<0||nx>=n||ny<0||ny>=m) return;
            auto it=redAt.find(key(nx,ny));
            if(it!=redAt.end() && !red[it->second].dead) return;
            ft.x=nx; ft.y=ny; ft.fuel--;
        } else if(op=="attack"){
            long long id,d,cnt; string extra;
            if(!(ss>>id>>d>>cnt)) return;
            if(ss>>extra) return;
            if(id<0||id>=k||cnt<=0) return;
            int dx,dy; if(!dirs((int)d,dx,dy)) return;
            Fighter &ft=f[id];
            if(cnt>ft.mis) return;
            int nx=ft.x+dx, ny=ft.y+dy;
            auto it=redAt.find(key(nx,ny));
            if(it==redAt.end()) return;
            Red &rr=red[it->second];
            if(rr.dead) return;
            ft.mis-=(int)cnt; rr.recv+=cnt;
            if(rr.recv>=rr.d) rr.dead=true;
        } else if(op=="fuel"){
            long long id,cnt; string extra;
            if(!(ss>>id>>cnt)) return;
            if(ss>>extra) return;
            if(id<0||id>=k||cnt<=0) return;
            Fighter &ft=f[id];
            auto it=blueAt.find(key(ft.x,ft.y));
            if(it==blueAt.end()) return;
            Blue &bb=blue[it->second];
            long long take=min<long long>(cnt, bb.g);
            take=min<long long>(take, ft.G-ft.fuel);
            if(take<=0) return;
            bb.g-=(int)take; ft.fuel+=(int)take;
        } else if(op=="missile"){
            long long id,cnt; string extra;
            if(!(ss>>id>>cnt)) return;
            if(ss>>extra) return;
            if(id<0||id>=k||cnt<=0) return;
            Fighter &ft=f[id];
            auto it=blueAt.find(key(ft.x,ft.y));
            if(it==blueAt.end()) return;
            Blue &bb=blue[it->second];
            long long take=min<long long>(cnt, bb.c);
            take=min<long long>(take, ft.C-ft.mis);
            if(take<=0) return;
            bb.c-=(int)take; ft.mis+=(int)take;
        }
    };
    ifstream fout(argv[2]); if(!fout){printf("POINTS 0\n");return 0;}
    string line;
    int frames=0;
    long long linesRead=0;
    const long long LINE_CAP=5000000LL;
    while(frames<15000 && linesRead<LINE_CAP && getline(fout,line)){
        linesRead++;
        string cur=line; trim(cur);
        if(cur.empty()) continue;
        if(cur=="OK"){ frames++; continue; }
        processCmd(cur);
    }
    long long V=0;
    for(auto &r:red) if(r.dead) V+=r.v;
    double P;
    if(W<=0){ P=0; }
    else {
        double Plow=100.0*(double)V/(double)W;
        if(Plow<=60.0) P=max(0.0,Plow);
        else {
            double a=0.6*(double)W;
            if(V>0 && a>0) P=min(100.0,60.0+log((double)V/a));
            else P=0;
        }
    }
    if(!isfinite(P))P=0;
    P=max(0.0,min(100.0,P));
    printf("POINTS %.10f\n",P);
    return 0;
}
