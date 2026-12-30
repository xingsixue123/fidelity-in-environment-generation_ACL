#include "common.hpp"
// Implicit randomized treap with prefix-minimum augmentation. Each operation
// moves six existing delimiter nodes, so memory stays O(n), not O(Q*n).
struct Node { int l=0,r=0,size=1,sum=0,mn=0,val=0; uint64_t priority=0; };
class Sequence {
    vector<Node> t;
    uint64_t state;
    int size(int x) const { return x?t[x].size:0; }
    int sum(int x) const { return x?t[x].sum:0; }
    int mn(int x) const { return x?t[x].mn:0; }
    void pull(int x) {
        auto& a=t[x]; a.size=1+size(a.l)+size(a.r);
        a.sum=sum(a.l)+a.val+sum(a.r);
        a.mn=min({0,mn(a.l),sum(a.l)+a.val+mn(a.r)});
    }
    uint64_t random() {
        uint64_t z=(state+=0x9e3779b97f4a7c15ULL);
        z=(z^(z>>30))*0xbf58476d1ce4e5b9ULL;
        z=(z^(z>>27))*0x94d049bb133111ebULL; return z^(z>>31);
    }
    // Find the first negative prefix in the suffix starting at skip.
    int negative(int x,int skip,int& balance,int depth=0) const {
        need(depth<256);
        if(!x || skip>=size(x)) return -1;
        if(skip==0 && balance+mn(x)>=0) { balance+=sum(x); return -1; }
        int l=size(t[x].l);
        if(skip<l) { int k=negative(t[x].l,skip,balance,depth+1); if(k>=0) return k; }
        if(skip<=l) { balance+=t[x].val; if(balance<0) return l; }
        int k=negative(t[x].r,max(0,skip-l-1),balance,depth+1);
        return k<0?-1:l+1+k;
    }
public:
    int root=0;
    explicit Sequence(const string& s):state(chrono::steady_clock::now().time_since_epoch().count()) {
        t.reserve(s.size()+5); t.push_back(Node{});
        for(char c:s) { need(c=='(' || c==')'); root=merge(root,newnode(c=='('?1:-1)); }
        need(sum(root)==0 && mn(root)>=0);
    }
    int newnode(int v) {
        Node a; a.val=a.sum=v; a.mn=min(0,v); a.priority=random(); t.push_back(a); return t.size()-1;
    }
    int length() const { return size(root); }
    int at(int pos) const {
        need(pos>=0 && pos<length()); int x=root;
        while(x) { int l=size(t[x].l); if(pos==l) return t[x].val;
            if(pos<l) x=t[x].l; else { pos-=l+1; x=t[x].r; }
        }
        throw Invalid();
    }
    int match(int pos) const {
        need(at(pos)==1); int balance=0,k=negative(root,pos+1,balance); need(k>=0); return k;
    }
    int merge(int a,int b,int depth=0) {
        need(depth<256);
        if(!a || !b) return a?a:b;
        if(t[a].priority>t[b].priority) { t[a].r=merge(t[a].r,b,depth+1); pull(a); return a; }
        t[b].l=merge(a,t[b].l,depth+1); pull(b); return b;
    }
    void split(int x,int k,int& a,int& b,int depth=0) {
        need(depth<256);
        if(!x) { a=b=0; return; }
        if(size(t[x].l)>=k) { b=x; split(t[x].l,k,a,t[x].l,depth+1); pull(b); }
        else { a=x; split(t[x].r,k-size(t[x].l)-1,t[x].r,b,depth+1); pull(a); }
    }
    void insert(int x) {
        need(x>=0 && x<=length()); int a,b; split(root,x,a,b);
        int p=newnode(1),q=newnode(-1); root=merge(merge(a,merge(p,q)),b);
    }
    void erase(int x) {
        need(at(x)==1 && at(x+1)==-1); int a,b,c;
        split(root,x,a,b); split(b,2,b,c); root=merge(a,c);
    }
    void transform(int op,int x) {
        array<int,6> p;
        if(op==1) { p={x,x+1,x+2,0,0,0}; p[3]=match(p[2]); p[4]=match(p[1]); p[5]=match(p[0]); }
        if(op==2) { p[0]=x; p[1]=x+1; p[2]=match(p[1]); p[3]=p[2]+1; p[4]=match(p[3]); p[5]=match(x); }
        if(op==3) { p[0]=x; p[1]=match(x); p[2]=p[1]+1; p[3]=p[2]+1; p[4]=match(p[3]); p[5]=match(p[2]); }
        if(op==4) { p[0]=x; p[1]=match(x); p[2]=p[1]+1; p[3]=match(p[2]); p[4]=p[3]+1; p[5]=match(p[4]); }
        for(int i=1;i<6;++i) need(p[i]>p[i-1]);
        array<int,6> delimiter{}; array<int,5> gaps{};
        int before,rest,after; split(root,x,before,rest);
        for(int i=0;i<6;++i) {
            split(rest,1,delimiter[i],rest);
            if(i<5) split(rest,p[i+1]-p[i]-1,gaps[i],rest);
        }
        after=rest;
        vector<int> opens,closes;
        for(int d:delimiter) { need(d!=0); (t[d].val==1?opens:closes).push_back(d); }
        need(opens.size()==3 && closes.size()==3);
        int A=0,B=0,C=0;
        if(op==1) { A=gaps[2]; B=gaps[3]; C=gaps[4]; }
        if(op==2) { A=gaps[1]; B=gaps[3]; C=gaps[4]; }
        if(op==3) { A=gaps[0]; B=gaps[3]; C=gaps[4]; }
        if(op==4) { A=gaps[0]; B=gaps[2]; C=gaps[4]; }
        for(int v:{A,B,C}) need(sum(v)==0 && mn(v)>=0);
        int result=before;
        for(int v:{opens[0],opens[1],A,closes[0],B,closes[1],opens[2],C,closes[2],after}) result=merge(result,v);
        root=result;
    }
    string str() const {
        string s; s.reserve(length()); vector<int> stack; int x=root;
        while(x || !stack.empty()) {
            if(x) { stack.push_back(x); x=t[x].l; }
            else { x=stack.back(); stack.pop_back(); s.push_back(t[x].val==1?'(':')'); x=t[x].r; }
        }
        return s;
    }
};
ld check(Reader& in,Reader& out,const char*) {
    int n=in.integer(1,100000); string start=in.token(2*n),target=in.token(2*n);
    need(start.size()==2u*n && target.size()==2u*n);
    Sequence seq(start); int Q=out.integer(0,3*n),insertions=0,deletions=0;
    for(int i=0;i<Q;++i) {
        int op=out.integer(1,6),x=out.integer(0,seq.length());
        if(op==5) { need(++insertions<=2); seq.insert(x); }
        else if(op==6) { need(++deletions<=2); seq.erase(x); }
        else seq.transform(op,x);
    }
    out.end(); need(seq.str()==target);
    if(Q==0) return 100;
    return 10LL*Q>=19LL*n?60.L*(3.L*n-Q)/(1.1L*n):upper(1.9L*n/Q);
}
