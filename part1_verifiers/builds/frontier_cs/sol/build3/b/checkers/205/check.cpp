#include <bits/stdc++.h>
using namespace std;
struct Node {int l=0,r=0,sz=1,sum=0,mn=0,v=0; unsigned pr=0;};
vector<Node> a(1);
int root=0;
mt19937 rng(2054187);
int sizeOf(int t){return t?a[t].sz:0;}
int sumOf(int t){return t?a[t].sum:0;}
void pull(int t){
    int l=a[t].l,r=a[t].r;
    a[t].sz=1+sizeOf(l)+sizeOf(r);
    a[t].sum=sumOf(l)+a[t].v+sumOf(r);
    int m=sumOf(l)+a[t].v;
    if(l) m=min(m,a[l].mn);
    if(r) m=min(m,sumOf(l)+a[t].v+a[r].mn);
    a[t].mn=m;
}
int makeNode(char c){
    Node z;z.v=c=='('?1:-1;z.sum=z.mn=z.v;z.pr=rng();a.push_back(z);return (int)a.size()-1;
}
int merge(int l,int r){
    if(!l)return r;if(!r)return l;
    if(a[l].pr<a[r].pr){a[l].r=merge(a[l].r,r);pull(l);return l;}
    a[r].l=merge(l,a[r].l);pull(r);return r;
}
void split(int t,int k,int &l,int &r){
    if(!t){l=r=0;return;}
    if(sizeOf(a[t].l)>=k){split(a[t].l,k,l,a[t].l);r=t;pull(r);}
    else {split(a[t].r,k-sizeOf(a[t].l)-1,a[t].r,r);l=t;pull(l);}
}
int at(int t,int k){
    while(t){int ls=sizeOf(a[t].l);if(k<ls)t=a[t].l;else if(k==ls)return a[t].v;else{k-=ls+1;t=a[t].r;}}
    return 0;
}
int firstZero(int t,int pref){
    int l=a[t].l,r=a[t].r;
    if(l&&pref+a[l].mn<=0)return firstZero(l,pref);
    pref+=sumOf(l);
    if(pref+a[t].v<=0)return sizeOf(l);
    if(!r||pref+a[t].v+a[r].mn>0)return -1;
    return sizeOf(l)+1+firstZero(r,pref+a[t].v);
}
int matchAt(int pos){
    if(pos<0||pos>=sizeOf(root)||at(root,pos)!=1)return -1;
    int l,r;split(root,pos,l,r);
    int k=firstZero(r,0);root=merge(l,r);
    return k<0?-1:pos+k;
}
void moveNode(int from,int to){
    int l,b,c,d;split(root,from,l,b);split(b,1,c,d);root=merge(l,d);
    int ins=to>from?to-1:to;
    split(root,ins,l,d);root=merge(merge(l,c),d);
}
void insertPair(int pos){int l,r;split(root,pos,l,r);root=merge(merge(merge(l,makeNode('(')),makeNode(')')),r);}
void erasePair(int pos){int l,b,c,r;split(root,pos,l,b);split(b,2,c,r);root=merge(l,r);}
void collect(int t,string &s){if(!t)return;collect(a[t].l,s);s.push_back(a[t].v==1?'(':')');collect(a[t].r,s);}
int main(int argc,char**argv){
    double points=0;
    try {
        if(argc<3||filesystem::file_size(argv[2])>32000000)throw 1;
        ifstream in(argv[1]),out(argv[2]);
        int n;string s1,s2; if(!(in>>n>>s1>>s2)||int(s1.size())!=2*n||int(s2.size())!=2*n)throw 1;
        a.reserve(2*n+5);for(char c:s1)root=merge(root,makeNode(c));
        int Q;if(!(out>>Q)||Q<0||Q>3*n)throw 1;
        int ins=0,del=0;
        for(int k=0;k<Q;k++){
            int op,x;if(!(out>>op>>x)||op<1||op>6)throw 1;
            int len=sizeOf(root);
            if(op==5){if(x<0||x>len||++ins>2)throw 1;insertPair(x);continue;}
            if(op==6){if(x<0||x+1>=len||++del>2||at(root,x)!=1||matchAt(x)!=x+1)throw 1;erasePair(x);continue;}
            if(x<0||x>=len||at(root,x)!=1)throw 1;
            int t,u,v;
            if(op==1){
                if(x+2>=len||at(root,x+1)!=1||at(root,x+2)!=1)throw 1;
                t=matchAt(x+2);u=matchAt(x+1);v=matchAt(x);
                if(t<0||u<=t||v<=u)throw 1;
                moveNode(x+2,u+1);
            }else if(op==2){
                if(x+1>=len||at(root,x+1)!=1)throw 1;
                t=matchAt(x+1);v=matchAt(x);
                if(t<0||t+1>=len||at(root,t+1)!=1)throw 1;
                u=matchAt(t+1);if(u<0||u>=v)throw 1;
                moveNode(t+1,u+1);
            }else if(op==3){
                t=matchAt(x);
                if(t<0||t+2>=len||at(root,t+1)!=1||at(root,t+2)!=1)throw 1;
                u=matchAt(t+2);v=matchAt(t+1);
                if(u<0||v<=u)throw 1;
                moveNode(t+2,u+1);moveNode(t+1,x);
            }else {
                t=matchAt(x);
                if(t<0||t+1>=len||at(root,t+1)!=1)throw 1;
                u=matchAt(t+1);
                if(u<0||u+1>=len||at(root,u+1)!=1)throw 1;
                v=matchAt(u+1);if(v<0)throw 1;
                moveNode(t+1,x);
            }
        }
        string extra;if(out>>extra)throw 1;
        string final;final.reserve(2*n);collect(root,final);
        if(final!=s2)throw 1;
        if(Q==0)points=100;
        else {double low=60*max(0.0,(3.0*n-Q)/(1.1*n));
            points=low<=60?low:min(100.0,60+log(1.9*n/Q));}
    }catch(...){points=0;}
    cout<<fixed<<setprecision(12)<<"POINTS "<<points<<'\n';
}
