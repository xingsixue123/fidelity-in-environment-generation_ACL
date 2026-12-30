#include <bits/stdc++.h>
using namespace std;
struct Reader{FILE*f;Reader(const char*p){f=fopen(p,"rb");}bool token(string&s){s.clear();if(!f)return false;int c;do c=fgetc(f);while(c!=EOF&&isspace(c));if(c==EOF)return false;do{if(s.size()>=1048576)return true;s+=char(c);c=fgetc(f);}while(c!=EOF&&!isspace(c));return true;}};
bool realnum(Reader&in,double&v){string s;if(!in.token(s))return false;size_t i=0;if(i<s.size()&&(s[i]=='+'||s[i]=='-'))++i;bool digit=false,dot=false;while(i<s.size()&&(isdigit((unsigned char)s[i])||s[i]=='.')){if(s[i]=='.'){if(dot)return false;dot=true;}else digit=true;++i;}if(!digit)return false;if(i<s.size()&&(s[i]=='e'||s[i]=='E')){++i;if(i<s.size()&&(s[i]=='+'||s[i]=='-'))++i;size_t st=i;while(i<s.size()&&isdigit((unsigned char)s[i]))++i;if(i==st)return false;}if(i!=s.size())return false;char*e;v=strtod(s.c_str(),&e);return *e==0&&isfinite(v);}
struct Vec{double x,y;};
double dot(Vec a,Vec b){return a.x*b.x+a.y*b.y;}
struct Square{Vec c,axis[2];double lo[2],hi[2];};
struct Cell{double x,y;bool operator==(const Cell&o)const{return x==o.x&&y==o.y;}};
struct CellHash{size_t operator()(Cell c)const{uint64_t a,b;memcpy(&a,&c.x,8);memcpy(&b,&c.y,8);a^=b+0x9e3779b97f4a7c15ULL+(a<<6)+(a>>2);return a;}};
bool separate(const Square&a,const Square&b){
    const Square*sq[2]={&a,&b};
    for(int z=0;z<2;++z)for(int k=0;k<2;++k){
        Vec axis=sq[z]->axis[k];
        double ca=dot(a.c,axis),cb=dot(b.c,axis);
        double ra=0,rb=0;
        for(int j=0;j<2;++j){ra+=0.5*abs(dot(axis,a.axis[j]));rb+=0.5*abs(dot(axis,b.axis[j]));}
        double overlap=min(ca+ra,cb+rb)-max(ca-ra,cb-rb);
        if(overlap<=1e-7)return true;
    }
    return false;
}
int main(int argc,char**argv){
    if(argc<4){puts("POINTS 0");return 0;}Reader in(argv[1]),out(argv[2]),ref(argv[3]);double nd,L,s;
    if(!realnum(in,nd)||!realnum(out,L)||!realnum(ref,s)||!isfinite(L)||L<=0){puts("POINTS 0");return 0;}int n=(int)nd;
    vector<Square>sq(n);const double eps=1e-7,pi=acos(-1.0);
    for(int i=0;i<n;++i){
        double angle;if(!realnum(out,sq[i].c.x)||!realnum(out,sq[i].c.y)||!realnum(out,angle)||angle<0||angle>=180){puts("POINTS 0");return 0;}
        double co=cos(angle*pi/180),si=sin(angle*pi/180);sq[i].axis[0]={co,si};sq[i].axis[1]={-si,co};
        double h=0.5*(abs(co)+abs(si));
        if(sq[i].c.x-h < -eps||sq[i].c.y-h < -eps||sq[i].c.x+h>L+eps||sq[i].c.y+h>L+eps){puts("POINTS 0");return 0;}
        sq[i].lo[0]=sq[i].c.x-h;sq[i].hi[0]=sq[i].c.x+h;sq[i].lo[1]=sq[i].c.y-h;sq[i].hi[1]=sq[i].c.y+h;
    }
    string extra;if(out.token(extra)){puts("POINTS 0");return 0;}
    if(n<=3000){
        for(int i=0;i<n;++i)for(int j=0;j<i;++j)if(!separate(sq[i],sq[j])){puts("POINTS 0");return 0;}
    }else{
        double cellsize=sqrt(2.0)+2e-7;
        auto cellof=[&](Vec p){Cell c{floor(p.x/cellsize),floor(p.y/cellsize)};if(c.x==0)c.x=0;if(c.y==0)c.y=0;return c;};
        unordered_map<Cell,vector<int>,CellHash>bins;bins.reserve(2*n);
        for(int i=0;i<n;++i){
            Cell base=cellof(sq[i].c);
            for(int dx=-1;dx<=1;++dx)for(int dy=-1;dy<=1;++dy){
                auto it=bins.find({base.x+dx,base.y+dy});
                if(it!=bins.end())for(int j:it->second)if(!separate(sq[i],sq[j])){puts("POINTS 0");return 0;}
            }
            bins[base].push_back(i);
        }
    }
    long long root=llround(sqrt((double)n));double points;
    if(root*root==n)points=L<=sqrt((double)n)+1e-12?100:0;
    else{double low=60*s/L;points=low<=60?low:min(100.0,60+log(s/L));}
    printf("POINTS %.10f\n",points);
}
