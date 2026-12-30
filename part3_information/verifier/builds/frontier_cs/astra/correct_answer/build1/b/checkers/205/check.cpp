#include "common.hpp"

// Implicit splay sequence. No recursion: even an adversarial tree shape cannot
// overflow the stack. Splits, joins and matching-parenthesis searches are
// amortized logarithmic, including on deeply nested bracket strings.
class Brackets {
    struct Node {
        int ch[2]={0,0}, parent=0, size=1, value=0, sum=0, minimum=0;
    };
    vector<Node> t;
    int root=0;
    int size(int u) const { return u ? t[u].size : 0; }
    int sum(int u) const { return u ? t[u].sum : 0; }
    int minimum(int u) const { return u ? t[u].minimum : 0; }
    void pull(int u) {
        int l=t[u].ch[0],r=t[u].ch[1],mid=sum(l)+t[u].value;
        t[u].size=1+size(l)+size(r);
        t[u].sum=mid+sum(r);
        t[u].minimum=min(minimum(l),mid+minimum(r));
    }
    void rotate(int u) {
        int p=t[u].parent,g=t[p].parent,d=t[p].ch[1]==u,b=t[u].ch[d^1];
        if (g) t[g].ch[t[g].ch[1]==p]=u; else root=u;
        t[u].parent=g; t[u].ch[d^1]=p; t[p].parent=u;
        t[p].ch[d]=b; if (b) t[b].parent=p;
        pull(p); pull(u);
    }
    void splay(int u) {
        while (t[u].parent) {
            int p=t[u].parent,g=t[p].parent;
            if (g) {
                if ((t[g].ch[1]==p)==(t[p].ch[1]==u)) rotate(p);
                else rotate(u);
            }
            rotate(u);
        }
    }
    int kth(int k) {
        require(k>=0 && k<size(root));
        int u=root;
        while (true) {
            int left=size(t[u].ch[0]);
            if (k==left) { splay(u); return u; }
            if (k<left) u=t[u].ch[0];
            else { k-=left+1; u=t[u].ch[1]; }
        }
    }
    pair<int,int> split(int u,int k) {
        require(k>=0 && k<=size(u)); root=u;
        if (!k) return {0,u};
        if (k==size(u)) return {u,0};
        int a=kth(k-1),b=t[a].ch[1];
        t[a].ch[1]=0; t[b].parent=0; pull(a); return {a,b};
    }
    int join(int a,int b) {
        if (!a) return root=b;
        if (!b) return root=a;
        root=a; int u=a; while (t[u].ch[1]) u=t[u].ch[1];
        splay(u); t[u].ch[1]=b; t[b].parent=u; pull(u); return root=u;
    }
    int node(char c) {
        Node u; u.value=u.sum=(c=='(' ? 1 : -1); u.minimum=min(0,u.value);
        t.push_back(u); return (int)t.size()-1;
    }
public:
    explicit Brackets(const string& s) {
        t.reserve(s.size()+5); t.push_back(Node{});
        // A balanced initial tree in linear time, with an explicit stack.
        for (char c:s) { require(c=='(' || c==')'); node(c); }
        struct Task {int l,r,p,d;};
        vector<Task> todo{{1,(int)s.size(),0,0}};
        vector<int> order;
        while (!todo.empty()) {
            auto z=todo.back(); todo.pop_back(); if (z.l>z.r) continue;
            int m=(z.l+z.r)/2;
            if (z.p) t[z.p].ch[z.d]=m; else root=m;
            t[m].parent=z.p; order.push_back(m);
            todo.push_back({z.l,m-1,m,0}); todo.push_back({m+1,z.r,m,1});
        }
        for (auto it=order.rbegin();it!=order.rend();++it) pull(*it);
        require(sum(root)==0 && minimum(root)==0);
    }
    int length() const { return size(root); }
    char at(int k) { return t[kth(k)].value==1 ? '(' : ')'; }
    int match(int k) {
        require(at(k)=='(');
        int u=t[root].ch[1],acc=0;
        require(u && minimum(u)<=-1);
        while (u) {
            int l=t[u].ch[0];
            if (l && acc+minimum(l)<=-1) { u=l; continue; }
            acc+=sum(l)+t[u].value;
            if (acc==-1) { splay(u); return size(t[u].ch[0]); }
            u=t[u].ch[1];
        }
        throw Invalid{};
    }
    // Remove the character at 'from', then insert it at index 'to'.
    void move(int from,int to) {
        auto [a,bc]=split(root,from); auto [b,c]=split(bc,1);
        int rest=join(a,c); auto [d,e]=split(rest,to); root=join(join(d,b),e);
    }
    void insert_pair(int x) {
        auto [a,b]=split(root,x); int p=node('('),q=node(')');
        root=join(join(a,join(p,q)),b);
    }
    void erase_pair(int x) {
        require(x>=0 && x+1<length() && at(x)=='(' && at(x+1)==')');
        auto [a,bc]=split(root,x); auto [b,c]=split(bc,2); (void)b;
        root=join(a,c);
    }
    string str() const {
        string s; s.reserve(length()); vector<int> stack; int u=root;
        while (u || !stack.empty()) {
            while (u) { stack.push_back(u); u=t[u].ch[0]; }
            u=stack.back(); stack.pop_back(); s.push_back(t[u].value==1 ? '(' : ')'); u=t[u].ch[1];
        }
        return s;
    }
};

int main(int argc,char** argv) {
    return checked_main(argc,argv,[](Reader& in,Reader& out,const char*)->long double {
        int n=in.integer(1,100000);
        string start=in.word(2*n),target=in.word(2*n);
        require(start.size()==2U*n && target.size()==2U*n);
        Brackets seq(start);
        int Q=out.integer(0,3*n),insertions=0,deletions=0;
        for (int step=0;step<Q;++step) {
            int op=out.integer(1,6),x=out.integer(0,seq.length());
            if (op==5) { require(++insertions<=2); seq.insert_pair(x); }
            else if (op==6) { require(++deletions<=2); seq.erase_pair(x); }
            else {
                require(x<seq.length() && seq.at(x)=='(');
                if (op==1) {
                    require(x+2<seq.length() && seq.at(x+1)=='(' && seq.at(x+2)=='(');
                    int b=seq.match(x+1); seq.move(x,b);
                } else if (op==2) {
                    require(x+1<seq.length() && seq.at(x+1)=='(');
                    int b=seq.match(x+1)+1;
                    require(b<seq.length() && seq.at(b)=='(');
                    int end=seq.match(b); seq.move(b,end);
                } else {
                    int b=seq.match(x)+1;
                    require(b<seq.length() && seq.at(b)=='(');
                    if (op==3) {
                        require(b+1<seq.length() && seq.at(b+1)=='(');
                        int end=seq.match(b+1); seq.move(b,x); seq.move(b+1,end);
                    } else {
                        int c=seq.match(b)+1;
                        require(c<seq.length() && seq.at(c)=='(');
                        seq.move(b,x);
                    }
                }
            }
        }
        out.end(); require(seq.str()==target);
        if (Q==0) return 100;
        if (10LL*Q>=19LL*n) return 60.L*(3LL*n-Q)/(1.1L*n);
        return min(100.L,60+logl(1.9L*n/Q));
    });
}
