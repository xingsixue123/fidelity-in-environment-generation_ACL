#include <bits/stdc++.h>
using namespace std;

static const int MAXN = 400005;
static int lc[MAXN], rc[MAXN], sz[MAXN], val[MAXN];
static long long sm[MAXN], mn1[MAXN], mx1[MAXN];
static uint32_t pr[MAXN];
static int nodeCnt=0;
static mt19937_64 rng(712367821ULL);
static const long long INF = (1LL<<60);

static int newNode(int v){
    int t=++nodeCnt;
    lc[t]=rc[t]=0; sz[t]=1; val[t]=v; sm[t]=v; mn1[t]=mx1[t]=v;
    pr[t]=(uint32_t)rng(); return t;
}
static inline int getSz(int t){ return t?sz[t]:0; }
static inline long long getSm(int t){ return t?sm[t]:0; }
static void upd(int t){
    if(!t) return;
    int l=lc[t], r=rc[t];
    sz[t]=1+getSz(l)+getSz(r);
    sm[t]=getSm(l)+val[t]+getSm(r);
    long long lo=INF, hi=-INF;
    if(l){ lo=min(lo,mn1[l]); hi=max(hi,mx1[l]); }
    long long through=getSm(l)+val[t];
    lo=min(lo,through); hi=max(hi,through);
    if(r){ lo=min(lo,through+mn1[r]); hi=max(hi,through+mx1[r]); }
    mn1[t]=lo; mx1[t]=hi;
}
static void split(int t,int k,int &a,int &b){
    if(!t){ a=b=0; return; }
    if(getSz(lc[t])>=k){
        int nl;
        split(lc[t],k,a,nl);
        lc[t]=nl; b=t; upd(b);
    } else {
        int nr;
        split(rc[t], k-getSz(lc[t])-1, nr, b);
        rc[t]=nr; a=t; upd(a);
    }
}
static int mergeTreap(int a,int b){
    if(!a) return b;
    if(!b) return a;
    if(pr[a] > pr[b]){
        rc[a]=mergeTreap(rc[a],b); upd(a); return a;
    } else {
        lc[b]=mergeTreap(a,lc[b]); upd(b); return b;
    }
}
static bool findZero(int t,long long acc,int &cons){
    if(!t) return false;
    int l=lc[t];
    if(l){
        long long target=-acc;
        if(mn1[l]<=target && target<=mx1[l]) return findZero(l,acc,cons);
        acc += sm[l]; cons += sz[l];
    }
    acc += val[t]; cons++;
    if(acc==0) return true;
    int r=rc[t];
    if(r){
        long long target=-acc;
        if(mn1[r]<=target && target<=mx1[r]) return findZero(r,acc,cons);
    }
    return false;
}
static int charAt(int t,int pos){
    while(t){
        int l=lc[t];
        if(pos<getSz(l)) t=l;
        else if(pos==getSz(l)) return val[t];
        else { pos-=getSz(l)+1; t=rc[t]; }
    }
    return 0;
}
static int root=0;
static bool matchOpen(int p,int &closePos){
    int A,B;
    split(root,p,A,B);
    int cons=0;
    bool ok=findZero(B,0,cons);
    root=mergeTreap(A,B);
    if(!ok) return false;
    closePos=p+cons-1;
    return true;
}
static void inorder(int t,string &out){
    if(!t) return;
    inorder(lc[t],out);
    out.push_back(val[t]==1?'(':')');
    inorder(rc[t],out);
}

int main(int argc,char**argv){
    ios::sync_with_stdio(false); cin.tie(nullptr);
    if(argc<3){ cout<<"POINTS 0\n"; return 0; }
    ifstream fin(argv[1]);
    long long n; string s1,s2;
    if(!(fin>>n>>s1>>s2)){ cout<<"POINTS 0\n"; return 0; }
    if(n<1 || (long long)s1.size()!=2*n || (long long)s2.size()!=2*n){ cout<<"POINTS 0\n"; return 0; }
    ifstream fout(argv[2]);
    long long Q;
    if(!(fout>>Q) || Q<0 || Q>3*n){ cout<<"POINTS 0\n"; return 0; }
    // Build treap
    for(char c: s1) root=mergeTreap(root,newNode(c=='('?1:-1));
    int cnt5=0,cnt6=0;
    for(long long qi=0; qi<Q; qi++){
        long long op; long long x;
        if(!(fout>>op>>x)){ cout<<"POINTS 0\n"; return 0; }
        int len=getSz(root);
        if(op==5){
            if(cnt5>=2 || x<0 || x>len){ cout<<"POINTS 0\n"; return 0; }
            cnt5++;
            int A,B; split(root,(int)x,A,B);
            int p=newNode(1), q=newNode(-1);
            root=mergeTreap(mergeTreap(A,p),mergeTreap(q,B));
            continue;
        }
        if(op==6){
            if(cnt6>=2 || x<0 || x+1>=len){ cout<<"POINTS 0\n"; return 0; }
            if(charAt(root,(int)x)!=1 || charAt(root,(int)x+1)!=-1){ cout<<"POINTS 0\n"; return 0; }
            cnt6++;
            int A,B,mid; split(root,(int)x,A,B); split(B,2,mid,B);
            root=mergeTreap(A,B);
            continue;
        }
        if(op<1 || op>4 || x<0 || x>=len){ cout<<"POINTS 0\n"; return 0; }
        int xx=(int)x;
        vector<pair<int,int>> pieces;
        int endPos=-1;
        if(op==1){
            if(xx+2>=len || charAt(root,xx)!=1 || charAt(root,xx+1)!=1 || charAt(root,xx+2)!=1){ cout<<"POINTS 0\n"; return 0; }
            int c0,c1,c2;
            if(!matchOpen(xx,c0)||!matchOpen(xx+1,c1)||!matchOpen(xx+2,c2)){ cout<<"POINTS 0\n"; return 0; }
            if(!(c2<c1 && c1<c0)){ cout<<"POINTS 0\n"; return 0; }
            if(charAt(root,c2)!=-1||charAt(root,c1)!=-1||charAt(root,c0)!=-1){ cout<<"POINTS 0\n"; return 0; }
            int A0=xx+3,B0=c2,C0=c1;
            pieces={{xx,xx+2},{A0,c2},{c2,c2+1},{c2+1,c1},{c1,c1+1},{xx+2,xx+3},{c1+1,c0},{c0,c0+1}};
            endPos=c0+1;
        } else if(op==2){
            if(xx+1>=len || charAt(root,xx)!=1 || charAt(root,xx+1)!=1){ cout<<"POINTS 0\n"; return 0; }
            int c0,c1;
            if(!matchOpen(xx,c0)||!matchOpen(xx+1,c1)){ cout<<"POINTS 0\n"; return 0; }
            if(!(c1<c0)){ cout<<"POINTS 0\n"; return 0; }
            int o2=c1+1;
            if(o2>=len || charAt(root,o2)!=1){ cout<<"POINTS 0\n"; return 0; }
            int c2;
            if(!matchOpen(o2,c2)){ cout<<"POINTS 0\n"; return 0; }
            if(!(c2<c0)){ cout<<"POINTS 0\n"; return 0; }
            if(charAt(root,c1)!=-1||charAt(root,c2)!=-1||charAt(root,c0)!=-1){ cout<<"POINTS 0\n"; return 0; }
            pieces={{xx,xx+2},{xx+2,c1},{c1,c1+1},{o2+1,c2},{c2,c2+1},{o2,o2+1},{c2+1,c0},{c0,c0+1}};
            endPos=c0+1;
        } else if(op==3){
            if(charAt(root,xx)!=1){ cout<<"POINTS 0\n"; return 0; }
            int c0; if(!matchOpen(xx,c0)){ cout<<"POINTS 0\n"; return 0; }
            int o1=c0+1,o2=c0+2;
            if(o2>=len || charAt(root,o1)!=1 || charAt(root,o2)!=1){ cout<<"POINTS 0\n"; return 0; }
            int c1,c2;
            if(!matchOpen(o1,c1)||!matchOpen(o2,c2)){ cout<<"POINTS 0\n"; return 0; }
            if(!(c2<c1)){ cout<<"POINTS 0\n"; return 0; }
            if(charAt(root,c0)!=-1||charAt(root,c2)!=-1||charAt(root,c1)!=-1){ cout<<"POINTS 0\n"; return 0; }
            pieces={{xx,xx+1},{o1,o1+1},{xx+1,c0},{c0,c0+1},{o2+1,c2},{c2,c2+1},{o2,o2+1},{c2+1,c1},{c1,c1+1}};
            endPos=c1+1;
        } else {
            if(charAt(root,xx)!=1){ cout<<"POINTS 0\n"; return 0; }
            int c0; if(!matchOpen(xx,c0)){ cout<<"POINTS 0\n"; return 0; }
            int o1=c0+1;
            if(o1>=len || charAt(root,o1)!=1){ cout<<"POINTS 0\n"; return 0; }
            int c1; if(!matchOpen(o1,c1)){ cout<<"POINTS 0\n"; return 0; }
            int o2=c1+1;
            if(o2>=len || charAt(root,o2)!=1){ cout<<"POINTS 0\n"; return 0; }
            int c2; if(!matchOpen(o2,c2)){ cout<<"POINTS 0\n"; return 0; }
            if(charAt(root,c0)!=-1||charAt(root,c1)!=-1||charAt(root,c2)!=-1){ cout<<"POINTS 0\n"; return 0; }
            pieces={{xx,xx+1},{o1,o1+1},{xx+1,c0},{c0,c0+1},{o1+1,c1},{c1,c1+1},{o2,o2+1},{o2+1,c2},{c2,c2+1}};
            endPos=c2+1;
        }
        // validate partition
        vector<pair<int,int>> sp;
        for(auto &pp: pieces) if(pp.second>pp.first){
            if(pp.first<xx || pp.second>endPos){ cout<<"POINTS 0\n"; return 0; }
            sp.push_back(pp);
        }
        sort(sp.begin(),sp.end());
        int pos=xx;
        for(auto &pp: sp){
            if(pp.first!=pos){ cout<<"POINTS 0\n"; return 0; }
            pos=pp.second;
        }
        if(pos!=endPos){ cout<<"POINTS 0\n"; return 0; }
        // split out mid
        int Aroot,rest,mid,Broot;
        split(root,xx,Aroot,rest);
        split(rest,endPos-xx,mid,Broot);
        vector<int> chunk(sp.size());
        int cur=mid;
        for(size_t i=0;i<sp.size();i++){
            int l=sp[i].second-sp[i].first;
            int c; split(cur,l,chunk[i],c); cur=c;
        }
        // cur should be zero
        root=Aroot;
        for(auto &pp: pieces){
            if(pp.second==pp.first) continue;
            int idx=-1;
            for(size_t i=0;i<sp.size();i++) if(sp[i].first==pp.first && sp[i].second==pp.second){ idx=(int)i; break; }
            if(idx<0){ cout<<"POINTS 0\n"; return 0; }
            root=mergeTreap(root,chunk[idx]);
        }
        root=mergeTreap(root,Broot);
    }
    // no extra tokens
    string extra; if(fout>>extra){ cout<<"POINTS 0\n"; return 0; }
    string result; result.reserve(2*n+2);
    inorder(root,result);
    if(result!=s2){ cout<<"POINTS 0\n"; return 0; }
    long double Qd=(long double)Q;
    long double P;
    if(Q==0){
        P=100.0L;
    } else {
        long double Plow=60.0L*max((long double)0.0L, (3.0L*(long double)n - Qd)/(1.1L*(long double)n));
        if(Plow<=60.0L) P=max((long double)0.0L,Plow);
        else {
            long double a=1.9L*(long double)n;
            P=min((long double)100.0L,60.0L+logl(a/Qd));
        }
    }
    if(!isfinite((double)P)) P=0;
    P=max((long double)0.0L,min((long double)100.0L,P));
    cout<<setprecision(12)<<"POINTS "<<(double)P<<"\n";
    return 0;
}
