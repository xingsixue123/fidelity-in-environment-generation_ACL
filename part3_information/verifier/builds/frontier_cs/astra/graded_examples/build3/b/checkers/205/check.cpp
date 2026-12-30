#include "common.hpp"
// An implicit treap stores the current string and its prefix-balance minima.
struct Rope {
    struct Node { int l=0,r=0,size=1,sum,low,val; uint32_t priority; };
    vector<Node> a;
    uint64_t rng=chrono::steady_clock::now().time_since_epoch().count();
    Rope(size_t capacity) {a.reserve(capacity);a.push_back({});a[0].size=0;a[0].sum=0;a[0].low=INT_MAX/4;}
    uint32_t random() {rng+=0x9e3779b97f4a7c15ull;uint64_t z=rng;z=(z^(z>>30))*0xbf58476d1ce4e5b9ull;z=(z^(z>>27))*0x94d049bb133111ebull;return (uint32_t)(z^(z>>31));}
    int make(char c) {int v=c=='('?1:-1;int t=a.size();a.push_back({0,0,1,v,v,v,random()});return t;}
    void pull(int t) {auto&v=a[t];v.size=1+a[v.l].size+a[v.r].size;v.sum=a[v.l].sum+v.val+a[v.r].sum;v.low=min({a[v.l].low,a[v.l].sum+v.val,a[v.l].sum+v.val+a[v.r].low});}
    int merge(int l,int r) {if(!l||!r)return l?l:r;if(a[l].priority>a[r].priority){a[l].r=merge(a[l].r,r);pull(l);return l;}a[r].l=merge(l,a[r].l);pull(r);return r;}
    void split(int t,int k,int& l,int& r) {if(!t){l=r=0;return;}if(a[a[t].l].size>=k){r=t;split(a[t].l,k,l,a[t].l);pull(t);}else{l=t;split(a[t].r,k-a[a[t].l].size-1,a[t].r,r);pull(t);}}
    int value(int t,int pos) {require(pos>=0&&pos<a[t].size);while(t){int s=a[a[t].l].size;if(pos<s)t=a[t].l;else if(pos==s)return a[t].val;else{pos-=s+1;t=a[t].r;}}throw Invalid();}
    int first(int t,int& skip,int& balance) {
        if(!t)return -1;
        if(skip>=a[t].size){skip-=a[t].size;return -1;}
        if(skip==0 && balance+a[t].low>0){balance+=a[t].sum;return -1;}
        int q=first(a[t].l,skip,balance),ls=a[a[t].l].size;if(q>=0)return q;
        if(skip)skip--;else{balance+=a[t].val;if(balance<=0)return ls;}
        q=first(a[t].r,skip,balance);return q<0?-1:ls+1+q;
    }
    int close(int t,int pos){require(value(t,pos)==1);int skip=pos,balance=0;int q=first(t,skip,balance);require(q>pos && balance==0);return q;}
    bool equals(int root,const string& s){vector<int> stack;size_t i=0;int t=root;while(t||!stack.empty()){while(t){stack.push_back(t);t=a[t].l;}t=stack.back();stack.pop_back();if(i>=s.size() || s[i++]!=(a[t].val==1?'(':')'))return false;t=a[t].r;}return i==s.size();}
};
double check(Reader& in,Reader& out,Reader&) {
    int n=in.bounded(1,100000);string s=in.token(2*n+1),target=in.token(2*n+1);require(s.size()==2u*n&&target.size()==2u*n);
    int Q=out.bounded(0,3*n);Rope r(2*n+6*Q+10);int root=0;for(char c:s){require(c=='('||c==')');root=r.merge(root,r.make(c));}
    int inserts=0,removes=0;
    for(int qi=0;qi<Q;qi++) {
        int op=out.bounded(1,6),x=out.bounded(0,r.a[root].size);
        int left,mid,right;
        if(op==5){require(++inserts<=2);r.split(root,x,left,right);root=r.merge(r.merge(left,r.merge(r.make('('),r.make(')'))),right);continue;}
        if(op==6){require(++removes<=2);require(r.value(root,x)==1 && r.value(root,x+1)==-1);r.split(root,x,left,mid);r.split(mid,2,mid,right);root=r.merge(left,right);continue;}
        int as,ae,bs,be,cs,ce;
        if(op==1){require(r.value(root,x)==1&&r.value(root,x+1)==1);as=x+3;ae=r.close(root,x+2);bs=ae+1;be=r.close(root,x+1);cs=be+1;ce=r.close(root,x);}
        else if(op==2){require(r.value(root,x)==1);as=x+2;ae=r.close(root,x+1);bs=ae+2;be=r.close(root,ae+1);cs=be+1;ce=r.close(root,x);}
        else if(op==3){as=x+1;ae=r.close(root,x);require(r.value(root,ae+1)==1);bs=ae+3;be=r.close(root,ae+2);cs=be+1;ce=r.close(root,ae+1);}
        else {as=x+1;ae=r.close(root,x);bs=ae+2;be=r.close(root,ae+1);cs=be+2;ce=r.close(root,be+1);}
        require(x<=as && as<=ae && ae<bs && bs<=be && be<cs && cs<=ce);
        r.split(root,x,left,mid);r.split(mid,ce-x+1,mid,right);
        int discard,A,B,C;
        r.split(mid,as-x,discard,mid);r.split(mid,ae-as,A,mid);
        r.split(mid,bs-ae,discard,mid);r.split(mid,be-bs,B,mid);
        r.split(mid,cs-be,discard,mid);r.split(mid,ce-cs,C,mid);
        int result=r.merge(r.make('('),r.make('('));result=r.merge(result,A);result=r.merge(result,r.make(')'));result=r.merge(result,B);result=r.merge(result,r.make(')'));result=r.merge(result,r.make('('));result=r.merge(result,C);result=r.merge(result,r.make(')'));
        root=r.merge(r.merge(left,result),right);
    }
    out.eof();require(r.equals(root,target));if(Q==0)return 100;
    double low=60*max(0.0,(3.0*n-Q)/(1.1*n));return low<=60?low:min(100.0,60+log(1.9*n/Q));
}
