#include "common.hpp"

// An implicit treap stores the bracket string, its sums, and minimum
// nonempty prefix sums. Split/merge, matching, and moves take O(log n)
// expected time; indices and the allocation count are bounded by 2*n+4.
struct Rope {
    struct Node { int l=0,r=0,size=1,sum=0,mn=0,value=0; uint64_t priority=0; };
    vector<Node> t{Node{}};
    int root=0;
    uint64_t rng;
    Rope() {
        t[0].size=t[0].sum=0; t[0].mn=INT_MAX/4;
        rng=chrono::steady_clock::now().time_since_epoch().count() ^ (uintptr_t)this;
    }
    uint64_t random() {
        uint64_t z=(rng+=0x9e3779b97f4a7c15ULL);
        z=(z^(z>>30))*0xbf58476d1ce4e5b9ULL;
        z=(z^(z>>27))*0x94d049bb133111ebULL;
        return z^(z>>31);
    }
    int size(int u) const { return t[u].size; }
    int node(int v) {
        Node a; a.value=a.sum=a.mn=v;a.priority=random();
        t.push_back(a);return t.size()-1;
    }
    void pull(int u) {
        Node& a=t[u];const Node& l=t[a.l];const Node& r=t[a.r];
        a.size=l.size+r.size+1;a.sum=l.sum+a.value+r.sum;
        a.mn=min({l.mn,l.sum+a.value,l.sum+a.value+r.mn});
    }
    int merge(int a,int b,int depth=0) {
        require(depth<128);
        if(!a || !b) return a?a:b;
        if(t[a].priority>t[b].priority) { t[a].r=merge(t[a].r,b,depth+1);pull(a);return a; }
        t[b].l=merge(a,t[b].l,depth+1);pull(b);return b;
    }
    pair<int,int> split(int u,int k,int depth=0) {
        require(depth<128);
        if(!u) return {0,0};
        if(k<=size(t[u].l)) {
            auto [a,b]=split(t[u].l,k,depth+1);t[u].l=b;pull(u);return {a,u};
        }
        auto [a,b]=split(t[u].r,k-size(t[u].l)-1,depth+1);
        t[u].r=a;pull(u);return {u,b};
    }
    int at(int k) const {
        require(k>=0 && k<size(root));int u=root;
        while(u) {
            int left=size(t[u].l);
            if(k<left) u=t[u].l;
            else if(k==left) return t[u].value;
            else { k-=left+1;u=t[u].r; }
        }
        throw Invalid{};
    }
    int match(int k) {
        require(at(k)==1);
        auto [a,b]=split(root,k);int u=b,sum=0,offset=0,result=-1;
        while(u) {
            int left=t[u].l;
            if(left && sum+t[left].mn<=0) { u=left;continue; }
            sum+=t[left].sum+t[u].value;offset+=size(left)+1;
            if(sum<=0) { result=k+offset-1;break; }
            u=t[u].r;
        }
        root=merge(a,b);require(result>=k);return result;
    }
    void move(int from,int to) {
        auto [a,b]=split(root,from);auto [c,d]=split(b,1);
        root=merge(a,d);auto [e,f]=split(root,to);root=merge(merge(e,c),f);
    }
    void insert(int k) {
        auto [a,b]=split(root,k);int c=node(1),d=node(-1);
        root=merge(merge(a,merge(c,d)),b);
    }
    void erase(int k) {
        auto [a,b]=split(root,k);auto [c,d]=split(b,2);(void)c;root=merge(a,d);
    }
    string str() const {
        string s;s.reserve(size(root));vector<int> st;int u=root;
        while(u || !st.empty()) {
            while(u) { st.push_back(u);u=t[u].l; }
            u=st.back();st.pop_back();s+=t[u].value==1?'(':')';u=t[u].r;
        }
        return s;
    }
};
double solve(Reader& in,Reader& out,Reader&) {
    int n=in.integer(1,100000);string s=in.token(2*n),target=in.token(2*n);
    require((int)s.size()==2*n && (int)target.size()==2*n);
    int Q=out.integer(0,3*n),ins=0,del=0;
    Rope r;r.t.reserve(2*n+5);
    for(char c:s) { require(c=='(' || c==')');r.root=r.merge(r.root,r.node(c=='('?1:-1)); }
    for(int step=0;step<Q;step++) {
        int op=out.integer(1,6),x=out.integer(0,r.size(r.root));
        if(op==5) { require(++ins<=2);r.insert(x); }
        else if(op==6) { require(++del<=2 && r.at(x)==1 && r.at(x+1)==-1);r.erase(x); }
        else if(op==1) {
            require(r.at(x)==1 && r.at(x+1)==1 && r.at(x+2)==1);
            int middle=r.match(x+1);r.move(x+2,middle);
        } else if(op==2) {
            require(r.at(x)==1 && r.at(x+1)==1);
            int outer=r.match(x),first=r.match(x+1),second=r.match(first+1);
            require(second<outer);r.move(first+1,second);
        } else if(op==3) {
            int first=r.match(x);require(r.at(first+1)==1 && r.at(first+2)==1);
            int inner=r.match(first+2);
            r.move(first+1,x);r.move(first+2,inner);
        } else {
            int first=r.match(x),second=r.match(first+1);
            r.match(second+1);r.move(first+1,x);
        }
    }
    out.end();require(r.str()==target);
    if(Q==0) return 100;
    double low=60*max(0.0,(3.0*n-Q)/(1.1*n));
    return low<=60 ? low : min(100.0,60+log(1.9*n/Q));
}
