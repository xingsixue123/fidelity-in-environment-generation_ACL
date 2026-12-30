#include "common.h"
// Implicit treap: prefix minima locate matching parentheses in O(log n).
struct Rope {
    struct Node {int left=0,right=0,size=1,value=0,sum=0,minimum=0;uint64_t priority=0;};
    vector<Node> t;int root=0;
    mt19937_64 rng;
    explicit Rope(int cap):rng(chrono::steady_clock::now().time_since_epoch().count() ^ (uintptr_t)this) {
        t.reserve(cap+1);t.push_back({});t[0].size=0;
    }
    int make(int value) {Node a;a.value=a.sum=value;a.minimum=min(0,value);a.priority=rng();t.push_back(a);return t.size()-1;}
    void update(int p) {
        Node& a=t[p];auto& l=t[a.left];auto& r=t[a.right];
        a.size=l.size+1+r.size;a.sum=l.sum+a.value+r.sum;
        a.minimum=min(l.minimum,l.sum+a.value+r.minimum);
    }
    int merge(int a,int b) {
        if(!a || !b)return a?a:b;
        if(t[a].priority>t[b].priority) {t[a].right=merge(t[a].right,b);update(a);return a;}
        t[b].left=merge(a,t[b].left);update(b);return b;
    }
    void split(int p,int k,int& a,int& b) {
        if(!p) {a=b=0;return;}
        int left=t[t[p].left].size;
        if(k<=left) {b=p;split(t[p].left,k,a,t[p].left);update(b);}
        else {a=p;split(t[p].right,k-left-1,t[p].right,b);update(a);}
    }
    int size()const{return t[root].size;}
    int at(int k)const {
        require(k>=0 && k<size());int p=root;
        while(p) {int l=t[t[p].left].size;if(k==l)return t[p].value;if(k<l)p=t[p].left;else k-=l+1,p=t[p].right;}
        throw runtime_error("bad index");
    }
    int matching(int pos) {
        require(at(pos)==1);int a,b;split(root,pos+1,a,b);
        require(t[b].minimum<=-1);
        int p=b,offset=0,target=-1,answer=-1;
        while(p) {
            auto& v=t[p];auto& l=t[v.left];
            if(l.minimum<=target) {p=v.left;continue;}
            if(l.sum+v.value<=target) {answer=offset+l.size;break;}
            target-=l.sum+v.value;offset+=l.size+1;p=v.right;
        }
        root=merge(a,b);require(answer>=0);return pos+1+answer;
    }
    // Destination is an index in the sequence AFTER removing the character.
    void move(int from,int to) {
        int a,b,c,d;split(root,from,a,b);split(b,1,c,d);root=merge(a,d);
        split(root,to,a,b);root=merge(merge(a,c),b);
    }
    void insert(int pos) {int a,b;split(root,pos,a,b);int p=make(1),q=make(-1);root=merge(merge(a,merge(p,q)),b);}
    void erase(int pos) {int a,b,c,d;split(root,pos,a,b);split(b,2,c,d);root=merge(a,d);}
    string str()const {
        string s;s.reserve(size());vector<int> stack;int p=root;
        while(p || !stack.empty()) {while(p){stack.push_back(p);p=t[p].left;}p=stack.back();stack.pop_back();s+=t[p].value==1?'(':')';p=t[p].right;}
        return s;
    }
};
int main(int argc,char** argv) { return checked_main(argc,argv,[](Reader& in,Reader& out,const char*) -> long double {
    int n=in.integer(1,100000);string start=in.word(2*n),goal=in.word(2*n);
    require(start.size()==2u*n && goal.size()==2u*n);
    Rope rope(2*n+4);for(char c:start){require(c=='(' || c==')');rope.root=rope.merge(rope.root,rope.make(c=='('?1:-1));}
    int q=out.integer(0,3*n),insertions=0,deletions=0;
    for(int i=0;i<q;++i) {
        int op=out.integer(1,6),x=out.integer(0,rope.size());
        if(op==5) {require(++insertions<=2);rope.insert(x);continue;}
        if(op==6) {require(++deletions<=2 && rope.at(x)==1 && rope.at(x+1)==-1);rope.erase(x);continue;}
        require(rope.at(x)==1);
        if(op==1) {
            require(rope.at(x+1)==1 && rope.at(x+2)==1);
            int b=rope.matching(x+1);rope.move(x+2,b);
        } else if(op==2) {
            require(rope.at(x+1)==1);int a=rope.matching(x+1);
            require(rope.at(a+1)==1);int b=rope.matching(a+1);rope.move(a+1,b);
        } else if(op==3) {
            int a=rope.matching(x);require(rope.at(a+1)==1 && rope.at(a+2)==1);
            int b=rope.matching(a+2);rope.move(a+1,x+1);rope.move(a+2,b);
        } else {
            int a=rope.matching(x);require(rope.at(a+1)==1);
            int b=rope.matching(a+1);require(rope.at(b+1)==1);rope.move(a+1,x+1);
        }
    }
    out.finish();require(rope.str()==goal);
    if(q==0)return 100;
    long double low=60.L*max(0.L,(3.L*n-q)/(1.1L*n));
    return 10LL*q>=19LL*n ? low : upper_score(1.9L*n/q);
}); }
