#include "../common.hpp"

struct Node {
    Node *l=nullptr,*r=nullptr;
    uint32_t pr=0;
    int sz=1,sum=0,mn=0;
    char ch=0;
};
static uint32_t rng=0x9e3779b9;
uint32_t random_priority() {
    rng^=rng<<13; rng^=rng>>17; rng^=rng<<5; return rng;
}
int size(Node *t) { return t?t->sz:0; }
int sum(Node *t) { return t?t->sum:0; }
int minimum(Node *t) { return t?t->mn:0; }
void pull(Node *t) {
    if (!t) return;
    int ls=sum(t->l),v=t->ch=='('?1:-1;
    t->sz=1+size(t->l)+size(t->r);
    t->sum=ls+v+sum(t->r);
    t->mn=min({0,minimum(t->l),ls+v,ls+v+minimum(t->r)});
}
Node* merge(Node *a,Node *b) {
    if (!a) return b;
    if (!b) return a;
    if (a->pr>b->pr) { a->r=merge(a->r,b); pull(a); return a; }
    b->l=merge(a,b->l); pull(b); return b;
}
void split(Node *t,int k,Node *&a,Node *&b) {
    if (!t) { a=b=nullptr; return; }
    if (size(t->l)>=k) {
        split(t->l,k,a,t->l); b=t; pull(b);
    } else {
        split(t->r,k-size(t->l)-1,t->r,b); a=t; pull(a);
    }
}
char at(Node *t,int k) {
    if (k<0 || k>=size(t)) throw Bad{};
    while (t) {
        int ls=size(t->l);
        if (k<ls) t=t->l;
        else if (k==ls) return t->ch;
        else k-=ls+1,t=t->r;
    }
    throw Bad{};
}
int first_negative(Node *t,int balance=0) {
    if (!t || balance+minimum(t)>=0) throw Bad{};
    int left=size(t->l);
    if (t->l && balance+minimum(t->l)<0) return first_negative(t->l,balance);
    balance+=sum(t->l)+(t->ch=='('?1:-1);
    if (balance<0) return left;
    return left+1+first_negative(t->r,balance);
}
struct Rope {
    vector<Node> arena;
    int used=0;
    Node *root=nullptr;
    explicit Rope(int n):arena(2*n+5) {}
    Node* make(char c) {
        if (used==(int)arena.size()) throw Bad{};
        Node *t=&arena[used++];
        *t=Node{};
        t->ch=c; t->pr=random_priority(); t->sum=c=='('?1:-1;
        t->mn=min(0,t->sum);
        return t;
    }
    int length() const { return size(root); }
    char get(int i) { return at(root,i); }
    int match(int i) {
        if (get(i)!='(') throw Bad{};
        Node *left,*right;
        split(root,i+1,left,right);
        int offset;
        try { offset=first_negative(right); }
        catch (...) { root=merge(left,right); throw; }
        root=merge(left,right);
        return i+1+offset;
    }
    void move(int from,int to) {
        Node *a,*b,*c,*mid;
        split(root,from,a,b);
        split(b,1,mid,c);
        root=merge(a,c);
        split(root,to,a,b);
        root=merge(merge(a,mid),b);
    }
    void insert(int x) {
        Node *a,*b;
        split(root,x,a,b);
        root=merge(merge(merge(a,make('(')),make(')')),b);
    }
    void remove(int x) {
        if (x<0 || x+1>=length() || get(x)!='(' || get(x+1)!=')') throw Bad{};
        Node *a,*b,*c,*unused;
        split(root,x,a,b);
        split(b,2,unused,c);
        root=merge(a,c);
    }
    bool equals(const string &s) {
        if (length()!=(int)s.size()) return false;
        vector<Node*> stack;
        Node *t=root;
        size_t k=0;
        while (t || !stack.empty()) {
            while (t) { stack.push_back(t); t=t->l; }
            t=stack.back();stack.pop_back();
            if (t->ch!=s[k++]) return false;
            t=t->r;
        }
        return true;
    }
};

double check(int argc,char**argv) {
    if (argc!=4) throw Bad{};
    ifstream in(argv[1]);
    int n; string source,target;
    if (!(in>>n>>source>>target) || n<1 || (int)source.size()!=2*n || (int)target.size()!=2*n) throw Bad{};
    Rope rope(n);
    for (char c:source) rope.root=merge(rope.root,rope.make(c));
    Tokens out(argv[2]);
    long long Q=out.integer();
    if (Q<0 || Q>3LL*n) throw Bad{};
    int insertions=0,removals=0;
    for (int step=0;step<Q;step++) {
        long long op=out.integer(), xx=out.integer();
        if (op<1 || op>6 || xx<0 || xx>rope.length()) throw Bad{};
        int x=(int)xx;
        if (op==5) {
            if (++insertions>2) throw Bad{};
            rope.insert(x);
        } else if (op==6) {
            if (++removals>2) throw Bad{};
            rope.remove(x);
        } else if (op==1) {
            if (x+2>=rope.length() || rope.get(x)!='(' || rope.get(x+1)!='(' || rope.get(x+2)!='(') throw Bad{};
            int a=rope.match(x+2),b=rope.match(x+1),c=rope.match(x);
            if (!(a<b && b<c)) throw Bad{};
            rope.move(x+2,b);
        } else if (op==2) {
            if (x+1>=rope.length() || rope.get(x)!='(' || rope.get(x+1)!='(') throw Bad{};
            int a=rope.match(x+1),ib=a+1;
            if (ib>=rope.length() || rope.get(ib)!='(') throw Bad{};
            int b=rope.match(ib),c=rope.match(x);
            if (b>=c) throw Bad{};
            rope.move(ib,b);
        } else if (op==3) {
            if (x>=rope.length() || rope.get(x)!='(') throw Bad{};
            int a=rope.match(x),io=a+1,ib=a+2;
            if (ib>=rope.length() || rope.get(io)!='(' || rope.get(ib)!='(') throw Bad{};
            int b=rope.match(ib),c=rope.match(io);
            if (b>=c) throw Bad{};
            rope.move(io,x+1);
            rope.move(ib,b);
        } else {
            if (x>=rope.length() || rope.get(x)!='(') throw Bad{};
            int a=rope.match(x),ib=a+1;
            if (ib>=rope.length() || rope.get(ib)!='(') throw Bad{};
            int b=rope.match(ib),ic=b+1;
            if (ic>=rope.length() || rope.get(ic)!='(') throw Bad{};
            rope.match(ic);
            rope.move(ib,x+1);
        }
    }
    out.end();
    if (!rope.equals(target)) throw Bad{};
    if (Q==0) return 100;
    double low=60*max(0.0,(3.0*n-Q)/(1.1*n));
    return low<=60?low:min(100.0,60+log(1.9*n/Q));
}
int main(int argc,char**argv) {
    try { points(check(argc,argv)); }
    catch (...) { points(0); }
}
