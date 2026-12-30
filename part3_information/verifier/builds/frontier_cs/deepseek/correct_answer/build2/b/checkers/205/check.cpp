#include <bits/stdc++.h>
using namespace std;

static string slurp(const char*path,bool&trunc){
    trunc=false; FILE*f=fopen(path,"rb"); if(!f)return{}; const size_t CAP=64ull<<20; string s; s.reserve(1<<20); char b[1<<16]; size_t tot=0;
    while(tot<CAP){ size_t w=min(sizeof(b),CAP-tot); size_t n=fread(b,1,w,f); if(!n)break; s.append(b,n); tot+=n; }
    if(tot==CAP){char c; if(fread(&c,1,1,f)==1)trunc=true;} fclose(f); return s;
}
struct Tok{const string&s;size_t i=0;Tok(const string&x):s(x){} bool next(string&o){while(i<s.size()&&isspace((unsigned char)s[i]))++i; if(i>=s.size())return false; size_t j=i; while(j<s.size()&&!isspace((unsigned char)s[j]))++j; o.assign(s,i,j-i); i=j; return true;}};
static bool pi(const string&t,long long&v){if(t.empty())return false; errno=0; char*e=nullptr; long long x=strtoll(t.c_str(),&e,10); if(errno||e!=t.c_str()+t.size())return false; v=x; return true;}

struct Node {
    char c; int val, sz, sum, mn, mx; uint32_t pri; Node *l, *r;
};
static const int INFV = 1000000000;
static inline int SZ(Node*t){ return t?t->sz:0; }
static inline int SUM(Node*t){ return t?t->sum:0; }
static inline void pull(Node*t){
    if(!t) return;
    t->sz = 1 + SZ(t->l) + SZ(t->r);
    t->sum = t->val + SUM(t->l) + SUM(t->r);
    int mid = SUM(t->l) + t->val;
    int mn = mid, mx = mid;
    if(t->l){ mn=min(mn,t->l->mn); mx=max(mx,t->l->mx); }
    if(t->r){ mn=min(mn,mid+t->r->mn); mx=max(mx,mid+t->r->mx); }
    t->mn=mn; t->mx=mx;
}
static Node* mergeT(Node*a,Node*b){
    if(!a) return b; if(!b) return a;
    if(a->pri < b->pri){ // max-heap on pri: larger root? use < to make a root if pri larger? 
        a->r=mergeT(a->r,b); pull(a); return a;
    } else { b->l=mergeT(a,b->l); pull(b); return b; }
}
static void splitT(Node*t,int k,Node*&a,Node*&b){ // first k
    if(!t){ a=b=nullptr; return; }
    int lsz=SZ(t->l);
    if(k<=lsz){ splitT(t->l,k,a,t->l); b=t; pull(b); }
    else { splitT(t->r,k-lsz-1,t->r,b); a=t; pull(a); }
}
static char kthT(Node*t,int k){ // 0-indexed
    while(t){ int lsz=SZ(t->l); if(k<lsz)t=t->l; else if(k==lsz)return t->c; else {k-=lsz+1;t=t->r;} }
    return 0;
}
static int findFirstPrefix(Node*t,int before,int target){
    if(!t) return -1;
    if(t->l){
        int rel=target-before;
        if(t->l->mn<=rel && rel<=t->l->mx) return findFirstPrefix(t->l,before,target);
        before += t->l->sum;
    }
    before += t->val;
    if(before==target) return SZ(t->l)+1;
    if(t->r){
        int rr=findFirstPrefix(t->r,before,target);
        if(rr>=0) return SZ(t->l)+1+rr;
    }
    return -1;
}

struct Treap {
    vector<Node> pool;
    Node* root=nullptr;
    uint32_t seed=2463534242u;
    Treap(size_t reserveN){ pool.reserve(reserveN); }
    uint32_t rng(){ seed^=seed<<13; seed^=seed>>17; seed^=seed<<5; return seed; }
    Node* nn(char c){
        Node x; x.c=c; x.val=(c=='('?1:-1); x.sz=1; x.sum=x.val; x.mn=x.mx=x.val; x.pri=rng(); x.l=x.r=nullptr;
        pool.push_back(x); return &pool.back();
    }
    int size(){ return SZ(root); }
    char at(int i){ return kthT(root,i); }
    int matchOpen(int idx){
        // idx must index an opening parenthesis
        Node *A,*B; splitT(root,idx+1,A,B);
        int cnt=findFirstPrefix(B,0,-1);
        root=mergeT(A,B);
        if(cnt<=0) return -1;
        return idx+cnt;
    }
    void insertAt(int idx,char c){
        Node *A,*B; splitT(root,idx,A,B);
        Node* nd=nn(c);
        root=mergeT(mergeT(A,nd),B);
    }
    void eraseAt(int idx){
        Node *A,*B; splitT(root,idx,A,B);
        Node *B1,*B2; splitT(B,1,B1,B2);
        root=mergeT(A,B2);
    }
    string str(){
        string out; out.reserve(size());
        collect(root,out); return out;
    }
    void collect(Node*t,string&o){ if(!t)return; collect(t->l,o); o.push_back(t->c); collect(t->r,o); }
};

int main(int argc,char**argv){
    if(argc<3){ printf("POINTS 0\n"); return 0; }
    ifstream in(argv[1]);
    long long n; string s1,s2;
    if(!(in>>n)||n<0){ printf("POINTS 0\n"); return 0; }
    if(!(in>>s1)||!(in>>s2)){ printf("POINTS 0\n"); return 0; }
    if((long long)s1.size()!=2*n || (long long)s2.size()!=2*n){ printf("POINTS 0\n"); return 0; }

    bool trunc=false; string data=slurp(argv[2],trunc);
    if(trunc){ printf("POINTS 0\n"); return 0; }
    Tok tk(data); string t; long long Q;
    if(!tk.next(t)||!pi(t,Q)||Q<0||Q>3*n){ printf("POINTS 0\n"); return 0; }

    size_t reserveN=(size_t)(2*n + 2*(3*n) + 16);
    Treap tr(reserveN);
    for(char c: s1) tr.root=mergeT(tr.root,tr.nn(c));

    int used5=0, used6=0;
    for(long long qi=0; qi<Q; ++qi){
        long long op,x;
        if(!tk.next(t)||!pi(t,op)){ printf("POINTS 0\n"); return 0; }
        if(!tk.next(t)||!pi(t,x)){ printf("POINTS 0\n"); return 0; }
        int len=tr.size();
        if(op<1||op>6){ printf("POINTS 0\n"); return 0; }
        if(op==5){
            if(x<0||x>len||++used5>2){ printf("POINTS 0\n"); return 0; }
            tr.insertAt((int)x,'(');
            tr.insertAt((int)x+1,')');
            continue;
        }
        if(op==6){
            if(x<0||x+1>=len||++used6>2){ printf("POINTS 0\n"); return 0; }
            if(tr.at((int)x)!='(' || tr.at((int)x+1)!=')'){ printf("POINTS 0\n"); return 0; }
            tr.eraseAt((int)x+1);
            tr.eraseAt((int)x);
            continue;
        }
        if(x<0||x>=len||tr.at((int)x)!='('){ printf("POINTS 0\n"); return 0; }
        int y=tr.matchOpen((int)x);
        if(y<0){ printf("POINTS 0\n"); return 0; }
        if(op==1){
            if(x+1>=y || tr.at((int)x+1)!='('){ printf("POINTS 0\n"); return 0; }
            int e1=tr.matchOpen((int)x+1);
            if(e1<0 || e1>=y || e1 < (int)x+3){ printf("POINTS 0\n"); return 0; }
            tr.insertAt(e1+1,'(');
            tr.eraseAt((int)x);
        } else if(op==2){
            if(x+1>=y || tr.at((int)x+1)!='('){ printf("POINTS 0\n"); return 0; }
            int e1=tr.matchOpen((int)x+1);
            if(e1<0 || e1+1>=y || tr.at(e1+1)!='('){ printf("POINTS 0\n"); return 0; }
            int e2=tr.matchOpen(e1+1);
            if(e2<0 || e2>=y){ printf("POINTS 0\n"); return 0; }
            tr.insertAt(e2+1,'(');
            tr.eraseAt(e1+1);
        } else if(op==3){
            int x2=y+1;
            if(x2>=len || tr.at(x2)!='('){ printf("POINTS 0\n"); return 0; }
            int y2=tr.matchOpen(x2);
            if(y2<0 || x2+1>=y2 || tr.at(x2+1)!='('){ printf("POINTS 0\n"); return 0; }
            int e2=tr.matchOpen(x2+1);
            if(e2<0 || e2>=y2){ printf("POINTS 0\n"); return 0; }
            tr.insertAt(e2+1,'(');
            tr.eraseAt(x2+1);
            tr.eraseAt(x2);
            tr.insertAt((int)x,'(');
        } else { // op4
            int y1=(int)y;
            if(y1+1>=len || tr.at(y1+1)!='('){ printf("POINTS 0\n"); return 0; }
            int y2=tr.matchOpen(y1+1);
            if(y2<0 || y2+1>=len || tr.at(y2+1)!='('){ printf("POINTS 0\n"); return 0; }
            int y3=tr.matchOpen(y2+1);
            if(y3<0){ printf("POINTS 0\n"); return 0; }
            tr.insertAt(y2+2,'(');
            tr.eraseAt(y2+1);
            tr.eraseAt(y1+1);
            tr.insertAt((int)x,'(');
        }
    }
    if(tk.next(t)){ printf("POINTS 0\n"); return 0; }
    string res=tr.str();
    if(res!=s2){ printf("POINTS 0\n"); return 0; }

    long double P;
    if(Q==0) P=100.0L;
    else {
        long double low=60.0L*max((long double)0.0,((long double)3*n-(long double)Q)/(1.1L*(long double)n));
        if(low<=60.0L) P=max((long double)0.0,low);
        else {
            long double r=1.9L*(long double)n/(long double)Q;
            P=min((long double)100.0,60.0L+logl(r));
        }
    }
    P=min((long double)100.0,max((long double)0.0,P));
    printf("POINTS %.12Lf\n",P);
    return 0;
}
