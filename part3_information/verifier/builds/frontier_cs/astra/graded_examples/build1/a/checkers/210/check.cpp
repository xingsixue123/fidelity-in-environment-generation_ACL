#include "common.hpp"
struct Base{long long g,c,d,v;bool dead=false;};
struct Fighter{int x,y;long long G,C,g=0,c=0;bool moved=false;};
bool number(string_view s,long long &v){if(s.empty()||s.size()>20)return false;size_t i=0;bool neg=false;if(s[i]=='-'||s[i]=='+'){neg=s[i]=='-';++i;}if(i==s.size())return false;v=0;for(;i<s.size();i++){if(s[i]<'0'||s[i]>'9'||v>(LLONG_MAX-(s[i]-'0'))/10)return false;v=v*10+s[i]-'0';}if(neg)v=-v;return true;}
double check(int argc,char **argv){
    require(argc==4);Reader in(argv[1]),out(argv[2],128u*1024*1024,true);int n=in.integer(1,200),m=in.integer(1,200);vector<string>grid(n);for(auto&s:grid)s=in.token(200);
    vector<int>blue(n*m,-1),red(n*m,-1);vector<Base>B,R;long long W=0,V=0;
    for(int side=0;side<2;side++){
        int c=in.integer(0,n*m);for(int i=0;i<c;i++){
            int x=in.integer(0,n-1),y=in.integer(0,m-1);Base b;b.g=in.integer(0,1000);b.c=in.integer(0,2000);b.d=in.integer(0,10);b.v=in.integer(0,250);
            if(!side){blue[x*m+y]=B.size();B.push_back(b);}else{red[x*m+y]=R.size();R.push_back(b);W+=b.v;}
        }
    }
    int k=in.integer(1,10);vector<Fighter>F(k);for(auto&f:F){f.x=in.integer(0,n-1);f.y=in.integer(0,m-1);f.G=in.integer(1,1000);f.C=in.integer(1,1000);}
    int dr[]={-1,1,0,0},dc[]={0,0,-1,1},frame=0;clock_t started=clock();uint64_t lines=0;
    while(frame<15000){
        if((++lines&4095)==0&&double(clock()-started)/CLOCKS_PER_SEC>=8.0)break;
        string line;int ch=out.get();if(ch==EOF)break;bool longline=false;
        while(ch!=EOF&&ch!='\n'){if(line.size()<1024)line.push_back(char(ch));else longline=true;ch=out.get();}
        if(out.used>=out.cap)break;
        if(longline)continue;
        array<string_view,5>t;size_t nt=0,pos=0;
        while(pos<line.size()&&nt<5){while(pos<line.size()&&Reader::ws((unsigned char)line[pos]))++pos;if(pos==line.size())break;size_t begin=pos;while(pos<line.size()&&!Reader::ws((unsigned char)line[pos]))++pos;t[nt++]=string_view(line).substr(begin,pos-begin);}
        if(!nt)continue;
        if(t[0]=="OK"&&nt==1){++frame;for(auto&f:F)f.moved=false;continue;}
        if(nt<3||nt>4)continue;
        long long id,dir=0,count=0;if(!number(t[1],id)||id<0||id>=k)continue;auto &f=F[id];
        if(t[0]=="fuel"||t[0]=="missile"){
            if(nt!=3||!number(t[2],count)||count<=0)continue;int bi=blue[f.x*m+f.y];if(bi<0)continue;auto&b=B[bi];
            if(t[0]=="fuel"){long long z=min({count,b.g,f.G-f.g});b.g-=z;f.g+=z;}
            else{long long z=min({count,b.c,f.C-f.c});b.c-=z;f.c+=z;}
        }else if(t[0]=="move"||t[0]=="attack"){
            bool attack=t[0]=="attack";if(nt!=(attack?4u:3u)||!number(t[2],dir)||dir<0||dir>3)continue;
            if(attack&&(!number(t[3],count)||count<=0||count>f.c))continue;
            int x=f.x+dr[dir],y=f.y+dc[dir];if(x<0||x>=n||y<0||y>=m)continue;int ri=red[x*m+y];
            if(attack){if(ri<0||R[ri].dead)continue;f.c-=count;R[ri].d-=count;if(R[ri].d<=0){R[ri].dead=true;V+=R[ri].v;}}
            else{if(f.moved||f.g==0||(ri>=0&&!R[ri].dead))continue;f.x=x;f.y=y;--f.g;f.moved=true;}
        }
    }
    if(W==0)return 0;double low=100.0*V/W;return low<=60?low:min(100.0,60+log(V/(0.6*W)));
}
int main(int argc,char **argv){try{points(check(argc,argv));}catch(...){points(0);}}
