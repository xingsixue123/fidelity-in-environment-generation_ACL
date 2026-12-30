#include "common.hpp"
using namespace grading;

// An implicit randomized treap stores characters and prefix-balance minima.
// Matching parentheses, moving a character, and insert/delete cost O(log n)
// in expectation. Node priorities are private fresh randomness, not positions.
class Brackets {
    struct Node {
        int l=0, r=0, size=1, sum=0, minimum=0, value=0;
        uint64_t priority=0;
    };
    vector<Node> nodes;
    int root=0;
    mt19937_64 random;
    int size(int t) const { return t ? nodes[t].size : 0; }
    int sum(int t) const { return t ? nodes[t].sum : 0; }
    int minimum(int t) const { return t ? nodes[t].minimum : 0; }
    void pull(int t) {
        auto &v=nodes[t];
        v.size=1+size(v.l)+size(v.r);
        v.sum=sum(v.l)+v.value+sum(v.r);
        v.minimum=min(minimum(v.l), sum(v.l)+v.value+minimum(v.r));
    }
    int make(char c) {
        Node v; v.value=v.sum=(c=='(' ? 1 : -1);
        v.minimum=min(0,v.value); v.priority=random();
        nodes.push_back(v); return nodes.size()-1;
    }
    int merge(int a, int b) {
        if (!a || !b) return a ? a : b;
        if (nodes[a].priority > nodes[b].priority) {
            nodes[a].r=merge(nodes[a].r,b); pull(a); return a;
        }
        nodes[b].l=merge(a,nodes[b].l); pull(b); return b;
    }
    void split(int t, int k, int &a, int &b) {
        if (!t) { a=b=0; return; }
        if (size(nodes[t].l) >= k) {
            b=t; split(nodes[t].l,k,a,nodes[t].l); pull(b);
        } else {
            a=t; split(nodes[t].r,k-size(nodes[t].l)-1,nodes[t].r,b); pull(a);
        }
    }
    // Search the suffix starting at skip for its first negative prefix sum.
    // Whole subtrees with a nonnegative minimum are skipped in constant time.
    int negative(int t, int skip, int &balance) const {
        if (!t || skip >= size(t)) return -1;
        if (skip == 0 && balance+minimum(t) >= 0) { balance+=sum(t); return -1; }
        int left=size(nodes[t].l);
        if (skip < left) {
            int found=negative(nodes[t].l,skip,balance);
            if (found >= 0) return found;
        }
        if (skip <= left) {
            balance+=nodes[t].value;
            if (balance < 0) return left;
        }
        int found=negative(nodes[t].r,max(0,skip-left-1),balance);
        return found < 0 ? -1 : left+1+found;
    }
public:
    explicit Brackets(const string &s): random(
        uint64_t(chrono::steady_clock::now().time_since_epoch().count()) ^
        uint64_t(random_device{}()) << 32) {
        nodes.reserve(s.size()+5); nodes.push_back(Node{});
        for (char c : s) root=merge(root,make(c));
    }
    int length() const { return size(root); }
    char at(int pos) const {
        require(pos >= 0 && pos < length());
        int t=root;
        while (t) {
            int l=size(nodes[t].l);
            if (pos == l) return nodes[t].value==1 ? '(' : ')';
            if (pos < l) t=nodes[t].l;
            else { pos-=l+1; t=nodes[t].r; }
        }
        throw Invalid{};
    }
    int match(int pos) const {
        require(at(pos)=='(');
        int balance=0, end=negative(root,pos+1,balance);
        require(end >= 0); return end;
    }
    // Destination is an insertion index in the string AFTER removal.
    void move(int from, int to) {
        int a,b,c,one;
        split(root,from,a,b); split(b,1,one,c); root=merge(a,c);
        split(root,to,a,b); root=merge(merge(a,one),b);
    }
    void insert(int pos) {
        int a,b; split(root,pos,a,b);
        int open=make('('), close=make(')');
        root=merge(merge(a,merge(open,close)),b);
    }
    void erase(int pos) {
        int a,b,c,removed;
        split(root,pos,a,b); split(b,2,removed,c); root=merge(a,c);
    }
    string str() const {
        string result; result.reserve(length());
        vector<int> stack; int t=root;
        while (t || !stack.empty()) {
            while (t) { stack.push_back(t); t=nodes[t].l; }
            t=stack.back(); stack.pop_back();
            result.push_back(nodes[t].value==1 ? '(' : ')'); t=nodes[t].r;
        }
        return result;
    }
};

static bool balanced(const string &s) {
    int balance=0;
    for (char c:s) {
        if (c!='(' && c!=')') return false;
        balance+=(c=='(' ? 1 : -1);
        if (balance<0) return false;
    }
    return balance==0;
}

int main(int argc,char **argv) { return run(argc,argv,[](char **a)->long double {
    Reader in(a[1]), out(a[2]);
    int n=in.integer(1,100000);
    string start=in.token(200000), target=in.token(200000);
    require(start.size()==2u*n && target.size()==2u*n && balanced(start) && balanced(target));
    int Q=out.integer(0,3*n), inserted=0, removed=0;
    Brackets tree(start);
    for (int k=0;k<Q;++k) {
        int op=out.integer(1,6), x=out.integer(0,tree.length());
        if (op==5) {
            require(++inserted<=2); tree.insert(x);
        } else if (op==6) {
            require(++removed<=2 && tree.at(x)=='(' && tree.at(x+1)==')'); tree.erase(x);
        } else if (op==1) {
            require(tree.at(x)=='(' && tree.at(x+1)=='(' && tree.at(x+2)=='(');
            int b=tree.match(x+1); tree.move(x,b);
        } else if (op==2) {
            require(tree.at(x)=='(' && tree.at(x+1)=='(');
            int first=tree.match(x+1), b=tree.match(first+1);
            tree.move(first+1,b);
        } else if (op==3) {
            int first=tree.match(x);
            require(tree.at(first+1)=='(' && tree.at(first+2)=='(');
            int b=tree.match(first+2);
            tree.move(first+1,x); tree.move(first+2,b);
        } else {
            int first=tree.match(x), second=tree.match(first+1);
            tree.match(second+1); // The required third balanced component.
            tree.move(first+1,x);
        }
    }
    out.end(); require(tree.str()==target);
    if (Q==0) return 100;
    long double low=60*max(0.L,(3.L*n-Q)/(1.1L*n));
    return low<=60 ? low : min(100.L,60+logl(1.9L*n/Q));
}); }
