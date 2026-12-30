#include "common.hpp"

// Implicit splay tree with balance sums and minimum prefix sums. Splitting,
// moving a parenthesis, and finding its partner take amortized O(log n).
// No operation recurses through a contestant-influenced tree shape.
class Brackets {
    struct Node { int ch[2]={0,0},p=0,size=1,sum=0,mn=0,v=0; };
    vector<Node> t;
    int root=0;
    int size(int u) const { return u?t[u].size:0; }
    int sum(int u) const { return u?t[u].sum:0; }
    int mn(int u) const { return u?t[u].mn:0; }
    void pull(int u) {
        int l=t[u].ch[0],r=t[u].ch[1];
        t[u].size=size(l)+1+size(r);
        t[u].sum=sum(l)+t[u].v+sum(r);
        t[u].mn=min(mn(l),sum(l)+t[u].v+mn(r));
    }
    int make(int v) {
        Node a; a.v=a.sum=v; a.mn=min(0,v); t.push_back(a); return t.size()-1;
    }
    int build(const string&s,int lo,int hi,int parent) {
        if(lo==hi) return 0;
        int mid=(lo+hi)/2,u=make(s[mid]=='('?1:-1); t[u].p=parent;
        t[u].ch[0]=build(s,lo,mid,u); t[u].ch[1]=build(s,mid+1,hi,u);
        pull(u); return u;
    }
    void rotate(int u) {
        int p=t[u].p,g=t[p].p,d=(t[p].ch[1]==u),b=t[u].ch[d^1];
        if(g) t[g].ch[t[g].ch[1]==p]=u; else root=u;
        t[u].p=g; t[u].ch[d^1]=p; t[p].p=u;
        t[p].ch[d]=b; if(b) t[b].p=p;
        pull(p); pull(u);
    }
    void splay(int u) {
        while(t[u].p) {
            int p=t[u].p,g=t[p].p;
            if(g) rotate((t[g].ch[1]==p)==(t[p].ch[1]==u)?p:u);
            rotate(u);
        }
        root=u;
    }
    int kth(int k) {
        need(k>=0 && k<size(root)); int u=root;
        while(true) {
            int left=size(t[u].ch[0]);
            if(k==left) { splay(u); return u; }
            if(k<left) u=t[u].ch[0];
            else { k-=left+1; u=t[u].ch[1]; }
        }
    }
    pair<int,int> split(int tree,int count) {
        root=tree; need(count>=0 && count<=size(tree));
        if(!count) return {0,tree};
        if(count==size(tree)) return {tree,0};
        int a=kth(count-1),b=t[a].ch[1];
        t[a].ch[1]=0; t[b].p=0; pull(a); return {a,b};
    }
    int join(int a,int b) {
        if(!a) return root=b;
        if(!b) return root=a;
        root=a; kth(size(a)-1); t[root].ch[1]=b; t[b].p=root; pull(root);
        return root;
    }
public:
    explicit Brackets(const string&s) {
        t.reserve(s.size()+5); t.emplace_back(); root=build(s,0,s.size(),0);
    }
    int length() const { return size(root); }
    int value(int k) { return t[kth(k)].v; }
    int match(int x) {
        need(value(x)==1);
        auto [a,b]=split(root,x+1); need(b && mn(b)<0);
        root=b; int u=b,acc=0;
        while(true) {
            int l=t[u].ch[0];
            if(acc+mn(l)<0) { u=l; continue; }
            acc+=sum(l);
            if(acc+t[u].v<0) break;
            acc+=t[u].v; u=t[u].ch[1]; need(u!=0);
        }
        splay(u); int answer=x+1+size(t[u].ch[0]);
        root=join(a,u); return answer;
    }
    void move(int from,int to) {
        auto [a,b]=split(root,from); auto [c,d]=split(b,1);
        int rest=join(a,d); auto [e,f]=split(rest,to);
        root=join(join(e,c),f);
    }
    void insert(int x) {
        auto [a,b]=split(root,x); int l=make(1),r=make(-1);
        root=join(join(join(a,l),r),b);
    }
    void remove(int x) {
        need(value(x)==1 && value(x+1)==-1);
        auto [a,b]=split(root,x); auto [c,d]=split(b,2); (void)c;
        root=join(a,d);
    }
    bool equals(const string&s) const {
        if(size(root)!=(int)s.size()) return false;
        vector<int> stack; int u=root; size_t i=0;
        while(u || !stack.empty()) {
            while(u) { stack.push_back(u); u=t[u].ch[0]; }
            u=stack.back(); stack.pop_back();
            if((t[u].v==1?'(':')')!=s[i++]) return false;
            u=t[u].ch[1];
        }
        return i==s.size();
    }
};
static void valid_input(const string&s,int n) {
    need(s.size()==size_t(2*n)); int bal=0;
    for(char c:s) { need(c=='(' || c==')'); bal+=(c=='('?1:-1); need(bal>=0); }
    need(bal==0);
}
int main(int argc,char **argv) {
    return checker(argc,argv,[](Reader& in,Reader& out,const char*)->ld {
        int n=in.integer(1,100000);
        string start=in.token(200000),target=in.token(200000); in.finish();
        valid_input(start,n); valid_input(target,n);
        int q=out.integer(0,3*n),insertions=0,removals=0;
        Brackets s(start);
        for(int i=0;i<q;++i) {
            int op=out.integer(1,6),x=out.integer(0,s.length());
            if(op==5) { need(++insertions<=2); s.insert(x); }
            else if(op==6) { need(++removals<=2); s.remove(x); }
            else if(op==1) {
                need(s.value(x)==1 && s.value(x+1)==1 && s.value(x+2)==1);
                int b=s.match(x+1); s.move(x+2,b);
            } else if(op==2) {
                need(s.value(x)==1 && s.value(x+1)==1);
                int outer=s.match(x),b=s.match(x+1)+1;
                need(b<outer && s.value(b)==1);
                int end=s.match(b); need(end<outer); s.move(b,end);
            } else if(op==3) {
                int second=s.match(x)+1;
                need(s.value(second)==1 && s.value(second+1)==1);
                int end=s.match(second+1);
                s.move(second,x); s.move(second+1,end);
            } else {
                int second=s.match(x)+1,third=s.match(second)+1;
                (void)s.match(third); s.move(second,x);
            }
        }
        out.finish(); need(s.equals(target));
        if(!q) return 100;
        ld low=60*max((ld)0,(3.L*n-q)/(1.1L*n));
        return logarithmic(low,1.9L*n/q);
    });
}
