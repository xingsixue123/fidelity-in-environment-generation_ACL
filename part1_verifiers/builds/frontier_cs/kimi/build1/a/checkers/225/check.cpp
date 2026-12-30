#include <bits/stdc++.h>
using namespace std;
int main(int argc, char **argv) {
    ios::sync_with_stdio(false); cin.tie(nullptr);
    try {
        if (argc < 3) { cout << "POINTS 0\n"; return 0; }
        ifstream in(argv[1]), out(argv[2]);
        int n,q; if(!(in>>n>>q)||n<1||n>4096||q<1||q>65536)throw 1;
        vector<int> a(n+1),pos(n+1);
        for(int i=1;i<=n;++i){if(!(in>>a[i])||a[i]<1||a[i]>n)throw 1;pos[a[i]]=i;}
        vector<pair<int,int>> req(q);
        for(auto &[l,r]:req)if(!(in>>l>>r)||l<1||r>n||l>r)throw 1;
        int cnt;if(!(out>>cnt)||cnt<n||cnt>2200000){cout<<"POINTS 0\n";return 0;}
        vector<uint32_t> left(cnt+1),right(cnt+1),mn(cnt+1),mx(cnt+1),sz(cnt+1);
        for(int i=1;i<=n;++i)mn[i]=mx[i]=a[i],sz[i]=1;
        for(int id=n+1;id<=cnt;++id){
            uint32_t u,v;if(!(out>>u>>v)||u<1||v<1||u>=uint32_t(id)||v>=uint32_t(id)||mx[u]>=mn[v]){cout<<"POINTS 0\n";return 0;}
            left[id]=u;right[id]=v;mn[id]=mn[u];mx[id]=mx[v];sz[id]=sz[u]+sz[v];
            if(sz[id]>uint32_t(n)){cout<<"POINTS 0\n";return 0;}
        }
        vector<uint32_t> stack;stack.reserve(n);
        for(auto [l,r]:req){
            int id;if(!(out>>id)||id<1||id>cnt){cout<<"POINTS 0\n";return 0;}
            if(sz[id]!=uint32_t(r-l+1)){cout<<"POINTS 0\n";return 0;}
            stack.assign(1,id);
            while(!stack.empty()){
                uint32_t node=stack.back();stack.pop_back();
                if(node<=uint32_t(n)){
                    int p=pos[mn[node]];if(p<l||p>r){cout<<"POINTS 0\n";return 0;}
                }else{stack.push_back(left[node]);stack.push_back(right[node]);}
            }
        }
        string extra;if(out>>extra){cout<<"POINTS 0\n";return 0;}
        double low=100.0*(1.0-double(cnt)/2200000.0);
        double points=low<=60?max(0.0,low):min(100.0,60.0+log(880000.0/cnt));
        cout<<fixed<<setprecision(10)<<"POINTS "<<points<<'\n';
    }catch(...){cout<<"POINTS 0\n";}
}
