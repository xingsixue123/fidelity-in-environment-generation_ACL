#include <bits/stdc++.h>
using namespace std;
struct Reader{FILE*f;Reader(const char*p){f=fopen(p,"rb");}bool token(string&s){s.clear();if(!f)return false;int c;do c=fgetc(f);while(c!=EOF&&isspace(c));if(c==EOF)return false;do{if(s.size()>=1048576)return true;s+=char(c);c=fgetc(f);}while(c!=EOF&&!isspace(c));return true;}};
bool integer(Reader&in,long long&v){string s;if(!in.token(s))return false;size_t p=0;bool neg=false;if(s[p]=='-'){neg=true;if(++p==s.size())return false;}if(s[p]=='0'&&p+1<s.size())return false;unsigned long long x=0,lim=neg?9223372036854775808ULL:9223372036854775807ULL;for(;p<s.size();++p){if(s[p]<'0'||s[p]>'9')return false;unsigned d=s[p]-'0';if(x>(lim-d)/10)return false;x=x*10+d;}if(neg&&x==0)return false;v=neg?(x==9223372036854775808ULL?LLONG_MIN:-(long long)x):(long long)x;return true;}
struct Node{
    char c;uint32_t priority;int sz,sum,mn;Node*l,*r;
    Node(char ch,uint32_t p):c(ch),priority(p),sz(1),sum(ch=='('?1:-1),mn(min(0,sum)),l(nullptr),r(nullptr){}
};
int sz(Node*t){return t?t->sz:0;}int sum(Node*t){return t?t->sum:0;}int mn(Node*t){return t?t->mn:0;}
void pull(Node*t){if(!t)return;t->sz=1+sz(t->l)+sz(t->r);t->sum=sum(t->l)+(t->c=='('?1:-1)+sum(t->r);int v=t->c=='('?1:-1;t->mn=min({0,mn(t->l),sum(t->l)+v,sum(t->l)+v+mn(t->r)});}
Node*merge(Node*a,Node*b){if(!a)return b;if(!b)return a;if(a->priority>b->priority){a->r=merge(a->r,b);pull(a);return a;}b->l=merge(a,b->l);pull(b);return b;}
void split(Node*t,int k,Node*&a,Node*&b){if(!t){a=b=nullptr;return;}if(sz(t->l)>=k){split(t->l,k,a,t->l);b=t;pull(b);}else{split(t->r,k-sz(t->l)-1,t->r,b);a=t;pull(a);}}
uint32_t rngstate=123456789;uint32_t rnd(){rngstate^=rngstate<<13;rngstate^=rngstate>>17;rngstate^=rngstate<<5;return rngstate;}
char at(Node*t,int k){while(true){int z=sz(t->l);if(k<z)t=t->l;else if(k==z)return t->c;else{k-=z+1;t=t->r;}}}
int firstPrefix(Node*t,int acc,int target,int base){
    if(!t)return -1;
    if(t->l&&acc+mn(t->l)<=target)return firstPrefix(t->l,acc,target,base);
    int left=sz(t->l),cur=acc+sum(t->l)+(t->c=='('?1:-1);
    if(cur==target)return base+left;
    return firstPrefix(t->r,cur,target,base+left+1);
}
int closeFor(Node*&root,int open){
    if(open<0||open>=sz(root)||at(root,open)!='(')return -1;
    Node*a,*b;split(root,open+1,a,b);int p=firstPrefix(b,0,-1,0);root=merge(a,b);return p<0?-1:open+1+p;
}
void destroy(Node*t){if(!t)return;destroy(t->l);destroy(t->r);delete t;}
void flatten(Node*t,string&s){if(!t)return;flatten(t->l,s);s+=t->c;flatten(t->r,s);}
Node*join(initializer_list<Node*>parts){Node*r=nullptr;for(Node*t:parts)r=merge(r,t);return r;}
bool transform(Node*&root,int op,int x){
    int length=sz(root);
    if(op==5){if(x<0||x>length)return false;Node*a,*b;split(root,x,a,b);root=join({a,new Node('(',rnd()),new Node(')',rnd()),b});return true;}
    if(op==6){if(x<0||x+2>length||at(root,x)!='('||at(root,x+1)!=')')return false;Node*a,*b,*c,*d;split(root,x,a,b);split(b,2,c,d);destroy(c);root=merge(a,d);return true;}
    if(op<1||op>4||x<0||x>=length||at(root,x)!='(')return false;
    int aL,aR,bL,bR,cL,cR,end;
    if(op==1){
        if(x+2>=length||at(root,x+1)!='('||at(root,x+2)!='(')return false;
        int ac=closeFor(root,x+2),bc=closeFor(root,x+1);end=closeFor(root,x);
        if(ac<0||bc<=ac||end<=bc)return false;
        aL=x+3;aR=ac;bL=ac+1;bR=bc;cL=bc+1;cR=end;
    }else if(op==2){
        if(x+2>=length||at(root,x+1)!='('||at(root,x+2)!='(')return false;
        int ac=closeFor(root,x+2);if(ac<0||ac+1>=length||at(root,ac+1)!='(')return false;
        int bc=closeFor(root,ac+1),fc=closeFor(root,x+1);end=closeFor(root,x);
        if(bc<0||fc<=bc||end<=fc)return false;
        aL=x+3;aR=ac;bL=ac+2;bR=bc;cL=fc+1;cR=end;
    }else if(op==3){
        int ac=closeFor(root,x);if(ac<0||ac+2>=length||at(root,ac+1)!='('||at(root,ac+2)!='(')return false;
        int bc=closeFor(root,ac+2);end=closeFor(root,ac+1);if(bc<0||end<=bc)return false;
        aL=x+1;aR=ac;bL=ac+3;bR=bc;cL=bc+1;cR=end;
    }else{
        int ac=closeFor(root,x);if(ac<0||ac+1>=length||at(root,ac+1)!='(')return false;
        int bc=closeFor(root,ac+1);if(bc<0||bc+1>=length||at(root,bc+1)!='(')return false;
        end=closeFor(root,bc+1);if(end<0)return false;
        aL=x+1;aR=ac;bL=ac+2;bR=bc;cL=bc+2;cR=end;
    }
    Node*prefix,*source,*suffix,*work,*preA,*A,*between,*B,*between2,*C,*discard;
    split(root,x,prefix,work);split(work,end-x+1,source,suffix);
    split(source,aL-x,preA,work);split(work,aR-aL,A,work);
    split(work,bL-aR,between,source);split(source,bR-bL,B,work);
    split(work,cL-bR,between2,source);split(source,cR-cL,C,discard);
    destroy(preA);destroy(between);destroy(between2);destroy(discard);
    root=join({prefix,new Node('(',rnd()),new Node('(',rnd()),A,new Node(')',rnd()),B,new Node(')',rnd()),new Node('(',rnd()),C,new Node(')',rnd()),suffix});
    return true;
}
int main(int argc,char**argv){
    if(argc<3){puts("POINTS 0");return 0;}Reader in(argv[1]),out(argv[2]);long long n,q;if(!integer(in,n)){puts("POINTS 0");return 0;}
    string initial,target,extra;if(!in.token(initial)||!in.token(target)||(long long)initial.size()!=2*n||(long long)target.size()!=2*n){puts("POINTS 0");return 0;}
    Node*root=nullptr;for(char c:initial)root=merge(root,new Node(c,rnd()));
    if(!integer(out,q)||q<0||q>3*n){puts("POINTS 0");return 0;}vector<pair<int,int>>ops(q);int inserts=0,removes=0;
    for(auto&e:ops){long long op,x;if(!integer(out,op)||!integer(out,x)||op<1||op>6){puts("POINTS 0");return 0;}e={op,x};inserts+=op==5;removes+=op==6;}
    if(out.token(extra)||inserts>2||removes>2){puts("POINTS 0");return 0;}
    for(auto [op,x]:ops)if(!transform(root,op,x)){puts("POINTS 0");return 0;}
    string result;result.reserve(sz(root));flatten(root,result);if(result!=target){puts("POINTS 0");return 0;}
    double points;if(q==0)points=100;else{double low=60*max(0.0,(3.0*n-q)/(1.1*n));points=low<=60?low:min(100.0,60+log(1.9*n/q));}printf("POINTS %.10f\n",points);
}
