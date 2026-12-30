#include <bits/stdc++.h>
using namespace std;
struct Base{int x,y,g,c,d,v,hits=0;bool destroyed=false;};
struct Fighter{int x,y,G,C,fuel=0,missiles=0;};
int main(int argc,char**argv){
    auto finish=[](double p){cout<<fixed<<setprecision(6)<<"POINTS "<<max(0.0,min(100.0,p))<<'\n';return 0;};
    if(argc<3)return finish(0);error_code output_error;auto output_size=filesystem::file_size(argv[2],output_error);if(!output_error&&output_size>134217728)return finish(0);ifstream in(argv[1]),out(argv[2]);int n,m;if(!(in>>n>>m)||n<1||m<1)return finish(0);vector<string>grid(n);for(string&s:grid)if(!(in>>s)||(int)s.size()!=m)return finish(0);
    int nb;if(!(in>>nb))return finish(0);vector<Base>blue(nb);for(auto&b:blue)if(!(in>>b.x>>b.y>>b.g>>b.c>>b.d>>b.v))return finish(0);
    int nr;if(!(in>>nr))return finish(0);vector<Base>red(nr);for(auto&b:red)if(!(in>>b.x>>b.y>>b.g>>b.c>>b.d>>b.v))return finish(0);
    int k;if(!(in>>k)||k<1||k>10)return finish(0);vector<Fighter>f(k);for(auto&v:f)if(!(in>>v.x>>v.y>>v.G>>v.C))return finish(0);
    const int dx[4]={-1,1,0,0},dy[4]={0,0,-1,1};string line;getline(out,line);int frames=0;long long total_lines=0;
    while(frames<15000&&getline(out,line)){
        if(++total_lines>2000000)break;if(!line.empty()&&line.back()=='\r')line.pop_back();if(line=="OK"){++frames;continue;}
        istringstream ss(line);string cmd;ss>>cmd;int id,dir,count;
        if(cmd=="move"&&(ss>>id>>dir)&&id>=0&&id<k&&dir>=0&&dir<4){auto&v=f[id];int x=v.x+dx[dir],y=v.y+dy[dir];bool blocked=false;if(x<0||x>=n||y<0||y>=m)blocked=true;else for(auto&b:red)if(!b.destroyed&&b.x==x&&b.y==y)blocked=true;if(!blocked){v.x=x;v.y=y;--v.fuel;}}
        else if(cmd=="attack"&&(ss>>id>>dir>>count)&&id>=0&&id<k&&dir>=0&&dir<4&&count>0&&count<=f[id].missiles){int x=f[id].x+dx[dir],y=f[id].y+dy[dir];for(auto&b:red)if(!b.destroyed&&b.x==x&&b.y==y){f[id].missiles-=count;b.hits+=count;if(b.hits>=b.d)b.destroyed=true;break;}}
        else if(cmd=="fuel"&&(ss>>id>>count)&&id>=0&&id<k&&count>0){auto&v=f[id];for(auto&b:blue)if(b.x==v.x&&b.y==v.y){int take=min({count,b.g,v.G-v.fuel});if(take>0){b.g-=take;v.fuel+=take;}break;}}
        else if(cmd=="missile"&&(ss>>id>>count)&&id>=0&&id<k&&count>0){auto&v=f[id];for(auto&b:blue)if(b.x==v.x&&b.y==v.y){int take=min({count,b.c,v.C-v.missiles});if(take>0){b.c-=take;v.missiles+=take;}break;}}
    }
    double W=0,V=0;for(auto&b:red){W+=b.v;if(b.destroyed)V+=b.v;}if(W<=0)return finish(0);double low=100.0*V/W;if(low<=60)return finish(max(0.0,low));return finish(min(100.0,60.0+log(V/(0.6*W))));
}
