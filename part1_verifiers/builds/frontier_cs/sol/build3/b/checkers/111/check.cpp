#include <bits/stdc++.h>
using namespace std;
int main(int argc,char**argv){
    double points=0;
    try {
        if(argc<4) throw 1;
        if(filesystem::file_size(argv[2])>32000000) throw 1;
        ifstream in(argv[1]),out(argv[2]),ref(argv[3]);
        int n; in>>n;
        long long m,R; if(!(out>>m) || !(ref>>R) || R<=0 || m<0 || m>n) throw 1;
        int space=1; while(space<=n) space*=2;
        if(m*(m-1)/2>=space || m< (long long)floor(sqrt(n/2.0))) throw 1;
        vector<int>a(m); vector<unsigned char> used(n+1,0),seen(space,0);
        if(R*(R-1)/2>=space) throw 1;
        vector<int> reference(R);
        for(int &x:reference){if(!(ref>>x)||x<1||x>n||used[x])throw 1;used[x]=1;}
        for(int i=0;i<R;i++)for(int j=0;j<i;j++){
            int x=reference[i]^reference[j];if(seen[x])throw 1;seen[x]=1;
        }
        fill(used.begin(),used.end(),0);fill(seen.begin(),seen.end(),0);
        for(int &x:a){ if(!(out>>x) || x<1 || x>n || used[x]) throw 1; used[x]=1; }
        string extra; if(out>>extra) throw 1;
        for(int i=0;i<m;i++) for(int j=0;j<i;j++){
            int x=a[i]^a[j]; if(seen[x]) throw 1; seen[x]=1;
        }
        if(m<=R) points=60.0*m/R;
        else points=min(100.0,60.0+log(double(m)/R));
    } catch(...) { points=0; }
    cout<<fixed<<setprecision(12)<<"POINTS "<<points<<'\n';
}
