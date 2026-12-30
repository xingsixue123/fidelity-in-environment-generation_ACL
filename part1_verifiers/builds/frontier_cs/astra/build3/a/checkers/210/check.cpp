#include "common.hpp"
struct Base{long long fuel,missiles,defense,value,hits=0;bool dead=false;};
struct Fighter{int x,y;long long G,C,fuel=0,missiles=0;bool moved=false;};
int main(int argc,char**argv){return checked(argc,argv,[](char**v)->long double{
    Reader in(v[1]);int n=in.integer(1,200),m=in.integer(1,200);vector<string>grid(n);for(auto&s:grid)s=in.token(200);
    vector<int>blue(n*m,-1),red(n*m,-1);vector<Base>bases[2];long long W=0,V=0;
    for(int side=0;side<2;side++){int nb=in.integer(0,n*m);for(int i=0;i<nb;i++){
        int x=in.integer(0,n-1),y=in.integer(0,m-1);Base b;
        b.fuel=in.integer(0,1000);b.missiles=in.integer(0,2000);b.defense=in.integer(0,10);b.value=in.integer(0,250);
        if(side){W+=b.value;if(b.defense==0){b.dead=true;V+=b.value;}red[x*m+y]=i;}else blue[x*m+y]=i;
        bases[side].push_back(b);}}
    int k=in.integer(1,10);vector<Fighter>fs(k);for(auto&f:fs){f.x=in.integer(0,n-1);f.y=in.integer(0,m-1);f.G=in.integer(1,1000);f.C=in.integer(1,1000);}
    FILE* fp=fopen(v[2],"rb");need(fp);unique_ptr<FILE,decltype(&fclose)>guard(fp,fclose);
    const int dx[]={-1,1,0,0},dy[]={0,0,-1,1};size_t bytes=0;int frame=0;
    while(frame<15000&&bytes<64u*1024u*1024u){
        string line;bool longline=false,any=false;int ch;
        while(bytes<64u*1024u*1024u&&(ch=getc_unlocked(fp))!=EOF){bytes++;any=true;if(ch=='\n')break;if(line.size()<256)line+=char(ch);else longline=true;}
        if(bytes==64u*1024u*1024u&&ch!='\n')break;
        if(!any)break;if(longline)continue;
        istringstream ss(line);vector<string>t;string word;while(ss>>word){t.push_back(word);if(t.size()>4)break;}if(t.empty())continue;
        if(t.size()==1&&t[0]=="OK"){frame++;for(auto&f:fs)f.moved=false;continue;}
        auto number=[](const string&s,long long&v){size_t i=0;if(!s.empty()&&s[0]=='+')i++;if(i==s.size())return false;v=0;for(;i<s.size();i++){if(s[i]<'0'||s[i]>'9'||v>(LLONG_MAX-(s[i]-'0'))/10)return false;v=v*10+s[i]-'0';}return true;};
        long long id,arg,cnt=0;if(t.size()<3||!number(t[1],id)||id>=k||!number(t[2],arg))continue;
        auto&f=fs[id];
        if(t[0]=="fuel"||t[0]=="missile"){
            if(t.size()!=3||arg<=0)continue;int b=blue[f.x*m+f.y];if(b<0)continue;auto&base=bases[0][b];
            if(t[0]=="fuel"){long long z=min({arg,base.fuel,f.G-f.fuel});f.fuel+=z;base.fuel-=z;}
            else {long long z=min({arg,base.missiles,f.C-f.missiles});f.missiles+=z;base.missiles-=z;}
        }else if(t[0]=="move"||t[0]=="attack"){
            if(arg>3)continue;int x=f.x+dx[arg],y=f.y+dy[arg];if(x<0||x>=n||y<0||y>=m)continue;int b=red[x*m+y];
            if(t[0]=="move"){
                if(t.size()!=3||f.moved||!f.fuel||(b>=0&&!bases[1][b].dead))continue;
                f.x=x;f.y=y;f.fuel--;f.moved=true;
            }else{
                if(t.size()!=4||!number(t[3],cnt)||cnt<=0||cnt>f.missiles||b<0||bases[1][b].dead)continue;
                f.missiles-=cnt;auto&base=bases[1][b];base.hits+=cnt;if(base.hits>=base.defense){base.dead=true;V+=base.value;}
            }
        }
    }
    if(!W)return 0;long double low=100.L*V/W;return low<=60?low:min(100.L,60+logl(V/(0.6L*W)));
});}
