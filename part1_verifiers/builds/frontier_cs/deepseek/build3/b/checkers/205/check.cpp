#include <bits/stdc++.h>
using namespace std;
static const int INF = 1e9;
struct Node{
    char c; int pri, sz, sum, mn1;
    Node *l,*r;
};
static int sz(Node*t){return t?t->sz:0;}
static int sumv(Node*t){return t?t->sum:0;}
static int mnv(Node*t){return t?t->mn1:INF;}
static int val(char c){return c=='('?1:-1;}
static int rng_state=712367821;
static int rnd(){ rng_state = rng_state*1103515245 + 12345; return rng_state & 0x7fffffff; }
static Node* newNode(char c){
    Node* t=new Node();
    t->c=c; t->pri=rnd(); t->sz=1; t->sum=val(c); t->mn1=val(c); t->l=t->r=nullptr;
    return t;
}
static void pull(Node*t){
    if(!t) return;
    t->sz=1+sz(t->l)+sz(t->r);
    t->sum=val(t->c)+sumv(t->l)+sumv(t->r);
    int best=INF;
    if(t->l) best=min(best,t->l->mn1);
    best=min(best,sumv(t->l)+val(t->c));
    if(t->r) best=min(best,sumv(t->l)+val(t->c)+t->r->mn1);
    t->mn1=best;
}
static void split(Node*t,int k,Node*&a,Node*&b){
    if(!t){a=b=nullptr;return;}
    int ls=sz(t->l);
    if(k<=ls){
        split(t->l,k,a,t->l);
        pull(t);
        b=t;
    } else {
        split(t->r,k-ls-1,t->r,b);
        pull(t);
        a=t;
    }
}
static Node* merge(Node*a,Node*b){
    if(!a) return b;
    if(!b) return a;
    if(a->pri > b->pri){
        a->r=merge(a->r,b);
        pull(a);
        return a;
    } else {
        b->l=merge(a,b->l);
        pull(b);
        return b;
    }
}
static char charAt(Node*t,int idx){
    while(t){
        int ls=sz(t->l);
        if(idx<ls){t=t->l;}
        else if(idx==ls) return t->c;
        else {idx-=ls+1;t=t->r;}
    }
    return 0;
}
static int findFirstLE(Node*t,int acc,int target){
    if(!t) return -1;
    if(t->l && acc + t->l->mn1 <= target){
        return findFirstLE(t->l,acc,target);
    }
    acc += sumv(t->l);
    acc += val(t->c);
    if(acc <= target) return sz(t->l);
    if(t->r){
        int r=findFirstLE(t->r,acc,target);
        if(r!=-1) return sz(t->l)+1+r;
    }
    return -1;
}
static int matchPos(Node*&T,int p){
    int len=sz(T);
    if(p<0||p>=len) return -1;
    if(charAt(T,p)!='(') return -1;
    Node *L,*R;
    split(T,p+1,L,R);
    int idx=findFirstLE(R,0,-1);
    int res = (idx==-1? -1 : p+1+idx);
    T=merge(L,R);
    return res;
}
static vector<Node*> splitAll(Node*&T, vector<int> cuts){
    // cuts sorted strictly increasing, each is a segment start; first segment is [0,cuts[0]-1]
    sort(cuts.begin(),cuts.end());
    vector<Node*> segs;
    Node* cur=T; int prev=0;
    for(int cut: cuts){
        if(cut<prev) cut=prev;
        Node *a,*b;
        split(cur,cut-prev,a,b);
        segs.push_back(a);
        cur=b; prev=cut;
    }
    segs.push_back(cur);
    T=nullptr;
    return segs;
}
static Node* mergeList(const vector<Node*>& v){
    Node* res=nullptr;
    for(Node* x: v) res=merge(res,x);
    return res;
}
static bool isBalancedRange(Node*&T,int l,int r){
    if(l>r) return true;
    int len=sz(T);
    if(l<0||r>=len) return false;
    Node *A,*B,*M,*C;
    split(T,l,A,B);
    split(B,r-l+1,M,C);
    bool ok = (sumv(M)==0 && (!M || M->mn1>=0));
    T=merge(A,merge(M,C));
    return ok;
}
int main(int argc,char**argv){
    if(argc<3){ printf("POINTS 0\n"); return 0; }
    ifstream in(argv[1]);
    long long n;
    string s1,s2;
    if(!(in>>n)){ printf("POINTS 0\n"); return 0; }
    if(!(in>>s1)){ printf("POINTS 0\n"); return 0; }
    if(!(in>>s2)){ printf("POINTS 0\n"); return 0; }
    if(n<0 || (long long)s1.size()!=2*n || (long long)s2.size()!=2*n){ printf("POINTS 0\n"); return 0; }
    Node* T=nullptr;
    for(char c: s1) T=merge(T,newNode(c));
    ifstream out(argv[2]);
    long long Q;
    if(!(out>>Q) || Q<0 || Q>3*n){ printf("POINTS 0\n"); return 0; }
    int used5=0,used6=0;
    auto invalid=[](){ printf("POINTS 0\n"); exit(0); };
    for(long long qi=0; qi<Q; qi++){
        int op; long long x;
        if(!(out>>op>>x)) invalid();
        if(op<1||op>6) invalid();
        int len=sz(T);
        if(x<0) invalid();
        if(op==5){
            if(x>len) invalid();
            if(++used5>2) invalid();
            Node *L,*R; split(T,(int)x,L,R);
            Node *a=newNode('('), *b=newNode(')');
            T=merge(merge(merge(L,a),b),R);
            continue;
        }
        if(op==6){
            if(x+1>=len) invalid();
            if(++used6>2) invalid();
            Node *L,*Rest,*Mid,*R;
            split(T,(int)x,L,Rest);
            split(Rest,2,Mid,R);
            if(sz(Mid)!=2 || charAt(Mid,0)!='(' || charAt(Mid,1)!=')') invalid();
            T=merge(L,R);
            continue;
        }
        // operations 1-4 need x within current string
        if(x>=len) invalid();
        if(charAt(T,(int)x)!='(') invalid();
        if(op==1){
            int x1=(int)x+1, x2=(int)x+2;
            if(x2>=len) invalid();
            if(charAt(T,x1)!='(' || charAt(T,x2)!='(') invalid();
            int j1=matchPos(T,(int)x);
            int j2=matchPos(T,x1);
            int j3=matchPos(T,x2);
            if(j1<0||j2<0||j3<0) invalid();
            if(!(j2>x2 && j3<j2 && j2<j1)) invalid();
            int end=j1;
            Node *L,*Rest,*Mid,*R;
            split(T,(int)x,L,Rest);
            split(Rest,end-(int)x+1,Mid,R);
            vector<int> cuts={0,1,2,3,j3-(int)x, j3-(int)x+1, j2-(int)x, j2-(int)x+1, j1-(int)x, j1-(int)x+1, sz(Mid)};
            vector<Node*> segs=splitAll(Mid,cuts);
            // segments: 0 prefix(empty),1 x,2 x+1,3 x+2,4 A,5 j3,6 B,7 j2,8 C,9 j1,10 suffix
            vector<int> order={0,1,2,4,5,6,7,3,8,9,10};
            vector<Node*> nv; nv.reserve(order.size());
            for(int o:order) nv.push_back(segs[o]);
            Node* nm=mergeList(nv);
            T=merge(merge(L,nm),R);
        } else if(op==2){
            int x1=(int)x+1;
            if(x1>=len || charAt(T,x1)!='(') invalid();
            int jA=matchPos(T,x1); if(jA<0) invalid();
            int x2=jA+1;
            if(x2>=len || charAt(T,x2)!='(') invalid();
            int jB=matchPos(T,x2); if(jB<0) invalid();
            int j1=matchPos(T,(int)x); if(j1<0) invalid();
            if(!(jA<j1 && jB> x2 && jB<j1)) invalid();
            int end=j1;
            Node *L,*Rest,*Mid,*R;
            split(T,(int)x,L,Rest);
            split(Rest,end-(int)x+1,Mid,R);
            vector<int> cuts={0,1,2, jA-(int)x, x2-(int)x, x2-(int)x+1, jB-(int)x, jB-(int)x+1, j1-(int)x, j1-(int)x+1, sz(Mid)};
            // intended: prefix, x, x+1, A, jA, x2, B, jB, C, j1, suffix
            vector<Node*> segs=splitAll(Mid,cuts);
            vector<int> order={0,1,2,3,4,6,7,5,8,9,10};
            vector<Node*> nv; nv.reserve(order.size());
            for(int o:order) nv.push_back(segs[o]);
            Node* nm=mergeList(nv);
            T=merge(merge(L,nm),R);
        } else if(op==3){
            int j1=matchPos(T,(int)x); if(j1<0) invalid();
            long long qll=j1+1;
            if(qll+1>=len) invalid();
            int q=(int)qll;
            if(charAt(T,q)!='(' || charAt(T,q+1)!='(') invalid();
            int jB=matchPos(T,q+1); if(jB<0) invalid();
            int jQ=matchPos(T,q); if(jQ<0) invalid();
            if(!(jB<jQ && jB>q+1)) invalid();
            int end=jQ;
            Node *L,*Rest,*Mid,*R;
            split(T,(int)x,L,Rest);
            split(Rest,end-(int)x+1,Mid,R);
            vector<int> cuts={0,1, j1-(int)x, q-(int)x, q+1-(int)x, q+2-(int)x, jB-(int)x, jB-(int)x+1, jQ-(int)x, jQ-(int)x+1, sz(Mid)};
            // segments: prefix, x, A, j1, q, q+1, B, jB, C, jQ, suffix
            vector<Node*> segs=splitAll(Mid,cuts);
            vector<int> order={0,1,5,2,3,6,7,4,8,9,10};
            vector<Node*> nv; nv.reserve(order.size());
            for(int o:order) nv.push_back(segs[o]);
            Node* nm=mergeList(nv);
            T=merge(merge(L,nm),R);
        } else { // op4
            int j1=matchPos(T,(int)x); if(j1<0) invalid();
            int p2=j1+1, p3;
            if(p2>=len || charAt(T,p2)!='(') invalid();
            int j2=matchPos(T,p2); if(j2<0) invalid();
            p3=j2+1;
            if(p3>=len || charAt(T,p3)!='(') invalid();
            int j3=matchPos(T,p3); if(j3<0) invalid();
            if(!(j2>p2 && j3>p3 && j1<j2 && j2<j3)) invalid();
            int end=j3;
            Node *L,*Rest,*Mid,*R;
            split(T,(int)x,L,Rest);
            split(Rest,end-(int)x+1,Mid,R);
            vector<int> cuts={0,1, j1-(int)x, p2-(int)x, p2-(int)x+1, j2-(int)x, p3-(int)x, p3-(int)x+1, j3-(int)x, j3-(int)x+1, sz(Mid)};
            // segments: prefix, x, A, j1, p2, B, j2, p3, C, j3, suffix
            vector<Node*> segs=splitAll(Mid,cuts);
            vector<int> order={0,1,4,2,3,5,6,7,8,9,10};
            vector<Node*> nv; nv.reserve(order.size());
            for(int o:order) nv.push_back(segs[o]);
            Node* nm=mergeList(nv);
            T=merge(merge(L,nm),R);
        }
    }
    string extra;
    if(out>>extra) invalid();
    string got; got.reserve(sz(T));
    {
        vector<Node*> st; Node* cur=T;
        while(cur||!st.empty()){
            while(cur){st.push_back(cur);cur=cur->l;}
            cur=st.back();st.pop_back();
            got.push_back(cur->c);
            cur=cur->r;
        }
    }
    if(got!=s2) invalid();
    double P;
    if(Q==0){
        P=100.0;
    } else {
        double Plow = 60.0 * max(0.0, (3.0*(double)n - (double)Q)/(1.1*(double)n));
        if(Plow<=60.0){
            P=Plow;
        } else {
            double r=(1.9*(double)n)/(double)Q;
            P=60.0+log(r);
            if(P>100.0)P=100.0;
        }
    }
    if(P<0)P=0;
    if(P>100)P=100;
    printf("POINTS %.12f\n",P);
    return 0;
}
