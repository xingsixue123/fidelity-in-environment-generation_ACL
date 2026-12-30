#include "common.hpp"
using namespace grading;

// Implicit randomized treap with prefix minima. Matching parentheses and
// moving delimiters both take expected O(log n), irrespective of nesting.
class Sequence {
    struct Node {
        uint64_t priority=0;
        int l=0,r=0,size=0,sum=0,low=INT_MAX,value=0;
    };
    vector<Node> t;
    uint64_t seed;
    uint64_t random() {
        seed+=0x9e3779b97f4a7c15ULL;
        uint64_t z=seed;
        z=(z^(z>>30))*0xbf58476d1ce4e5b9ULL;
        z=(z^(z>>27))*0x94d049bb133111ebULL;
        return z^(z>>31);
    }
    void pull(int u) {
        Node& q=t[u];
        q.size=t[q.l].size+1+t[q.r].size;
        int middle=t[q.l].sum+q.value;
        q.sum=middle+t[q.r].sum;
        q.low=min(t[q.l].low,middle);
        if (q.r) q.low=min(q.low,middle+t[q.r].low);
    }
    int merge(int a,int b) {
        if (!a || !b) return a ? a : b;
        if (t[a].priority>t[b].priority) { t[a].r=merge(t[a].r,b); pull(a); return a; }
        t[b].l=merge(a,t[b].l); pull(b); return b;
    }
    pair<int,int> split(int u,int k) {
        if (!u) return {0,0};
        if (t[t[u].l].size>=k) {
            auto ab=split(t[u].l,k); t[u].l=ab.second; pull(u); return {ab.first,u};
        }
        auto ab=split(t[u].r,k-t[t[u].l].size-1);
        t[u].r=ab.first; pull(u); return {u,ab.second};
    }
    int create(char c) {
        Node q; q.priority=random(); q.size=1; q.sum=q.low=q.value=(c=='(' ? 1 : -1);
        t.push_back(q); return t.size()-1;
    }
    int prefix(int k) const {
        int u=root,result=0;
        while (u && k>0) {
            int s=t[t[u].l].size;
            if (k<=s) u=t[u].l;
            else { result+=t[t[u].l].sum+t[u].value; k-=s+1; u=t[u].r; }
        }
        return result;
    }
    int first(int u,int offset,int base,int start,int target) const {
        if (!u || offset+t[u].size<=start) return -1;
        if (offset>=start && base+t[u].low>target) return -1;
        int p=offset+t[t[u].l].size;
        int v=first(t[u].l,offset,base,start,target);
        if (v>=0) return v;
        base+=t[t[u].l].sum+t[u].value;
        if (p>=start && base<=target) return p;
        return first(t[u].r,p+1,base,start,target);
    }
    void append(int u,string& s) const {
        if (!u) return;
        append(t[u].l,s); s+=t[u].value==1 ? '(' : ')'; append(t[u].r,s);
    }
public:
    int root=0;
    explicit Sequence(const string& s) {
        t.reserve(s.size()+5); t.push_back(Node{});
        seed=chrono::steady_clock::now().time_since_epoch().count();
        for (char c:s) root=merge(root,create(c));
    }
    int size() const { return t[root].size; }
    bool opening(int p) const {
        if (p<0 || p>=size()) return false;
        int u=root;
        while (u) {
            int s=t[t[u].l].size;
            if (p<s) u=t[u].l;
            else if (p==s) return t[u].value==1;
            else { p-=s+1; u=t[u].r; }
        }
        return false;
    }
    int match(int p) const {
        require(opening(p));
        int answer=first(root,0,0,p+1,prefix(p));
        require(answer>=0); return answer;
    }
    void move(int from,int before) {
        auto ab=split(root,from); auto cd=split(ab.second,1);
        root=merge(ab.first,cd.second);
        if (before>from) --before;
        auto ef=split(root,before); root=merge(merge(ef.first,cd.first),ef.second);
    }
    void insert(int at) {
        auto ab=split(root,at);
        int pair=merge(create('('),create(')'));
        root=merge(merge(ab.first,pair),ab.second);
    }
    void erase(int at) {
        require(opening(at) && at+1<size() && !opening(at+1));
        auto ab=split(root,at); auto cd=split(ab.second,2);
        root=merge(ab.first,cd.second);
    }
    string str() const { string s; s.reserve(size()); append(root,s); return s; }
};

int main(int argc,char** argv) { return run(argc,argv,[](istream& in,Output& out,const char*) -> long double {
    int n; string source,target;
    require(bool(in>>n>>source>>target) && n>=1 && n<=100000 && source.size()==2U*n && target.size()==2U*n);
    int q=out.integer(0,3*n),insertions=0,deletions=0;
    Sequence s(source);
    for (int step=0;step<q;++step) {
        int op=out.integer(1,6),x=out.integer(0,s.size());
        if (op==5) { require(++insertions<=2); s.insert(x); continue; }
        if (op==6) { require(++deletions<=2); s.erase(x); continue; }
        require(s.opening(x));
        if (op==1) {
            require(s.opening(x+1) && s.opening(x+2));
            s.move(x,s.match(x+1)+1);
        } else if (op==2) {
            require(s.opening(x+1));
            int b=s.match(x+1)+1;
            require(s.opening(b) && b<s.match(x));
            s.move(b,s.match(b)+1);
        } else if (op==3) {
            int second=s.match(x)+1;
            require(s.opening(second) && s.opening(second+1));
            int end=s.match(second+1);
            s.move(second,x); s.move(second+1,end+1);
        } else {
            int b=s.match(x)+1;
            require(s.opening(b));
            require(s.opening(s.match(b)+1));
            s.move(b,x);
        }
    }
    out.finish(); require(s.str()==target);
    if (q==0) return 100;
    if (10LL*q>=19LL*n) return 60.L*(3*n-q)/(1.1L*n);
    return min(100.L,60+logl(1.9L*n/q));
}); }
