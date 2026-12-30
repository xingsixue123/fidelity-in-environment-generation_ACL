#include "common.hpp"
// Implicit randomized treap over bracket characters. Sum/minimum prefix
// aggregates find matching brackets without scanning long substrings.
struct Rope {
    struct Node {int l=0,r=0,size=1,sum=0,mn=0,v=0;uint64_t priority=0;};
    vector<Node>t;int root=0;uint64_t state;
    Rope(int capacity):state(chrono::steady_clock::now().time_since_epoch().count()){
        t.reserve(capacity+1);t.push_back(Node{});t[0].size=0;
    }
    uint64_t random(){uint64_t z=(state+=0x9e3779b97f4a7c15ULL);z=(z^(z>>30))*0xbf58476d1ce4e5b9ULL;z=(z^(z>>27))*0x94d049bb133111ebULL;return z^(z>>31);}
    int size(int x){return t[x].size;}
    void pull(int x){auto &a=t[x];a.size=1+size(a.l)+size(a.r);a.sum=t[a.l].sum+a.v+t[a.r].sum;a.mn=min({0,t[a.l].mn,t[a.l].sum+a.v+t[a.r].mn});}
    int node(int v){Node a;a.v=a.sum=v;a.mn=min(0,v);a.priority=random();t.push_back(a);return t.size()-1;}
    int merge(int a,int b){
        if(!a||!b)return a?a:b;
        if(t[a].priority>t[b].priority){t[a].r=merge(t[a].r,b);pull(a);return a;}
        t[b].l=merge(a,t[b].l);pull(b);return b;
    }
    pair<int,int> split(int a,int k){
        if(!a)return {0,0};
        if(size(t[a].l)>=k){auto [l,r]=split(t[a].l,k);t[a].l=r;pull(a);return {l,a};}
        auto [l,r]=split(t[a].r,k-size(t[a].l)-1);t[a].r=l;pull(a);return {a,r};
    }
    int at(int p){need(p>=0&&p<size(root));int a=root;while(a){int l=size(t[a].l);if(p==l)return t[a].v;if(p<l)a=t[a].l;else {p-=l+1;a=t[a].r;}}throw Invalid();}
    int match(int p){
        need(at(p)==1);auto [a,b]=split(root,p+1);need(t[b].mn<=-1);
        int u=b,offset=0,sum=0,index=-1;
        while(u){
            int l=t[u].l;
            if(l&&sum+t[l].mn<=-1){u=l;continue;}
            sum+=t[l].sum+t[u].v;offset+=size(l);
            if(sum<=-1){index=offset;break;}
            ++offset;u=t[u].r;
        }
        root=merge(a,b);need(index>=0);return p+1+index;
    }
    void operation(int op,int x){
        if(op==5){need(x>=0&&x<=size(root));auto [a,b]=split(root,x);root=merge(merge(a,merge(node(1),node(-1))),b);return;}
        if(op==6){need(at(x)==1&&at(x+1)==-1);auto [a,b]=split(root,x);auto [drop,c]=split(b,2);(void)drop;root=merge(a,c);return;}
        int ca,cb,cc;string pattern;array<int,3>len;
        if(op==1){need(at(x)==1&&at(x+1)==1);ca=match(x+2);cb=match(x+1);cc=match(x);need(ca<cb&&cb<cc);len={ca-x-3,cb-ca-1,cc-cb-1};pattern="(((A)B)C)";}
        else if(op==2){need(at(x)==1);ca=match(x+1);cb=match(ca+1);cc=match(x);need(cb<cc);len={ca-x-2,cb-ca-2,cc-cb-1};pattern="((A)(B)C)";}
        else if(op==3){ca=match(x);need(at(ca+1)==1);cb=match(ca+2);cc=match(ca+1);need(cb<cc);len={ca-x-1,cb-ca-3,cc-cb-1};pattern="(A)((B)C)";}
        else {ca=match(x);cb=match(ca+1);cc=match(cb+1);len={ca-x-1,cb-ca-2,cc-cb-2};pattern="(A)(B)(C)";}
        for(int v:len)need(v>=0);
        auto [before,rest]=split(root,x);auto [body,after]=split(rest,cc-x+1);
        array<int,3>parts{};array<int,6>brackets{};int j=0;
        for(char c:pattern){
            bool block=c>='A'&&c<='C';auto [head,tail]=split(body,block?len[c-'A']:1);body=tail;
            if(block)parts[c-'A']=head;else brackets[j++]=head;
        }
        need(!body);int result=0;j=0;
        for(char c:string("((A)B)(C)")){
            int part;
            if(c>='A'&&c<='C')part=parts[c-'A'];
            else {part=brackets[j++];need(part&&size(part)==1);t[part].v=c=='('?1:-1;pull(part);}
            result=merge(result,part);
        }
        root=merge(merge(before,result),after);
    }
    string str(){string s;s.reserve(size(root));vector<int>st;int u=root;while(u||!st.empty()){while(u){st.push_back(u);u=t[u].l;}u=st.back();st.pop_back();s+=t[u].v==1?'(':')';u=t[u].r;}return s;}
};
int main(int argc,char**argv){return checked(argc,[&](){
    ifstream in(argv[1]);int n;string s,target;need(bool(in>>n>>s>>target));
    Reader out(argv[2]);int q=out.integer(0,3LL*n);Rope rope(2*n+4);
    for(char c:s)rope.root=rope.merge(rope.root,rope.node(c=='('?1:-1));
    int inserts=0,removes=0;
    for(int i=0;i<q;i++){
        int op=out.integer(1,6),x=out.integer(0,rope.size(rope.root));
        if(op==5)need(++inserts<=2);
        if(op==6)need(++removes<=2);
        rope.operation(op,x);
    }
    out.finish();need(rope.str()==target);
    if(q==0)return 100.0;
    double low=60*max(0.0,(3.0*n-q)/(1.1*n));
    return low<=60?low:min(100.0,60+log(1.9*n/q));
});}
