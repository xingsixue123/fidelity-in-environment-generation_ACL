#include "common.h"

// An implicit splay tree. Every operation is amortized logarithmic, and all
// potentially deep traversals are iterative (including on adversarial output).
class Brackets {
    struct Node { int ch[2]={0,0},p=0,size=1,value=0,sum=0,mn=0; };
    vector<Node> t;
    int root=0;
    int size(int u) const {return u?t[u].size:0;}
    int sum(int u) const {return u?t[u].sum:0;}
    int mn(int u) const {return u?t[u].mn:0;}
    void pull(int u) {
        int l=t[u].ch[0],r=t[u].ch[1];
        t[u].size=1+size(l)+size(r);
        t[u].sum=sum(l)+t[u].value+sum(r);
        t[u].mn=min(mn(l),sum(l)+t[u].value+mn(r));
    }
    int make(int v) {
        Node node;node.value=node.sum=v;node.mn=min(0,v);
        t.push_back(node);return t.size()-1;
    }
    int build(const string &s,int l,int r,int p) {
        if(l==r)return 0;
        int m=(l+r)/2,u=make(s[m]=='('?1:-1);t[u].p=p;
        t[u].ch[0]=build(s,l,m,u);t[u].ch[1]=build(s,m+1,r,u);pull(u);return u;
    }
    void rotate(int x) {
        int p=t[x].p,g=t[p].p,d=(t[p].ch[1]==x),b=t[x].ch[d^1];
        if(g)t[g].ch[t[g].ch[1]==p]=x;
        t[x].p=g;t[x].ch[d^1]=p;t[p].p=x;
        t[p].ch[d]=b;if(b)t[b].p=p;
        pull(p);pull(x);
    }
    int splay(int x) {
        while(t[x].p) {
            int p=t[x].p,g=t[p].p;
            if(g) rotate((t[g].ch[1]==p)==(t[p].ch[1]==x)?p:x);
            rotate(x);
        }
        return x;
    }
    int kth(int u,int k) {
        require(k>=0 && k<size(u));
        for(;;) {
            int l=size(t[u].ch[0]);
            if(k==l)return splay(u);
            if(k<l)u=t[u].ch[0];else{k-=l+1;u=t[u].ch[1];}
        }
    }
    pair<int,int> split(int u,int k) {
        require(k>=0 && k<=size(u));
        if(k==0)return {0,u};
        if(k==size(u))return {u,0};
        u=kth(u,k-1);int v=t[u].ch[1];t[u].ch[1]=0;t[v].p=0;pull(u);
        return {u,v};
    }
    int join(int u,int v) {
        if(!u)return v;
        if(!v)return u;
        u=kth(u,size(u)-1);t[u].ch[1]=v;t[v].p=u;pull(u);return u;
    }
    void move(int from,int to) {
        auto [a,b]=split(root,from);auto [c,d]=split(b,1);
        root=join(a,d);auto [e,f]=split(root,to);root=join(join(e,c),f);
    }
public:
    explicit Brackets(const string &s) {t.reserve(s.size()+5);t.emplace_back();root=build(s,0,s.size(),0);}
    int length() const {return size(root);}
    int at(int x) {root=kth(root,x);return t[root].value;}
    int closing(int x) {
        require(at(x)==1);
        auto [a,b]=split(root,x+1);require(b && mn(b)<0);
        int u=b,acc=0,rank=0;
        for(;;) {
            int l=t[u].ch[0];
            if(acc+mn(l)<0) {u=l;continue;}
            acc+=sum(l);rank+=size(l);
            acc+=t[u].value;
            if(acc<0)break;
            ++rank;u=t[u].ch[1];require(u!=0);
        }
        b=splay(u);root=join(a,b);return x+1+rank;
    }
    void apply(int op,int x) {
        if(op==5) {
            require(x>=0 && x<=length());
            int p=make(1),q=make(-1);auto [a,b]=split(root,x);root=join(join(a,join(p,q)),b);
        } else if(op==6) {
            require(x>=0 && x+1<length());require(at(x)==1 && at(x+1)==-1);
            auto [a,b]=split(root,x);auto [c,d]=split(b,2);(void)c;root=join(a,d);
        } else {
            require(x>=0 && x<length() && at(x)==1);
            if(op==1) {
                require(x+2<length() && at(x+1)==1 && at(x+2)==1);
                int k=closing(x+1);move(x+2,k);
            } else if(op==2) {
                require(x+1<length() && at(x+1)==1);
                int outer=closing(x),j=closing(x+1);
                require(j+1<outer && at(j+1)==1);
                int k=closing(j+1);require(k<outer);move(j+1,k);
            } else if(op==3) {
                int j=closing(x);
                require(j+2<length() && at(j+1)==1 && at(j+2)==1);
                int k=closing(j+2);move(j+2,x);move(j+2,k);
            } else if(op==4) {
                int j=closing(x);require(j+1<length() && at(j+1)==1);
                int k=closing(j+1);require(k+1<length() && at(k+1)==1);
                move(j+1,x);
            } else throw Invalid{};
        }
        require(sum(root)==0 && mn(root)>=0);
    }
    string str() const {
        string result;result.reserve(length());vector<int> stack;int u=root;
        while(u || !stack.empty()) {
            while(u){stack.push_back(u);u=t[u].ch[0];}
            u=stack.back();stack.pop_back();result.push_back(t[u].value==1?'(':')');u=t[u].ch[1];
        }
        return result;
    }
};
int main(int argc,char **argv) {
    return run_checker(argc,argv,[](char **a)->long double {
        Reader in(a[1]),out(a[2]);int n=in.integer(1,100000);
        string source=in.token(2*n),target=in.token(2*n);
        require(source.size()==size_t(2*n) && target.size()==size_t(2*n));
        int Q=out.integer(0,3*n),inserted=0,removed=0;
        Brackets sequence(source);
        for(int i=0;i<Q;++i) {
            int op=out.integer(1,6),x=out.integer(0,2*n+4);
            if(op==5)require(++inserted<=2);
            if(op==6)require(++removed<=2);
            sequence.apply(op,x);
        }
        out.end();require(sequence.str()==target);
        if(Q==0)return 100;
        long double low=60*max(0.L,(3.L*n-Q)/(1.1L*n));
        return low<=60?low:min(100.L,60+logl(1.9L*n/Q));
    });
}
