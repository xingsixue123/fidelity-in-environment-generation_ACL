#include "../common.hpp"
struct Node {
    Node *l=nullptr,*r=nullptr;
    int sz=1,sum=0,mn=0,v=0;
    unsigned pr=0;
};
static vector<Node> pool;
static int used=0;
static unsigned seed=712367821;
unsigned rnd(){seed^=seed<<13;seed^=seed>>17;seed^=seed<<5;return seed;}
Node* fresh(int v){Node*t=&pool[used++];*t=Node();t->v=v;t->sum=v;t->mn=v;t->pr=rnd();return t;}
int sz(Node*t){return t?t->sz:0;}
int sum(Node*t){return t?t->sum:0;}
int mn(Node*t){return t?t->mn:INT_MAX/4;}
void pull(Node*t){if(!t)return;t->sz=1+sz(t->l)+sz(t->r);
    t->sum=sum(t->l)+t->v+sum(t->r);
    t->mn=min({mn(t->l),sum(t->l)+t->v,sum(t->l)+t->v+mn(t->r)});
}
Node* merge(Node*a,Node*b){if(!a)return b;if(!b)return a;
    if(a->pr<b->pr){a->r=merge(a->r,b);pull(a);return a;}
    b->l=merge(a,b->l);pull(b);return b;
}
void split(Node*t,int k,Node*&a,Node*&b){if(!t){a=b=nullptr;return;}
    if(sz(t->l)>=k){split(t->l,k,a,t->l);b=t;pull(b);}
    else{split(t->r,k-sz(t->l)-1,t->r,b);a=t;pull(a);}
}
int at(Node*t,int p){if(p<0||p>=sz(t))return 0;
    while(t){int z=sz(t->l);if(p<z)t=t->l;else if(p==z)return t->v;else p-=z+1,t=t->r;}
    return 0;
}
int findClose(Node*t,int start,int offset,int &bal){if(!t||offset+sz(t)<=start)return -1;
    if(offset>=start&&bal+t->mn>0){bal+=t->sum;return -1;}
    int z=findClose(t->l,start,offset,bal);if(z>=0)return z;
    int pos=offset+sz(t->l);
    if(pos>=start){bal+=t->v;if(bal==0)return pos;}
    return findClose(t->r,start,pos+1,bal);
}
int closeAt(Node*t,int p){if(at(t,p)!=1)return -1;int bal=0;return findClose(t,p,0,bal);}
struct Range{int l,r;};
bool rewrite(Node*&root,int op,int x){
    int a0=x,a1=-1,a2=-1,c0=-1,c1=-1,c2=-1;
    Range A,B,C;
    if(op==1){
        if(at(root,x)!=1||at(root,x+1)!=1||at(root,x+2)!=1)return false;
        a1=x+1;a2=x+2;c2=closeAt(root,a2);c1=closeAt(root,a1);c0=closeAt(root,a0);
        if(c2<0||c1<=c2||c0<=c1)return false;
        A={a2+1,c2};B={c2+1,c1};C={c1+1,c0};
    }else if(op==2){
        if(at(root,x)!=1||at(root,x+1)!=1)return false;
        a1=x+1;c1=closeAt(root,a1);a2=c1+1;
        if(c1<0||at(root,a2)!=1)return false;
        c2=closeAt(root,a2);c0=closeAt(root,a0);
        if(c2<0||c0<=c2)return false;
        A={a1+1,c1};B={a2+1,c2};C={c2+1,c0};
    }else if(op==3){
        if(at(root,x)!=1)return false;
        c0=closeAt(root,a0);a1=c0+1;a2=a1+1;
        if(c0<0||at(root,a1)!=1||at(root,a2)!=1)return false;
        c2=closeAt(root,a2);c1=closeAt(root,a1);
        if(c2<0||c1<=c2)return false;
        A={a0+1,c0};B={a2+1,c2};C={c2+1,c1};
    }else if(op==4){
        if(at(root,x)!=1)return false;
        c0=closeAt(root,a0);a1=c0+1;
        if(c0<0||at(root,a1)!=1)return false;
        c1=closeAt(root,a1);a2=c1+1;
        if(c1<0||at(root,a2)!=1)return false;
        c2=closeAt(root,a2);if(c2<0)return false;
        A={a0+1,c0};B={a1+1,c1};C={a2+1,c2};
    }else return false;
    int end=max({c0,c1,c2})+1;
    Node *pre,*pat,*post,*tail;
    split(root,x,pre,tail);split(tail,end-x,pat,post);
    Node* pieces[3]={};Range ranges[3]={A,B,C};int cur=x;
    for(int i=0;i<3;i++){
        Node*junk;split(pat,ranges[i].l-cur,junk,tail);pat=tail;
        split(pat,ranges[i].r-ranges[i].l,pieces[i],tail);pat=tail;cur=ranges[i].r;
    }
    Node* middle=nullptr;
    middle=merge(middle,fresh(1));middle=merge(middle,fresh(1));
    middle=merge(middle,pieces[0]);middle=merge(middle,fresh(-1));
    middle=merge(middle,pieces[1]);middle=merge(middle,fresh(-1));
    middle=merge(middle,fresh(1));middle=merge(middle,pieces[2]);
    middle=merge(middle,fresh(-1));
    root=merge(merge(pre,middle),post);return true;
}
void collect(Node*t,string &s){if(!t)return;collect(t->l,s);s+=t->v==1?'(':')';collect(t->r,s);}
int main(int argc,char**argv){try{
    if(argc!=4)return report(0);Scan in(argv[1],1'000'000),out(argv[2],8'000'000);
    int n=in.integer();string s1(in.token()),s2(in.token());if((int)s1.size()!=2*n||(int)s2.size()!=2*n)return report(0);
    int q=out.integer();if(q<0||q>3*n)return report(0);
    pool.resize(2*n+6*q+10);used=0;Node*root=nullptr;
    for(char c:s1)root=merge(root,fresh(c=='('?1:-1));
    int count5=0,count6=0;
    for(int i=0;i<q;i++){
        int op=out.integer(),x=out.integer();int len=sz(root);
        if(op>=1&&op<=4){if(x<0||x>=len||!rewrite(root,op,x))return report(0);}
        else if(op==5){if(++count5>2||x<0||x>len)return report(0);
            Node *a,*b;split(root,x,a,b);root=merge(merge(merge(a,fresh(1)),fresh(-1)),b);
        }else if(op==6){if(++count6>2||x<0||x+1>=len||at(root,x)!=1||at(root,x+1)!=-1)return report(0);
            Node *a,*b,*junk,*c;split(root,x,a,b);split(b,2,junk,c);root=merge(a,c);
        }else return report(0);
    }
    out.end();if(sz(root)!=2*n)return report(0);string got;got.reserve(2*n);collect(root,got);
    if(got!=s2)return report(0);
    if(q==0)return report(100);
    double low=60*max(0.0,(3.0*n-q)/(1.1*n));return report(minScore(q,1.9*n,low));
}catch(...){return report(0);}}
