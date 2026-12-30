#include "common.hpp"
struct Base {int x,y;long long fuel,missiles,defense,value;};
struct Fighter {int x,y;long long G,C,fuel=0,missiles=0;bool moved=false;};
// Line parser is deliberately nonthrowing: malformed actions are ignored.
bool number(const string &s,long long &v) {
    if(s.empty())return false;
    size_t i=0;bool neg=false;if(s[0]=='+'||s[0]=='-'){neg=s[0]=='-';++i;}
    if(i==s.size())return false;
    uint64_t x=0,bound=uint64_t(LLONG_MAX)+neg;
    for(;i<s.size();++i){unsigned d=(unsigned char)s[i]-'0';if(d>9 || x>(bound-d)/10)return false;x=x*10+d;}
    v=neg ? (x==uint64_t(LLONG_MAX)+1?LLONG_MIN:-static_cast<long long>(x)):static_cast<long long>(x);return true;
}
int main(int argc,char **argv) { return run_checker(argc,argv,[](char **a) {
    Reader in(a[1]),out(a[2],64ull<<20);int n=in.integer(1,200),m=in.integer(1,200);
    for(int i=0;i<n;++i)in.token(200);
    vector<int> blueAt(n*m,-1),redAt(n*m,-1);vector<Base> blue,red;long long W=0,V=0;
    for(int side=0;side<2;++side){int num=in.integer(0,n*m);auto &bases=side?red:blue;auto &at=side?redAt:blueAt;
        for(int j=0;j<num;++j){Base b;b.x=in.integer(0,n-1);b.y=in.integer(0,m-1);b.fuel=in.integer(0,1000);b.missiles=in.integer(0,2000);b.defense=in.integer(0,10);b.value=in.integer(0,250);at[b.x*m+b.y]=j;bases.push_back(b);if(side)W+=b.value;}}
    int k=in.integer(1,10);vector<Fighter> fs(k);
    for(auto &f:fs){f.x=in.integer(0,n-1);f.y=in.integer(0,m-1);f.G=in.integer(1,1000);f.C=in.integer(1,1000);}
    int frames=0;const int dx[]={-1,1,0,0},dy[]={0,0,-1,1};
    // Whitespace is streamed; malformed or enormous tokens never accumulate.
    while(out.peek()!=EOF){vector<string> tok;string word;bool badLine=false,inWord=false;
        auto finishWord=[&](){if(!inWord)return;if(tok.size()<5)tok.push_back(word);else badLine=true;word.clear();inWord=false;};
        while(out.peek()!=EOF && out.peek()!='\n'){int c=out.get();if(frames==15000)require(spacechar(c));
            if(spacechar(c))finishWord();else{inWord=true;if(word.size()<1024)word+=char(c);else badLine=true;}}
        finishWord();if(out.peek()=='\n')out.get();if(frames==15000 || badLine)continue;
        if(tok.empty())continue;
        if(tok.size()==1 && tok[0]=="OK"){++frames;for(auto &f:fs)f.moved=false;continue;}
        bool attack=tok[0]=="attack",move=tok[0]=="move",fuel=tok[0]=="fuel",missile=tok[0]=="missile";
        if(!(attack||move||fuel||missile) || tok.size()!=(attack?4u:3u))continue;
        long long id,arg,count=0;if(!number(tok[1],id)||!number(tok[2],arg)||(attack&&!number(tok[3],count))||id<0||id>=k)continue;
        auto &f=fs[id];
        if(move||attack){if(arg<0||arg>3)continue;int x=f.x+dx[arg],y=f.y+dy[arg];if(x<0||x>=n||y<0||y>=m)continue;int rid=redAt[x*m+y];
            if(move){if(f.moved||f.fuel<=0||(rid>=0&&red[rid].defense>0))continue;--f.fuel;f.x=x;f.y=y;f.moved=true;}
            else{if(count<=0||count>f.missiles||rid<0||red[rid].defense<=0)continue;f.missiles-=count;auto &b=red[rid];b.defense=max(0ll,b.defense-count);if(b.defense==0)V+=b.value;}}
        else {int bid=blueAt[f.x*m+f.y];if(bid<0||arg<=0)continue;auto &b=blue[bid];
            if(fuel){if(arg>b.fuel||arg>f.G-f.fuel)continue;b.fuel-=arg;f.fuel+=arg;}
            else{if(arg>b.missiles||arg>f.C-f.missiles)continue;b.missiles-=arg;f.missiles+=arg;}}
    }
    if(W==0)return 0.0;
    return maximizing(V,0.6*W,100.0*V/W);
}); }
