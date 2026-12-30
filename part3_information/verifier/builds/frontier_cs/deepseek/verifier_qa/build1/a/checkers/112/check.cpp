#include <bits/stdc++.h>
using namespace std;

struct Scanner {
    string data; size_t pos=0;
    explicit Scanner(const string& path, size_t cap=8u*1024*1024){
        FILE* f=fopen(path.c_str(),"rb"); if(!f) return;
        fseek(f,0,SEEK_END); long sz=ftell(f); fseek(f,0,SEEK_SET);
        if(sz<0){fclose(f);return;} if((size_t)sz>cap) sz=(long)cap;
        data.resize((size_t)sz); size_t rd=fread(data.data(),1,(size_t)sz,f); data.resize(rd); fclose(f);
    }
    void skip(){while(pos<data.size()&&isspace((unsigned char)data[pos]))pos++;}
    bool eof(){skip();return pos>=data.size();}
    bool nextDouble(double&v){
        skip(); if(pos>=data.size())return false;
        const char* p=data.c_str()+pos; char* end=nullptr;
        errno=0; double x=strtod(p,&end);
        if(end==p) return false;
        pos=(size_t)(end-data.c_str()); v=x; return true;
    }
    bool nextInt(long long&v){
        skip(); if(pos>=data.size())return false; size_t i=pos; int sign=1;
        if(data[i]=='+'||data[i]=='-'){if(data[i]=='-')sign=-1;i++;}
        if(i>=data.size()||!isdigit((unsigned char)data[i]))return false;
        long long x=0;
        while(i<data.size()&&isdigit((unsigned char)data[i])){if(x>(LLONG_MAX-9)/10)return false;x=x*10+(data[i]-'0');i++;}
        v=sign*x;pos=i;return true;
    }
};

int main(int argc,char**argv){
    if(argc<3){printf("POINTS 0\n");return 0;}
    try{
        Scanner in(argv[1]), out(argv[2]);
        long long n; if(!in.nextInt(n)||n<2||n>1000){printf("POINTS 0\n");return 0;}
        double X;
        if(!out.nextDouble(X) || !std::isfinite(X) || X < 0){printf("POINTS 0\n");return 0;}
        vector<double> xs(n),ys(n),zs(n);
        for(long long i=0;i<n;i++){
            double x,y,z;
            if(!out.nextDouble(x)||!out.nextDouble(y)||!out.nextDouble(z)){printf("POINTS 0\n");return 0;}
            if(!std::isfinite(x)||!std::isfinite(y)||!std::isfinite(z)){printf("POINTS 0\n");return 0;}
            long double norm2=(long double)x*x+(long double)y*y+(long double)z*z;
            long double lim=(1.0L+1e-9L)*(1.0L+1e-9L)+1e-12L;
            if(norm2>lim){printf("POINTS 0\n");return 0;}
            xs[i]=x;ys[i]=y;zs[i]=z;
        }
        if(!out.eof()){printf("POINTS 0\n");return 0;}
        long double best=1e100L;
        for(long long i=0;i<n;i++) for(long long j=i+1;j<n;j++){
            long double dx=(long double)xs[i]-xs[j], dy=(long double)ys[i]-ys[j], dz=(long double)zs[i]-zs[j];
            long double d2=dx*dx+dy*dy+dz*dz;
            if(d2<best) best=d2;
        }
        double actual=sqrt((double)best);
        double diff=fabs(X-actual);
        double tol=1e-6*max(1.0, fabs(actual));
        if(diff>tol){printf("POINTS 0\n");return 0;}
        // read reference R
        double R=0;
        if(argc>=4){
            Scanner ref(argv[3]);
            if(!ref.nextDouble(R)) R=0;
        }
        if(!(R>0) || !std::isfinite(R)){
            printf("POINTS 0\n"); // grader-side failure; refs are supplied for all cases
            return 0;
        }
        double L=60.0*X/R;
        double P;
        if(L<=60.0) P=L;
        else { double r=X/R; P=60.0+log(r); if(P>100.0)P=100.0; }
        if(!std::isfinite(P)) P=0;
        if(P<0)P=0;
        if(P>100)P=100;
        printf("POINTS %.6f\n",P);
    }catch(...){printf("POINTS 0\n");}
    return 0;
}
