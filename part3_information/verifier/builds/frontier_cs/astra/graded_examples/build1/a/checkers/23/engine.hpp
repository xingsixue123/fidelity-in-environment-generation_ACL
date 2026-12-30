#pragma once
#include "common.hpp"
struct Rule{string a,b;bool ret;};
struct ABMachine{
    static constexpr int INF=1000000;
    vector<Rule> rules;vector<int>lookup;int empty=INF;clock_t started=clock();
    struct N{int l=0,r=0,p=0,sz=1,prev=0,next=0,rule=INF,best=INF;unsigned pri=0;unsigned char ch=0;};
    vector<N>nodes;vector<int>freeIds;int root=0,head=0,tail=0;unsigned rng=123456789;
    ABMachine(vector<Rule> r):rules(move(r)),lookup(1<<21,INF){
        for(int i=0;i<(int)rules.size();i++){
            int code=0;for(unsigned char c:rules[i].a)code=(code<<7)|c;
            if(code)lookup[code]=min(lookup[code],i);else empty=min(empty,i);
        }
    }
    int size(int x){return x?nodes[x].sz:0;}
    int best(int x){return x?nodes[x].best:INF;}
    void pull(int x){N&n=nodes[x];n.sz=1+size(n.l)+size(n.r);n.best=min({n.rule,best(n.l),best(n.r)});if(n.l)nodes[n.l].p=x;if(n.r)nodes[n.r].p=x;}
    int alloc(unsigned char c){int id;if(freeIds.empty()){id=nodes.size();nodes.push_back(N{});}else{id=freeIds.back();freeIds.pop_back();nodes[id]=N{};}nodes[id].ch=c;rng^=rng<<13;rng^=rng>>17;rng^=rng<<5;nodes[id].pri=rng;return id;}
    int merge(int a,int b){if(!a){if(b)nodes[b].p=0;return b;}if(!b){nodes[a].p=0;return a;}
        if(nodes[a].pri<nodes[b].pri){int r=merge(nodes[a].r,b);nodes[a].r=r;pull(a);nodes[a].p=0;return a;}
        int l=merge(a,nodes[b].l);nodes[b].l=l;pull(b);nodes[b].p=0;return b;
    }
    pair<int,int>split(int x,int k){if(!x)return {0,0};
        if(size(nodes[x].l)>=k){auto [a,b]=split(nodes[x].l,k);nodes[x].l=b;pull(x);nodes[x].p=0;if(a)nodes[a].p=0;return {a,x};}
        auto [a,b]=split(nodes[x].r,k-size(nodes[x].l)-1);nodes[x].r=a;pull(x);nodes[x].p=0;if(b)nodes[b].p=0;return {x,b};
    }
    int rank(int x){int r=size(nodes[x].l);while(nodes[x].p){int p=nodes[x].p;if(nodes[p].r==x)r+=size(nodes[p].l)+1;x=p;}return r;}
    void refresh(int x){if(!x)return;int code=0,r=INF,y=x;for(int j=0;j<3&&y;j++,y=nodes[y].next){code=(code<<7)|nodes[y].ch;r=min(r,lookup[code]);}nodes[x].rule=r;for(int y=x;y;y=nodes[y].p)pull(y);}
    void init(const string&s){nodes.clear();nodes.reserve(4*s.size()+40);nodes.push_back(N{});freeIds.clear();root=head=tail=0;rng=123456789;for(unsigned char c:s){int x=alloc(c);if(!head)head=x;nodes[x].prev=tail;if(tail)nodes[tail].next=x;tail=x;root=merge(root,x);}for(int x=tail;x;x=nodes[x].prev)refresh(x);}
    pair<bool,int>run(const string&s,char answer){
        init(s);int C=max(2*int(s.size())*int(s.size()),50),steps=0,maxlen=4*s.size()+20;
        while(true){int r=min(empty,best(root));if(r==INF){bool ok=size(root)==1&&nodes[head].ch==answer;return {ok,steps};}
            if(steps==2*C)return {false,steps};++steps;
            if((steps&8191)==0)require(double(clock()-started)/CLOCKS_PER_SEC<8.0);
            const auto&rule=rules[r];if(rule.ret)return {rule.b==string(1,answer),steps};
            int len=rule.a.size(),target=head,pos=0;
            if(len){int x=root;while(x){if(best(nodes[x].l)==r){x=nodes[x].l;continue;}if(nodes[x].rule==r){target=x;break;}x=nodes[x].r;}pos=rank(target);}
            int prev=target?nodes[target].prev:0,next=target;vector<int>removed;
            for(int i=0;i<len;i++){removed.push_back(next);next=nodes[next].next;}
            if(size(root)-len+int(rule.b.size())>maxlen)return {false,steps};
            auto [a,b]=split(root,pos);auto [mid,c]=split(b,len);(void)mid;
            for(int x:removed)freeIds.push_back(x);
            int insert=0,first=0,last=prev;vector<int>changed;
            for(unsigned char ch:rule.b){int x=alloc(ch);if(!first)first=x;nodes[x].prev=last;if(last)nodes[last].next=x;last=x;insert=merge(insert,x);changed.push_back(x);}
            int after=first?first:next;if(prev)nodes[prev].next=after;else head=after;
            if(last)nodes[last].next=next;if(next)nodes[next].prev=last;else tail=last;
            root=merge(a,merge(insert,c));
            for(int x:changed)refresh(x);refresh(prev);if(prev)refresh(nodes[prev].prev);
        }
    }
};
inline vector<Rule>readProgram(const char*path){
    Reader out(path,20000);vector<Rule>rules;string line;
    while(out.line(line,32)){
        // Empty presentation lines are harmless; whitespace inside an instruction is not.
        if(line.empty())continue;require(rules.size()<1000);size_t p=line.find('=');require(p!=string::npos&&line.find('=',p+1)==string::npos);
        Rule r{line.substr(0,p),line.substr(p+1),false};if(r.b.rfind("(return)",0)==0){r.ret=true;r.b.erase(0,8);}
        require(r.a.size()<=3&&r.b.size()<=3);for(auto&s:{r.a,r.b})for(unsigned char c:s)require((c>='a'&&c<='z')||(c>='A'&&c<='Z')||(c>='0'&&c<='9'));
        rules.push_back(r);
    }
    return rules;
}
