#include "common.hpp"
struct Base {int r,c; long long fuel,missiles,defense,value; bool dead=false;};
struct Fighter {int r,c; long long G,C,fuel=0,missiles=0; bool moved=false;};
bool parse_number(const string& s,long long& v) {
    if(s.empty()||s.size()>20)return false;
    size_t i=0; bool neg=false; if(s[i]=='+'||s[i]=='-'){neg=s[i]=='-';++i;} if(i==s.size())return false;
    unsigned long long x=0;
    for(;i<s.size();++i){if(s[i]<'0'||s[i]>'9')return false; unsigned d=s[i]-'0'; if(x>(uint64_t(LLONG_MAX)-d)/10)return false; x=x*10+d;}
    v=neg?-(long long)x:(long long)x; return true;
}
long double solve(char** av) {
    Tokens in(av[1],4<<20); int n=in.integer(1,200),m=in.integer(1,200);
    // Map rows can be 200 characters, longer than numeric tokens.
    vector<string> grid(n);
    for(auto& row:grid){in.skip(); size_t b=in.p; while(in.p<in.data.size()&&!Tokens::ws(in.data[in.p]))++in.p; row=in.data.substr(b,in.p-b); need((int)row.size()==m);}
    vector<int> blue_at(n*m,-1),red_at(n*m,-1); vector<Base> blue,red;
    long long W=0,V=0;
    for(int side=0;side<2;++side) {
        int count=in.integer(0,n*m); auto& bases=side?red:blue;
        for(int i=0;i<count;++i) {
            Base b; b.r=in.integer(0,n-1); b.c=in.integer(0,m-1); b.fuel=in.integer(0,1000); b.missiles=in.integer(0,2000); b.defense=in.integer(0,10); b.value=in.integer(0,250);
            (side?red_at:blue_at)[b.r*m+b.c]=i;
            if(side){W+=b.value; if(b.defense==0){b.dead=true; V+=b.value;}}
            bases.push_back(b);
        }
    }
    int k=in.integer(1,10); vector<Fighter> f(k);
    for(auto& a:f){a.r=in.integer(0,n-1); a.c=in.integer(0,m-1); a.G=in.integer(1,1000); a.C=in.integer(1,1000);} in.finish();
    ifstream out(av[2],ios::binary); need(bool(out));
    const size_t budget=64<<20; size_t bytes=0; string line; line.reserve(256); bool too_long=false;
    int frame=0; int dr[]={-1,1,0,0},dc[]={0,0,-1,1};
    auto process=[&]() {
        if(too_long)return;
        istringstream ss(line); vector<string> t; string word;
        while(ss>>word){t.push_back(word); if(t.size()>4)return;}
        if(t.size()==1&&t[0]=="OK"){++frame; for(auto& a:f)a.moved=false; return;}
        if(t.size()<3)return;
        long long id,arg,count=0; if(!parse_number(t[1],id)||id<0||id>=k||!parse_number(t[2],arg))return;
        auto& a=f[id];
        if(t[0]=="fuel"||t[0]=="missile") {
            if(t.size()!=3||arg<0)return;
            int bi=blue_at[a.r*m+a.c]; if(bi<0)return;
            auto& b=blue[bi];
            if(t[0]=="fuel") {long long v=min({arg,b.fuel,a.G-a.fuel}); a.fuel+=v; b.fuel-=v;}
            else {long long v=min({arg,b.missiles,a.C-a.missiles}); a.missiles+=v; b.missiles-=v;}
        } else if(t[0]=="move"||t[0]=="attack") {
            if(arg<0||arg>3)return;
            int r=a.r+dr[arg],c=a.c+dc[arg]; if(r<0||r>=n||c<0||c>=m)return;
            int ri=red_at[r*m+c];
            if(t[0]=="move") {
                if(t.size()!=3||a.moved||a.fuel==0||(ri>=0&&!red[ri].dead))return;
                a.r=r; a.c=c; --a.fuel; a.moved=true;
            } else {
                if(t.size()!=4||!parse_number(t[3],count)||count<0||count>a.missiles||ri<0||red[ri].dead)return;
                a.missiles-=count; auto& b=red[ri]; b.defense-=count;
                if(b.defense<=0){b.dead=true; V+=b.value;}
            }
        }
    };
    // Read a bounded prefix; excessively long individual lines are ignored.
    char ch;
    while(frame<15000 && bytes<budget && out.get(ch)) {
        ++bytes;
        if(ch=='\n'){process(); line.clear(); too_long=false;}
        else if(line.size()<4096)line.push_back(ch); else too_long=true;
    }
    if(frame<15000 && bytes<budget && (!line.empty()||too_long))process();
    if(W==0)return 0;
    return maximize_score(V,0.6L*W,100.L*V/W);
}
int main(int c,char** v){return run_checker(c,v,solve);}
