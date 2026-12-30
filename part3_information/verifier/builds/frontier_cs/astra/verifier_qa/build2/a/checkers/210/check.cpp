#include "common.hpp"
struct Base {int x,y,g,c,d,v;};
struct Fighter {int x,y,G,C,g=0,c=0;bool moved=false;};
bool command_line(Reader &r,vector<string> &tokens,bool &bad) {
    tokens.clear();bad=false;int ch=r.get();if(ch==EOF)return false;
    string token;
    auto finish=[&](){if(token.empty())return;if(tokens.size()<5)tokens.push_back(token);else bad=true;token.clear();};
    while(ch!=EOF&&ch!='\n'){
        if(white(ch))finish();
        else if(token.size()<64)token.push_back(char(ch));else bad=true;
        ch=r.get();
    }
    finish();return true;
}
bool number(string_view s,long long &v) {
    if(s.empty()||s.size()>64)return false;
    bool neg=false;size_t i=0;if(s[0]=='+'||s[0]=='-'){neg=s[0]=='-';++i;}if(i==s.size())return false;
    unsigned long long a=0,cap=LLONG_MAX;
    for(;i<s.size();++i){if(s[i]<'0'||s[i]>'9')return false;unsigned d=s[i]-'0';if(a>(cap-d)/10)return false;a=10*a+d;}
    v=neg?-static_cast<long long>(a):static_cast<long long>(a);return true;
}
double check(const char *ip,const char *op,const char*) {
    Reader in(ip),out(op,128ull<<20);int n=in.integer(1,200),m=in.integer(1,200);
    for(int i=0;i<n;++i)in.token(200);
    vector<Base>blue,red;vector<int>bi(n*m,-1),ri(n*m,-1);long long W=0,V=0;
    for(int side=0;side<2;++side){int count=in.integer(0,n*m);auto &bases=side?red:blue;auto &index=side?ri:bi;
        for(int i=0;i<count;++i){Base b;b.x=in.integer(0,n-1);b.y=in.integer(0,m-1);b.g=in.integer(0,1000);b.c=in.integer(0,2000);b.d=in.integer(0,10);b.v=in.integer(0,250);index[b.x*m+b.y]=i;bases.push_back(b);if(side)W+=b.v;}}
    int k=in.integer(1,10);vector<Fighter>fighters(k);
    for(auto &f:fighters){f.x=in.integer(0,n-1);f.y=in.integer(0,m-1);f.G=in.integer(1,1000);f.C=in.integer(1,1000);}
    int frames=0;vector<string>t;bool malformed;int dx[]={-1,1,0,0},dy[]={0,0,-1,1};
    while(command_line(out,t,malformed)) {
        if(malformed)continue;
        if(t.size()==1&&t[0]=="OK") {++frames;for(auto &f:fighters)f.moved=false;if(frames==15000){out.end();break;}continue;}
        if(t.size()!=3&&t.size()!=4)continue;
        auto cmd=t[0];if(cmd!="move"&&cmd!="attack"&&cmd!="fuel"&&cmd!="missile")continue;
        if(t.size()!=(cmd=="attack"?4u:3u))continue;
        long long id,a,b=0;if(!number(t[1],id)||!number(t[2],a)||(cmd=="attack"&&!number(t[3],b))||id<0||id>=k)continue;
        auto &f=fighters[id];
        if(cmd=="fuel"||cmd=="missile") {
            int i=bi[f.x*m+f.y];if(i<0||a<=0)continue;auto &base=blue[i];
            if(cmd=="fuel"){if(a<=base.g&&a<=f.G-f.g){base.g-=a;f.g+=a;}}
            else if(a<=base.c&&a<=f.C-f.c){base.c-=a;f.c+=a;}
        } else {
            if(a<0||a>=4)continue;int x=f.x+dx[a],y=f.y+dy[a];if(x<0||x>=n||y<0||y>=m)continue;int r=ri[x*m+y];
            if(cmd=="move") {if(f.moved||f.g<=0||(r>=0&&red[r].d>0))continue;--f.g;f.x=x;f.y=y;f.moved=true;}
            else {if(r<0||red[r].d<=0||b<=0||b>f.c)continue;f.c-=b;red[r].d-=b;if(red[r].d<=0)V+=red[r].v;}
        }
    }
    if(W==0)return 0;return maximize_score(V,0.6*W,100.0*V/W);
}
