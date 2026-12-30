#include "../common.hpp"
struct Base {int x,y,g,c,d,v;bool dead=false;};
struct Fighter {int x,y,G,C,g=0,c=0;bool moved=false;};
// Streaming, bounded line reader: a huge bad line never allocates huge memory.
struct OutputLines {
    FILE*f;uint64_t bytes=0;bool exhausted=false;
    explicit OutputLines(const char*p):f(fopen(p,"rb")){require(f);}
    ~OutputLines(){fclose(f);}
    bool next(string&s){s.clear();if(exhausted)return false;bool any=false,over=false;int ch;
        while((ch=getc_unlocked(f))!=EOF){any=true;if(++bytes>128u*1024*1024){exhausted=true;return false;}if(ch=='\n')break;if(s.size()<256)s+=char(ch);else over=true;}
        if(over)s="!";
        return any;
    }
};
int main(int argc,char**argv){return run_checker(argc,argv,[](char**a){
    Reader in(a[1]);int n=in.integer(1,200),m=in.integer(1,200);vector<string>grid(n);for(auto&s:grid)s=in.token(200);
    vector<int>blue(n*m,-1),red(n*m,-1);vector<Base>bases[2];long long W=0,V=0;
    for(int side=0;side<2;++side){int cnt=in.integer(0,n*m);for(int i=0;i<cnt;++i){Base b;b.x=in.integer(0,n-1);b.y=in.integer(0,m-1);b.g=in.integer(0,1000);b.c=in.integer(0,2000);b.d=in.integer(0,10);b.v=in.integer(0,250);
        if(side){W+=b.v;b.dead=b.d==0;if(b.dead)V+=b.v;red[b.x*m+b.y]=i;}else blue[b.x*m+b.y]=i;bases[side].push_back(b);}}
    int k=in.integer(1,10);vector<Fighter>f(k);for(auto&v:f){v.x=in.integer(0,n-1);v.y=in.integer(0,m-1);v.G=in.integer(1,1000);v.C=in.integer(1,1000);}
    OutputLines out(a[2]);string s;int frame=0;int dx[]={-1,1,0,0},dy[]={0,0,-1,1};
    clock_t started=clock();uint64_t line_count=0;
    while(frame<15000&&out.next(s)){
        if((++line_count&4095)==0&&double(clock()-started)/CLOCKS_PER_SEC>=8.0)break;
        if(s.empty()||all_of(s.begin(),s.end(),[](unsigned char c){return space(c);}))continue;
        istringstream is(s);string cmd,extra;long long id,dir=0,count=0;is>>cmd;
        if(cmd=="OK"){if(is>>extra)continue;++frame;for(auto&v:f)v.moved=false;continue;}
        if(!(is>>id)||id<0||id>=k)continue;
        if(cmd=="move"){if(!(is>>dir)||dir<0||dir>3)continue;}
        else if(cmd=="attack"){if(!(is>>dir>>count)||dir<0||dir>3||count<0)continue;}
        else if(cmd=="fuel"||cmd=="missile"){if(!(is>>count)||count<0)continue;}
        else continue;
        if(is>>extra)continue;
        auto&v=f[id];
        if(cmd=="move"||cmd=="attack"){
            int x=v.x+dx[dir],y=v.y+dy[dir];if(x<0||x>=n||y<0||y>=m)continue;int r=red[x*m+y];
            if(cmd=="move"){if(v.moved||v.g==0||(r>=0&&!bases[1][r].dead))continue;--v.g;v.x=x;v.y=y;v.moved=true;}
            else {if(r<0||bases[1][r].dead||count>v.c)continue;v.c-=int(count);auto&b=bases[1][r];b.d-=int(count);if(b.d<=0){b.dead=true;V+=b.v;}}
        }else {int b=blue[v.x*m+v.y];if(b<0)continue;auto&B=bases[0][b];if(cmd=="fuel"){int z=min<long long>({count,B.g,v.G-v.g});B.g-=z;v.g+=z;}else{int z=min<long long>({count,B.c,v.C-v.c});B.c-=z;v.c+=z;}}
    }
    if(W==0)return 0.0;
    double low=100.0*V/W;return low<=60?low:min(100.0,60+log(V/(0.6*W)));
});}
