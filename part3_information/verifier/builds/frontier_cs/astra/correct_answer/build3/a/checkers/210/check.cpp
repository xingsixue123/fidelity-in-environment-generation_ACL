#include "common.h"
struct Base{int x,y;long long g,c,d,v;bool dead=false;};
struct Fighter{int x,y;long long G,C,g=0,c=0;bool moved=false;};
// Unlike other tasks, malformed action lines are ignored. Keep a bounded prefix of
// each line, discard the rest, and stop processing after a global byte budget.
struct Lines{
    FILE* f;char buf[65536];size_t p=0,n=0,total=0;bool exhausted=false;
    Lines(const char* path){f=fopen(path,"rb");require(f);}~Lines(){fclose(f);}
    int get(){if(total>=128ull*1024*1024){exhausted=true;return EOF;}if(p==n){n=fread(buf,1,sizeof(buf),f);p=0;if(!n)return EOF;}total++;return (unsigned char)buf[p++];}
    bool next(string& s){s.clear();int c=get();if(c==EOF)return false;bool longline=false;while(c!=EOF&&c!='\n'){if(s.size()<256)s+=char(c);else longline=true;c=get();}if(longline||exhausted)s="INVALID";return true;}
};
int main(int argc,char** argv){return checker_main(argc,argv,[](char** a)->long double{
    Reader in(a[1]);int n=in.integer(1,200),m=in.integer(1,200);for(int i=0;i<n;i++)in.token(200);
    vector<int> blue(n*m,-1),red(n*m,-1);vector<Base> bs,rs;long long W=0,V=0;
    for(int side=0;side<2;side++){
        int k=in.integer(0,n*m);auto& vec=side?rs:bs;auto& loc=side?red:blue;
        for(int i=0;i<k;i++){
            Base b;b.x=in.integer(0,n-1);b.y=in.integer(0,m-1);b.g=in.integer(0,1000);b.c=in.integer(0,2000);b.d=in.integer(0,10);b.v=in.integer(0,250);
            if(side){W+=b.v;if(b.d==0){b.dead=true;V+=b.v;}}loc[b.x*m+b.y]=i;vec.push_back(b);
        }
    }
    int k=in.integer(1,10);vector<Fighter> fs(k);for(auto& f:fs){f.x=in.integer(0,n-1);f.y=in.integer(0,m-1);f.G=in.integer(1,1000);f.C=in.integer(1,1000);}
    Lines out(a[2]);string line;int frame=0,dr[]={-1,1,0,0},dc[]={0,0,-1,1};
    while(frame<15000&&out.next(line)){
        vector<string_view> t;size_t p=0;
        while(p<line.size()){while(p<line.size()&&spacechar((unsigned char)line[p]))p++;size_t start=p;while(p<line.size()&&!spacechar((unsigned char)line[p]))p++;if(p>start)t.emplace_back(line.data()+start,p-start);if(t.size()>5)break;}
        if(t.size()==1&&t[0]=="OK"){frame++;for(auto& f:fs)f.moved=false;continue;}
        if(t.size()<3||t.size()>4)continue;
        long long z[3]={};bool good=true;
        for(size_t i=1;i<t.size();i++){
            auto s=t[i];if(!s.empty()&&s[0]=='+')s.remove_prefix(1);if(s.empty()){good=false;break;}
            auto r=from_chars(s.data(),s.data()+s.size(),z[i-1]);if(r.ec!=errc()||r.ptr!=s.data()+s.size())good=false;
        }
        if(!good||z[0]<0||z[0]>=k)continue;
        auto& f=fs[z[0]];
        if((t[0]=="fuel"||t[0]=="missile")&&t.size()==3){
            int b=blue[f.x*m+f.y];if(b<0||z[1]<0)continue;
            if(t[0]=="fuel"){long long v=min({z[1],bs[b].g,f.G-f.g});bs[b].g-=v;f.g+=v;}
            else{long long v=min({z[1],bs[b].c,f.C-f.c});bs[b].c-=v;f.c+=v;}
        }else if((t[0]=="move"&&t.size()==3)||(t[0]=="attack"&&t.size()==4)){
            if(z[1]<0||z[1]>3)continue;
            int x=f.x+dr[z[1]],y=f.y+dc[z[1]];if(x<0||x>=n||y<0||y>=m)continue;int r=red[x*m+y];
            if(t[0]=="move"){if(f.moved||!f.g||(r>=0&&!rs[r].dead))continue;f.x=x;f.y=y;f.g--;f.moved=true;}
            else{if(r<0||rs[r].dead||z[2]<0||z[2]>f.c)continue;f.c-=z[2];rs[r].d-=z[2];if(rs[r].d<=0){rs[r].dead=true;V+=rs[r].v;}}
        }
    }
    if(W==0)return 0;
    long double low=100.L*V/W;return low<=60?low:min(100.L,60+logl(V/(0.6L*W)));
});}
