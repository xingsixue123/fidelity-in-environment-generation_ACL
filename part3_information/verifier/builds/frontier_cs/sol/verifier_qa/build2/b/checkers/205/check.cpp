#include "common.hpp"
struct Node {Node *l=nullptr,*r=nullptr;uint32_t pri;int sz=1,sum,mn;char c;};
static uint32_t seed=712367821;
static uint32_t rng(){seed^=seed<<13;seed^=seed>>17;seed^=seed<<5;return seed;}
static vector<Node> pool;
static Node* make(char c){pool.push_back({nullptr,nullptr,rng(),1,c=='('?1:-1,c=='('?1:-1,c});return &pool.back();}
static int size(Node*t){return t?t->sz:0;}
static int sum(Node*t){return t?t->sum:0;}
static void pull(Node*t){
    t->sz=1+size(t->l)+size(t->r);
    int val=t->c=='('?1:-1;
    t->sum=sum(t->l)+val+sum(t->r);
    t->mn=sum(t->l)+val;
    if(t->l)t->mn=min(t->mn,t->l->mn);
    if(t->r)t->mn=min(t->mn,sum(t->l)+val+t->r->mn);
}
static Node* merge(Node*a,Node*b){
    if(!a)return b;if(!b)return a;
    if(a->pri>b->pri){a->r=merge(a->r,b);pull(a);return a;}
    b->l=merge(a,b->l);pull(b);return b;
}
static void split(Node*t,int k,Node*&a,Node*&b){
    if(!t){a=b=nullptr;return;}
    if(size(t->l)>=k){split(t->l,k,a,t->l);b=t;pull(b);}
    else{split(t->r,k-size(t->l)-1,t->r,b);a=t;pull(a);}
}
static char at(Node*t,int k){
    if(k<0||k>=size(t))return 0;
    while(t){int z=size(t->l);if(k<z)t=t->l;else if(k==z)return t->c;else{k-=z+1;t=t->r;}}
    return 0;
}
static int firstzero(Node*t,int acc=0){
    if(!t)return -1;
    if(t->l&&acc+t->l->mn<=0)return firstzero(t->l,acc);
    acc+=sum(t->l);
    if(acc+(t->c=='('?1:-1)<=0)return size(t->l);
    int z=firstzero(t->r,acc+(t->c=='('?1:-1));
    return z<0?-1:size(t->l)+1+z;
}
static int match(Node*&root,int x){
    if(at(root,x)!='(')return -1;
    Node *a,*b;split(root,x,a,b);int z=firstzero(b);root=merge(a,b);
    return z<0?-1:x+z;
}
static Node* extract(Node*&rest,int l,int r,int&prev){
    Node *discard,*tmp,*out,*next;
    split(rest,l-prev,discard,tmp);split(tmp,r-l,out,next);
    rest=next;prev=r;return out;
}
static bool apply(Node*&root,int op,int x){
    int len=size(root);
    if(op==5){if(x<0||x>len)return false;Node *a,*b;split(root,x,a,b);root=merge(merge(merge(a,make('(')),make(')')),b);return true;}
    if(op==6){if(x<0||x+1>=len||at(root,x)!='('||at(root,x+1)!=')')return false;Node *a,*b,*drop,*c;split(root,x,a,b);split(b,2,drop,c);root=merge(a,c);return true;}
    if(op<1||op>4||x<0||x>=len||at(root,x)!='(')return false;
    int al,ar,bl,br,cl,cr,end;
    if(op==1){
        if(at(root,x+1)!='('||at(root,x+2)!='(')return false;
        int a=match(root,x+2),b=match(root,x+1),c=match(root,x);
        if(a<0||b<=a||c<=b)return false;
        al=x+3;ar=a;bl=a+1;br=b;cl=b+1;cr=c;end=c+1;
    }else if(op==2){
        if(at(root,x+1)!='(')return false;
        int a=match(root,x+1);if(a<0||at(root,a+1)!='(')return false;
        int b=match(root,a+1),c=match(root,x);
        if(b<0||c<=b)return false;
        al=x+2;ar=a;bl=a+2;br=b;cl=b+1;cr=c;end=c+1;
    }else if(op==3){
        int a=match(root,x);if(a<0||at(root,a+1)!='('||at(root,a+2)!='(')return false;
        int b=match(root,a+2),c=match(root,a+1);
        if(b<0||c<=b)return false;
        al=x+1;ar=a;bl=a+3;br=b;cl=b+1;cr=c;end=c+1;
    }else{
        int a=match(root,x);if(a<0||at(root,a+1)!='(')return false;
        int b=match(root,a+1);if(b<0||at(root,b+1)!='(')return false;
        int c=match(root,b+1);if(c<0)return false;
        al=x+1;ar=a;bl=a+2;br=b;cl=b+2;cr=c;end=c+1;
    }
    Node *before,*body,*after,*tmp;split(root,x,before,tmp);split(tmp,end-x,body,after);
    int prev=0;Node *A=extract(body,al-x,ar-x,prev),*B=extract(body,bl-x,br-x,prev),*C=extract(body,cl-x,cr-x,prev);
    Node *mid=make('(');mid=merge(mid,make('('));mid=merge(mid,A);mid=merge(mid,make(')'));
    mid=merge(mid,B);mid=merge(mid,make(')'));mid=merge(mid,make('('));mid=merge(mid,C);mid=merge(mid,make(')'));
    root=merge(merge(before,mid),after);return true;
}
static string as_string(Node*root){
    string s;s.reserve(size(root));vector<Node*>st;Node*p=root;
    while(p||!st.empty()){while(p){st.push_back(p);p=p->l;}p=st.back();st.pop_back();s.push_back(p->c);p=p->r;}
    return s;
}
int main(int argc,char**argv){
    if(argc<3){points(0);return 0;}ifstream f(argv[1]);int n;string s1,s2;f>>n>>s1>>s2;
    Tokens t(argv[2]);long long q;if(!t.integer(q)||q<0||q>3LL*n){points(0);return 0;}
    pool.reserve(s1.size()+6*q+16);Node *root=nullptr;
    for(char c:s1)root=merge(root,make(c));
    int n5=0,n6=0;
    for(int i=0;i<q;i++){
        long long op,x;if(!t.integer(op)||!t.integer(x)||op<1||op>6||x<0||x>size(root)){points(0);return 0;}
        if(op==5&&++n5>2){points(0);return 0;}
        if(op==6&&++n6>2){points(0);return 0;}
        if(!apply(root,op,x)){points(0);return 0;}
    }
    if(!t.end()||as_string(root)!=s2){points(0);return 0;}
    if(q==0){points(100);return 0;}
    double low=60*max(0.,(3.*n-q)/(1.1*n));
    points(low<=60?low:min(100.,60+log(1.9*n/q)));
}
