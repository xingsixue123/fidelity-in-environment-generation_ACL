#include "common.hpp"
struct Base{long long fuel,missiles,defense,value;bool dead=false;};
struct Fighter{int x,y;long long G,C,fuel=0,missiles=0;bool moved=false;};
int main(int argc,char**argv){return run_checker(argc,argv,[](char**a){
    Reader in(a[1]);int n=in.integer(1,200),m=in.integer(1,200);vector<string>grid(n);for(auto&s:grid){s=in.token(200);require(s.size()==size_t(m));}
    vector<int>blue(n*m,-1),red(n*m,-1);vector<Base>bases[2];long double W=0,V=0;
    for(int side=0;side<2;++side){int count=in.integer(0,n*m);for(int i=0;i<count;++i){int x=in.integer(0,n-1),y=in.integer(0,m-1);Base b;b.fuel=in.integer(0,1000);b.missiles=in.integer(0,2000);b.defense=in.integer(0,10);b.value=in.integer(0,250);if(side){red[x*m+y]=i;W+=b.value;if(b.defense==0){b.dead=true;V+=b.value;}}else blue[x*m+y]=i;bases[side].push_back(b);}}
    int k=in.integer(1,10);vector<Fighter>f(k);for(auto&v:f){v.x=in.integer(0,n-1);v.y=in.integer(0,m-1);v.G=in.integer(1,1000);v.C=in.integer(1,1000);}in.end();
    ifstream output(a[2],ios::binary);require(bool(output));int frame=0;size_t bytes=0,line_count=0;const size_t budget=128u*1024*1024;clock_t started=clock();
    while(frame<15000 && bytes<budget){string line;bool huge=false,got=false,newline=false;char ch;
        if((++line_count&4095)==0 && double(clock()-started)/CLOCKS_PER_SEC>8.0)break;
        while(bytes<budget&&output.get(ch)){++bytes;got=true;if(ch=='\n'){newline=true;break;}if(line.size()<4096)line+=ch;else huge=true;}
        if(bytes==budget&&!newline)break;
        if(!got)break;if(huge)continue;istringstream ss(line);vector<string>tok;string s;while(ss>>s){tok.push_back(s);if(tok.size()>5)break;}if(tok.empty())continue;
        if(tok.size()==1&&tok[0]=="OK"){++frame;for(auto&v:f)v.moved=false;continue;}
        string cmd=tok[0];int need=cmd=="attack"?4:(cmd=="move"||cmd=="fuel"||cmd=="missile"?3:0);if(!need||int(tok.size())!=need)continue;
        long long arg[3]={};bool valid=true;for(int i=1;i<need;++i){string t=tok[i];size_t p=0;bool neg=false;if(!t.empty()&&(t[0]=='+'||t[0]=='-')){neg=t[0]=='-';++p;}if(p==t.size()||t.size()>32){valid=false;break;}uint64_t v=0;for(;p<t.size();++p){if(t[p]<'0'||t[p]>'9'||v>(uint64_t(LLONG_MAX)-(t[p]-'0'))/10){valid=false;break;}v=v*10+t[p]-'0';}arg[i-1]=neg?-static_cast<long long>(v):static_cast<long long>(v);}
        if(!valid||arg[0]<0||arg[0]>=k)continue;auto&v=f[arg[0]];
        if(cmd=="fuel"||cmd=="missile"){int b=blue[v.x*m+v.y];if(b<0||arg[1]<0)continue;long long&stock=cmd=="fuel"?bases[0][b].fuel:bases[0][b].missiles;long long&carry=cmd=="fuel"?v.fuel:v.missiles;long long cap=cmd=="fuel"?v.G:v.C;long long add=min({arg[1],stock,cap-carry});stock-=add;carry+=add;continue;}
        if(arg[1]<0||arg[1]>3)continue;int dx[]={-1,1,0,0},dy[]={0,0,-1,1};int x=v.x+dx[arg[1]],y=v.y+dy[arg[1]];if(x<0||x>=n||y<0||y>=m)continue;int r=red[x*m+y];
        if(cmd=="move"){if(v.moved||v.fuel==0||(r>=0&&!bases[1][r].dead))continue;--v.fuel;v.x=x;v.y=y;v.moved=true;}
        else{if(r<0||bases[1][r].dead||arg[2]<0||arg[2]>v.missiles)continue;v.missiles-=arg[2];auto&b=bases[1][r];b.defense-=arg[2];if(b.defense<=0){b.dead=true;V+=b.value;}}
    }
    return W==0?0.L:maximize_score(V,.6L*W,100*V/W);
});}
