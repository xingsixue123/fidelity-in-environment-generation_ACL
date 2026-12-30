#include "../common.hpp"
struct Node {Node*l=nullptr,*r=nullptr;unsigned pri;int v,sz=1,sum,mn;};
static unsigned seedv=712367821;
static unsigned rnd(){seedv^=seedv<<13;seedv^=seedv>>17;seedv^=seedv<<5;return seedv;}
static int size(Node*t){return t?t->sz:0;}
static int sum(Node*t){return t?t->sum:0;}
static int mn(Node*t){return t?t->mn:0;}
static void pull(Node*t){if(!t)return;t->sz=1+size(t->l)+size(t->r);t->sum=sum(t->l)+t->v+sum(t->r);t->mn=min({0,mn(t->l),sum(t->l)+t->v,sum(t->l)+t->v+mn(t->r)});}
static Node* merge(Node*a,Node*b){if(!a)return b;if(!b)return a;if(a->pri>b->pri){a->r=merge(a->r,b);pull(a);return a;}b->l=merge(a,b->l);pull(b);return b;}
static void split(Node*t,int k,Node*&a,Node*&b){if(!t){a=b=nullptr;return;}if(size(t->l)>=k){split(t->l,k,a,t->l);pull(t);b=t;}else{split(t->r,k-size(t->l)-1,t->r,b);pull(t);a=t;}}
static int at(Node*t,int k){while(t){int z=size(t->l);if(k<z)t=t->l;else if(k==z)return t->v;else{k-=z+1;t=t->r;}}return 0;}
static int firstBelow(Node*t,int threshold){
    if(!t||t->mn>threshold)return -1;
    if(t->l&&t->l->mn<=threshold)return firstBelow(t->l,threshold);
    int z=size(t->l),s=sum(t->l)+t->v;
    if(s<=threshold)return z;
    int j=firstBelow(t->r,threshold-s);return j<0?-1:z+1+j;
}
static int match(Node*&root,int x){
    if(x<0||x>=size(root)||at(root,x)!=1)return -1;
    Node *a,*b;split(root,x+1,a,b);int j=firstBelow(b,-1);root=merge(a,b);return j<0?-1:x+1+j;
}
static Node* fresh(vector<Node>&pool,int v){pool.push_back(Node());Node*t=&pool.back();t->pri=rnd();t->v=t->sum=v;t->mn=min(0,v);return t;}
static bool rearrange(Node*&root,int l,const vector<int>&cuts,const vector<int>&perm){
    int r=cuts.back();if(l<0||r>size(root)||cuts.front()!=l)return false;
    Node *pre,*mid,*post;split(root,r,mid,post);split(mid,l,pre,mid);
    vector<Node*> part(perm.size());Node*cur=mid;
    for(int i=0;i<(int)part.size()-1;i++){Node*a,*b;split(cur,cuts[i+1]-cuts[i],a,b);part[i]=a;cur=b;}
    part.back()=cur;Node*rep=nullptr;for(int i:perm)rep=merge(rep,part[i]);root=merge(merge(pre,rep),post);return true;
}
static void inorder(Node*t,string&s){if(!t)return;inorder(t->l,s);s.push_back(t->v==1?'(':')');inorder(t->r,s);}
int main(int argc,char**argv){
    if(argc!=4){points(0);return 0;}ifstream in(argv[1]);int n;string s1,s2;
    if(!(in>>n>>s1>>s2)||s1.size()!=2u*n||s2.size()!=2u*n){points(0);return 0;}
    Reader out(argv[2]);long long qq;if(!out.integer(qq)||qq<0||qq>3LL*n){points(0);return 0;}
    vector<Node> pool;pool.reserve(2*n+5);Node*root=nullptr;
    for(char c:s1)root=merge(root,fresh(pool,c=='('?1:-1));
    int ins=0,del=0;
    for(int q=0;q<qq;q++){
        long long op0,x0;if(!out.integer(op0)||!out.integer(x0)||op0<1||op0>6||x0<0||x0>size(root)){points(0);return 0;}
        int op=op0,x=x0,len=size(root);
        if(op==5){if(++ins>2){points(0);return 0;}Node*a,*b;split(root,x,a,b);root=merge(merge(merge(a,fresh(pool,1)),fresh(pool,-1)),b);continue;}
        if(op==6){if(++del>2||x+1>=len||at(root,x)!=1||at(root,x+1)!=-1){points(0);return 0;}Node*a,*b,*mid;split(root,x,a,b);split(b,2,mid,b);root=merge(a,b);continue;}
        if(x>=len||at(root,x)!=1){points(0);return 0;}
        bool ok=false;
        if(op==1){
            if(x+2<len&&at(root,x+1)==1&&at(root,x+2)==1){int c=match(root,x+1),r=match(root,x);if(c>=x+3&&r>c)ok=rearrange(root,x,{x,x+1,x+2,c+1,r+1},{0,2,1,3});}
        }else if(op==2){
            if(x+1<len&&at(root,x+1)==1){int ac=match(root,x+1);int bo=ac+1;if(bo<len&&at(root,bo)==1){int bc=match(root,bo),r=match(root,x);if(bc>bo&&r>bc)ok=rearrange(root,x,{x,bo,bo+1,bc+1,r+1},{0,2,1,3});}}
        }else if(op==3){
            int fc=match(root,x),so=fc+1,io=so+1;
            if(io<len&&at(root,so)==1&&at(root,io)==1){int ic=match(root,io),sc=match(root,so);if(ic>io&&sc>ic)ok=rearrange(root,x,{x,so,io,io+1,ic,ic+1,sc,sc+1},{1,0,3,4,2,5,6});}
        }else{
            int fc=match(root,x),so=fc+1;
            if(so<len&&at(root,so)==1){int sc=match(root,so),to=sc+1;if(to<len&&at(root,to)==1){int tc=match(root,to);if(tc>to)ok=rearrange(root,x,{x,so,so+1,tc+1},{1,0,2});}}
        }
        if(!ok){points(0);return 0;}
    }
    if(!out.done()||size(root)!=2*n){points(0);return 0;}
    string result;result.reserve(2*n);inorder(root,result);
    if(result!=s2){points(0);return 0;}
    double low=60*max(0.0,(3.0*n-qq)/(1.1*n));
    points(minscore(qq,1.9*n,low));
}
