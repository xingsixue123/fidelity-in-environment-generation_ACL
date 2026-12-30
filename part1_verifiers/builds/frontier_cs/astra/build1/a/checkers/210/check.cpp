#include "common.h"
struct Base {int x,y;long long fuel,ammo,defense,value;bool dead=false;};
struct Fighter {int x,y,G,C;long long fuel=0,ammo=0;bool moved=false;};
int main(int argc,char** argv){return checker_main(argc,argv,[](char** a){
    clock_t started=clock();size_t lineCount=0;
    Tokens in(a[1]);int n=in.integer(1,200),m=in.integer(1,200);vector<string> grid(n);
    for(auto& row:grid){row=string(in.next(200));require(int(row.size())==m);}
    vector<int> blueAt(n*m,-1),redAt(n*m,-1);vector<Base> blue,red;
    for(int side=0;side<2;side++){
        int count=in.integer(0,n*m);auto& bases=side?red:blue;auto& at=side?redAt:blueAt;
        for(int i=0;i<count;i++){
            Base b;b.x=in.integer(0,n-1);b.y=in.integer(0,m-1);b.fuel=in.integer(0,1000);b.ammo=in.integer(0,2000);b.defense=in.integer(0,10);b.value=in.integer(0,250);
            require(at[b.x*m+b.y]==-1);at[b.x*m+b.y]=i;bases.push_back(b);
        }
    }
    int k=in.integer(1,10);vector<Fighter> f(k);
    for(auto& v:f){v.x=in.integer(0,n-1);v.y=in.integer(0,m-1);v.G=in.integer(1,1000);v.C=in.integer(1,1000);}in.end();
    long long total=0,value=0;for(auto b:red)total+=b.value;
    constexpr size_t cap=64u<<20;string output=read_file(a[2],cap,true);
    if(output.size()==cap){size_t e=output.rfind('\n');output.resize(e==string::npos?0:e+1);}
    const int dx[]={-1,1,0,0},dy[]={0,0,-1,1};int frame=0;size_t start=0;
    while(start<output.size()&&frame<15000){
        if((++lineCount&1023)==0&&double(clock()-started)/CLOCKS_PER_SEC>=8.0)break;
        size_t end=output.find('\n',start);if(end==string::npos)end=output.size();size_t len=end-start;
        if(len>0&&len<=256){
            try {
                Tokens t(output.substr(start,len));string op(t.next(16));
                if(op=="OK"){t.end();++frame;for(auto& v:f)v.moved=false;}
                else {
                    require(op=="move"||op=="attack"||op=="fuel"||op=="missile");int id=t.integer(0,k-1);auto& v=f[id];
                    int dir=0;long long count=0;
                    if(op=="move"||op=="attack")dir=t.integer(0,3);
                    if(op!="move")count=t.integer(0,LLONG_MAX);t.end();
                    if(op=="fuel"||op=="missile"){
                        int b=blueAt[v.x*m+v.y];require(b>=0);
                        if(op=="fuel"){auto z=min({count,blue[b].fuel,v.G-v.fuel});v.fuel+=z;blue[b].fuel-=z;}
                        else {auto z=min({count,blue[b].ammo,v.C-v.ammo});v.ammo+=z;blue[b].ammo-=z;}
                    }else{
                        int x=v.x+dx[dir],y=v.y+dy[dir];require(x>=0&&x<n&&y>=0&&y<m);int b=redAt[x*m+y];
                        if(op=="move"){
                            require(!v.moved&&v.fuel>0&&(b<0||red[b].dead));v.x=x;v.y=y;--v.fuel;v.moved=true;
                        }else{
                            require(b>=0&&!red[b].dead&&count<=v.ammo);v.ammo-=count;red[b].defense-=count;
                            if(red[b].defense<=0){red[b].dead=true;value+=red[b].value;}
                        }
                    }
                }
            }catch(const Invalid&){} // Invalid lines have no effect; parsing precedes mutation.
        }
        start=end+1;
    }
    if(total==0)return 0.0;return maximizing(value,0.6*total,100.0*value/total);
});}
