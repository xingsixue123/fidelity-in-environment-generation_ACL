#include "common.hpp"
struct Base{int x,y;long long fuel,missiles,defense,value;};
struct Fighter{int x,y;long long G,C,fuel=0,missiles=0;bool moved=false;};
static bool parseint(const string&s,long long&v){
    if(s.empty())return false;
    size_t i=0;bool neg=false;if(s[i]=='+'||s[i]=='-'){neg=s[i]=='-';++i;}if(i==s.size())return false;
    unsigned long long a=0,lim=neg?1ull+LLONG_MAX:LLONG_MAX;
    for(;i<s.size();++i){if(s[i]<'0'||s[i]>'9')return false;unsigned d=s[i]-'0';if(a>(lim-d)/10)return false;a=a*10+d;}
    v=neg?(a==1ull+LLONG_MAX?LLONG_MIN:-(long long)a):(long long)a;return true;
}
// Read a command without retaining unbounded lines. Numeric leading zeros
// are normalized; arbitrary amounts of whitespace remain valid separators.
static bool command(Reader&out,vector<string>&t){
    if(out.peek()==EOF)return false;
    t.clear();string word;bool active=false,bad=false;
    auto finish=[&](){if(active){if(t.size()<5)t.push_back(word);else bad=true;word.clear();active=false;}};
    int ch;
    while((ch=out.get())!=EOF&&ch!='\n'){
        if(spacec(ch)){finish();continue;}
        active=true;
        if(t.size()>=4){bad=true;continue;}
        bool zero=!t.empty()&&(word=="0"||word=="+0"||word=="-0");
        if(zero&&ch>='0'&&ch<='9'){word.back()=(char)ch;continue;}
        if(word.size()<64)word+=(char)ch;else bad=true;
    }
    finish();if(bad)t.clear();return true;
}
int main(int argc,char**argv){return checkedMain(argc,argv,[](Reader&in,Reader&out,const char*){
    int n=in.integer(1,200),m=in.integer(1,200);for(int i=0;i<n;++i)need((int)in.token(200).size()==m);
    vector<int>blueat(n*m,-1),redat(n*m,-1);vector<Base>blue,red;long long W=0,V=0;
    for(int side=0;side<2;++side){int count=in.integer(0,n*m);auto&bases=side?red:blue;auto&at=side?redat:blueat;
        for(int i=0;i<count;++i){Base b;b.x=in.integer(0,n-1);b.y=in.integer(0,m-1);b.fuel=in.integer(0,1000);b.missiles=in.integer(0,2000);b.defense=in.integer(0,10);b.value=in.integer(0,250);at[b.x*m+b.y]=i;bases.push_back(b);if(side)W+=b.value;}
    }
    int k=in.integer(1,10);vector<Fighter>f(k);for(auto&a:f){a.x=in.integer(0,n-1);a.y=in.integer(0,m-1);a.G=in.integer(1,1000);a.C=in.integer(1,1000);}
    int frames=0;vector<string>t;const int dx[]={-1,1,0,0},dy[]={0,0,-1,1};
    while(command(out,t)){
        if(t.empty())continue;
        if(t.size()==1&&t[0]=="OK"){
            ++frames;for(auto&a:f)a.moved=false;
            if(frames==15000){need(out.end());break;}continue;
        }
        bool move=t[0]=="move",attack=t[0]=="attack",fuel=t[0]=="fuel",missile=t[0]=="missile";
        if(!(move||attack||fuel||missile)||t.size()!=(attack?4u:3u))continue;
        long long id,d=0,count=0;if(!parseint(t[1],id)||id<0||id>=k)continue;
        if(move||attack){if(!parseint(t[2],d)||d<0||d>3)continue;if(attack&&(!parseint(t[3],count)||count<=0))continue;}
        else if(!parseint(t[2],count)||count<=0)continue;
        auto&a=f[id];
        if(fuel||missile){int b=blueat[a.x*m+a.y];if(b<0)continue;
            long long&stock=fuel?blue[b].fuel:blue[b].missiles;long long&carried=fuel?a.fuel:a.missiles;long long cap=fuel?a.G:a.C;
            if(count<=stock&&count<=cap-carried){stock-=count;carried+=count;}continue;
        }
        int x=a.x+dx[d],y=a.y+dy[d];if(x<0||x>=n||y<0||y>=m)continue;int r=redat[x*m+y];
        if(move){if(a.moved||a.fuel==0||(r>=0&&red[r].defense>0))continue;a.x=x;a.y=y;--a.fuel;a.moved=true;}
        else{if(r<0||red[r].defense<=0||count>a.missiles)continue;a.missiles-=count;red[r].defense-=count;if(red[r].defense<=0)V+=red[r].value;}
    }
    if(W==0)return 0.0;
    return maximizing(V,.6*W,100.0*V/W);
});}
