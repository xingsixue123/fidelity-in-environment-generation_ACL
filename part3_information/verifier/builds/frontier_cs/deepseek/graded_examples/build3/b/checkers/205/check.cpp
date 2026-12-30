#include <bits/stdc++.h>
using namespace std;

struct Node {
    Node *l=nullptr,*r=nullptr,*par=nullptr,*ch=nullptr;
    uint32_t pri;
    int cnt=1;
    long long ownSize=2, sz=2;
};
static uint32_t rngState=712367821u;
static uint32_t nextRand(){ rngState^=rngState<<13; rngState^=rngState>>17; rngState^=rngState<<5; return rngState; }

static inline int cnt(Node* x){ return x?x->cnt:0; }
static inline long long sz(Node* x){ return x?x->sz:0; }
static void pull(Node* x){
    if(!x) return;
    x->ownSize = 2 + sz(x->ch);
    if(x->ch) x->ch->par=nullptr;
    x->cnt = 1 + cnt(x->l) + cnt(x->r);
    x->sz = x->ownSize + sz(x->l) + sz(x->r);
    if(x->l) x->l->par=x;
    if(x->r) x->r->par=x;
}
static void pull_up(Node* x){ while(x){ pull(x); x=x->par; } }

static Node* mergeTreap(Node* a, Node* b){
    if(!a){ if(b) b->par=nullptr; return b; }
    if(!b){ if(a) a->par=nullptr; return a; }
    if(a->pri < b->pri){
        a->r = mergeTreap(a->r,b);
        pull(a);
        a->par=nullptr;
        return a;
    } else {
        b->l = mergeTreap(a,b->l);
        pull(b);
        b->par=nullptr;
        return b;
    }
}
static void splitCnt(Node* t,int k,Node*& a,Node*& b){
    if(!t){ a=b=nullptr; return; }
    if(cnt(t->l) >= k){
        splitCnt(t->l,k,a,t->l);
        if(t->l) t->l->par=t;
        b=t;
    } else {
        splitCnt(t->r,k-cnt(t->l)-1,t->r,b);
        if(t->r) t->r->par=t;
        a=t;
    }
    if(a) a->par=nullptr;
    if(b) b->par=nullptr;
    pull(a); pull(b);
}
static Node* newNode(){
    Node* x=new Node();
    x->pri=nextRand();
    x->ownSize=2; x->sz=2; x->cnt=1;
    return x;
}
static Node* makePair(Node* children){
    Node* x=newNode();
    x->ch=children;
    if(children) children->par=nullptr;
    pull(x);
    return x;
}
// build a forest from a vector of nodes (already roots)
static Node* buildForest(const vector<Node*>& v){
    Node* root=nullptr;
    for(Node* x: v){ x->l=x->r=x->par=nullptr; root=mergeTreap(root,x); }
    return root;
}

static int rankOf(Node* x){
    int r=cnt(x->l);
    while(x->par){
        Node* p=x->par;
        if(x==p->r) r += cnt(p->l)+1;
        x=p;
    }
    return r;
}

struct Loc { Node* node=nullptr; Node* owner=nullptr; int rank=0; };
// find the node whose opening character is exactly at position x, starting in forest rooted at F (owner = node whose ch is F, or null)
static bool findStartRec(Node* F, Node* owner, long long x, Loc& loc){
    if(!F) return false;
    Node* cur=F;
    long long basePos=0;
    while(cur){
        long long leftSz = sz(cur->l);
        long long start = basePos + leftSz;
        if(x < start){
            cur=cur->l;
            continue;
        }
        if(x == start){
            loc.node=cur; loc.owner=owner;
            loc.rank=rankOf(cur);
            return true;
        }
        if(x < start + cur->ownSize){
            long long off = x - start;
            long long chSz = sz(cur->ch);
            if(off>=1 && off<=chSz){
                return findStartRec(cur->ch, cur, off-1, loc);
            }
            return false; // closing parenthesis position
        }
        basePos = start + cur->ownSize;
        cur=cur->r;
    }
    return false;
}
static bool findStart(Node* top, long long x, Loc& loc){
    return findStartRec(top,nullptr,x,loc);
}

// insert a leaf pair at character position x (0..sz(F)) into forest F (actual root variable)
static bool insertAtRec(Node*& F, long long x, Node* leaf){
    if(!F){
        if(x==0){ F=leaf; leaf->l=leaf->r=leaf->par=nullptr; pull(leaf); return true; }
        return false;
    }
    if(x<0 || x>sz(F)) return false;
    Node* cur=F;
    long long basePos=0;
    while(cur){
        long long leftSz=sz(cur->l);
        long long start=basePos+leftSz;
        if(x < start){ cur=cur->l; continue; }
        if(x == start){
            int r=rankOf(cur);
            Node *a,*b; splitCnt(F,r,a,b);
            F=mergeTreap(mergeTreap(a,leaf),b);
            F->par=nullptr;
            return true;
        }
        if(x < start + cur->ownSize){
            long long off = x - start;
            long long chSz = sz(cur->ch);
            bool ok=false;
            if(off>=1 && off<=chSz+1){
                long long childPos = off-1;
                ok=insertAtRec(cur->ch, childPos, leaf);
                if(ok) pull_up(cur);
            }
            return ok;
        }
        basePos = start + cur->ownSize;
        cur=cur->r;
    }
    if(x==sz(F)){
        int r=cnt(F);
        Node *a,*b; splitCnt(F,r,a,b);
        F=mergeTreap(mergeTreap(a,leaf),b);
        F->par=nullptr;
        return true;
    }
    return false;
}

// remove the empty pair starting at position x
static bool removeAtRec(Node*& F, long long x){
    if(!F) return false;
    if(x<0 || x>=sz(F)) return false;
    Node* cur=F;
    long long basePos=0;
    while(cur){
        long long leftSz=sz(cur->l);
        long long start=basePos+leftSz;
        if(x < start){ cur=cur->l; continue; }
        if(x == start){
            if(cur->ch) return false; // not an empty pair
            int r=rankOf(cur);
            Node *a,*b,*mid,*c;
            splitCnt(F,r,a,b);
            splitCnt(b,1,mid,c);
            F=mergeTreap(a,c);
            if(F) F->par=nullptr;
            return true;
        }
        if(x < start + cur->ownSize){
            long long off=x-start;
            long long chSz=sz(cur->ch);
            if(off>=1 && off<=chSz){
                bool ok=removeAtRec(cur->ch, off-1);
                if(ok) pull_up(cur);
                return ok;
            }
            return false;
        }
        basePos=start+cur->ownSize;
        cur=cur->r;
    }
    return false;
}

// Replace range [rank, rank+del) in F by nodes in order. F is actual root.
static Node* replaceRange(Node* F,int rank,int del,const vector<Node*>& ins){
    Node *a,*b,*mid,*c;
    splitCnt(F,rank,a,b);
    splitCnt(b,del,mid,c);
    Node* nf=a;
    for(Node* x: ins){ x->l=x->r=x->par=nullptr; nf=mergeTreap(nf,x); }
    nf=mergeTreap(nf,c);
    if(nf) nf->par=nullptr;
    return nf;
}

// operations; return false if pattern does not match
static bool applyOp1(Node*& F, Loc& loc){
    Node* G=loc.node;
    if(!G || !G->ch) return false;
    Node *X,*C;
    splitCnt(G->ch,1,X,C);
    if(!X || !X->ch) return false; // X must be non-leaf
    G->ch=nullptr;
    Node* nC=makePair(C);
    F=replaceRange(F,loc.rank,1,{X,nC});
    return true;
}
static bool applyOp2(Node*& F, Loc& loc){
    Node* G=loc.node;
    if(!G || cnt(G->ch)<2) return false;
    Node *N1,*tmp,*N2,*C;
    splitCnt(G->ch,1,N1,tmp);
    splitCnt(tmp,1,N2,C);
    G->ch=nullptr;
    Node* n1=makePair(mergeTreap(N1,N2->ch));
    N2->ch=nullptr;
    Node* n2=makePair(C);
    F=replaceRange(F,loc.rank,1,{n1,n2});
    return true;
}
static bool applyOp3(Node*& F, Loc& loc){
    int r=loc.rank;
    if(cnt(F) < r+2) return false;
    Node *pre,*rest,*N1,*G,*suf;
    splitCnt(F,r,pre,rest);
    splitCnt(rest,1,N1,rest);
    splitCnt(rest,1,G,suf);
    if(!G || !G->ch) return false;
    Node *N2,*C;
    splitCnt(G->ch,1,N2,C);
    Node* n1=makePair(mergeTreap(N1,N2->ch));
    N2->ch=nullptr;
    Node* n2=makePair(C);
    Node* mid=mergeTreap(n1,n2);
    F=mergeTreap(pre,mergeTreap(mid,suf));
    if(F) F->par=nullptr;
    return true;
}
static bool applyOp4(Node*& F, Loc& loc){
    int r=loc.rank;
    if(cnt(F) < r+3) return false;
    Node *pre,*rest,*N1,*N2,*N3,*suf;
    splitCnt(F,r,pre,rest);
    splitCnt(rest,1,N1,rest);
    splitCnt(rest,1,N2,rest);
    splitCnt(rest,1,N3,suf);
    Node* n1=makePair(mergeTreap(N1,N2->ch));
    N2->ch=nullptr;
    Node* n2=makePair(N3->ch);
    N3->ch=nullptr;
    Node* mid=mergeTreap(n1,n2);
    F=mergeTreap(pre,mergeTreap(mid,suf));
    if(F) F->par=nullptr;
    return true;
}

static bool applyOp(Node*& top,int op,long long pos){
    if(op==5){
        Node* leaf=newNode();
        return insertAtRec(top,pos,leaf);
    }
    if(op==6){
        return removeAtRec(top,pos);
    }
    Loc loc;
    if(!findStart(top,pos,loc)) return false;
    if(op==1){
        // find owner root reference
        Node* owner=loc.owner;
        if(owner==nullptr){ return applyOp1(top,loc); }
        else { bool ok=applyOp1(owner->ch,loc); if(ok) pull_up(owner); return ok; }
    } else if(op==2){
        Node* owner=loc.owner;
        if(owner==nullptr){ return applyOp2(top,loc); }
        else { bool ok=applyOp2(owner->ch,loc); if(ok) pull_up(owner); return ok; }
    } else if(op==3){
        // careful: loc.rank is rank within its forest; locate by node again inside proper forest
        Node* owner=loc.owner;
        Node*& F = owner? owner->ch : top;
        // need rank relative to F; rankOf(loc.node) should be correct
        Loc l2=loc; l2.rank=rankOf(loc.node);
        bool ok=applyOp3(F,l2);
        if(ok && owner) pull_up(owner);
        return ok;
    } else if(op==4){
        Node* owner=loc.owner;
        Node*& F = owner? owner->ch : top;
        Loc l2=loc; l2.rank=rankOf(loc.node);
        bool ok=applyOp4(F,l2);
        if(ok && owner) pull_up(owner);
        return ok;
    }
    return false;
}

static string serialize(Node* root){
    string out; out.reserve(2*100005);
    struct Task{ Node* n; int phase; };
    vector<Task> st; st.reserve(256);
    if(root) st.push_back({root,0});
    while(!st.empty()){
        Task t=st.back(); st.pop_back();
        Node* cur=t.n;
        if(!cur) continue;
        if(t.phase==0){
            st.push_back({cur,1});
            if(cur->l) st.push_back({cur->l,0});
        } else if(t.phase==1){
            out.push_back('(');
            st.push_back({cur,2});
            if(cur->ch) st.push_back({cur->ch,0});
        } else {
            out.push_back(')');
            if(cur->r) st.push_back({cur->r,0});
        }
    }
    return out;
}

static Node* parseSequence(const string& s){
    vector<Node*> st;
    vector<vector<Node*>> lists;
    lists.push_back({});
    for(char c: s){
        if(c=='('){
            Node* nd=newNode();
            st.push_back(nd);
            lists.push_back({});
        } else {
            if(st.empty()) return nullptr;
            Node* nd=st.back(); st.pop_back();
            Node* ch=buildForest(lists.back()); lists.pop_back();
            nd->ch=ch; if(ch) ch->par=nullptr;
            pull(nd);
            lists.back().push_back(nd);
        }
    }
    if(!st.empty()) return nullptr;
    return buildForest(lists[0]);
}

int main(int argc,char**argv){
    if(argc<4){ printf("POINTS 0\n"); return 0; }
    ios::sync_with_stdio(false); cin.tie(nullptr);
    ifstream fin(argv[1]);
    long long n; string s1,s2;
    if(!(fin>>n)) { printf("POINTS 0\n"); return 0; }
    if(!(fin>>s1>>s2)) { printf("POINTS 0\n"); return 0; }
    if(n<1 || (long long)s1.size()!=2*n || (long long)s2.size()!=2*n){ printf("POINTS 0\n"); return 0; }
    // validate input strings quickly
    {
        long long bal=0; bool ok=true;
        for(char c:s1){ bal += (c=='('?1:-1); if(bal<0) ok=false; }
        if(bal!=0) ok=false;
        bal=0; for(char c:s2){ bal += (c=='('?1:-1); if(bal<0) ok=false; }
        if(bal!=0) ok=false;
        if(!ok){ printf("POINTS 0\n"); return 0; }
    }
    Node* top=parseSequence(s1);
    if(!top && !s1.empty()){ printf("POINTS 0\n"); return 0; }
    ifstream fout(argv[2]);
    if(!fout){ printf("POINTS 0\n"); return 0; }
    long long Q;
    if(!(fout>>Q)){ printf("POINTS 0\n"); return 0; }
    if(Q<0 || Q>3*n){ printf("POINTS 0\n"); return 0; }
    int used5=0,used6=0;
    bool ok=true;
    for(long long k=0;k<Q;k++){
        int op; long long x;
        if(!(fout>>op>>x)){ ok=false; break; }
        if(op<1||op>6){ ok=false; break; }
        if(op==5){ used5++; if(used5>2){ ok=false; break; } }
        if(op==6){ used6++; if(used6>2){ ok=false; break; } }
        if(x<0 || x>2*n+4){ ok=false; break; }
        if(!applyOp(top,op,x)){ ok=false; break; }
    }
    if(ok){
        string extra;
        if(fout>>extra) ok=false;
    }
    if(!ok){ printf("POINTS 0\n"); return 0; }
    string got=serialize(top);
    if(got!=s2){ printf("POINTS 0\n"); return 0; }
    double P;
    if(Q==0){
        P=100.0;
    } else {
        double Plow = 60.0 * max(0.0, (3.0*(double)n - (double)Q) / (1.1*(double)n));
        if(Plow<=60.0) P=Plow;
        else {
            double a=1.9*(double)n;
            double r=a/(double)Q;
            P=min(100.0, 60.0 + log(r));
        }
    }
    if(P<0) P=0; if(P>100) P=100;
    printf("POINTS %.10f\n",P);
    return 0;
}
