#include <bits/stdc++.h>
using namespace std;

struct Node {
    char c;
    int sz;
    int sum;
    int mn;
    uint32_t pri;
    Node *l, *r;
};
static uint64_t rngState = 88172645463325252ULL;
static uint32_t rnd(){ rngState^=rngState<<7; rngState^=rngState>>9; return (uint32_t)(rngState>>16); }
static int val(char c){ return c=='('?1:-1; }
static int sz(Node* t){ return t?t->sz:0; }
static int sumOf(Node* t){ return t?t->sum:0; }
static const int INF=1000000000;
static void pull(Node* t){
    if(!t) return;
    t->sz=1+sz(t->l)+sz(t->r);
    t->sum=val(t->c)+sumOf(t->l)+sumOf(t->r);
    int best=INF, base=0;
    if(t->l){ best=min(best,t->l->mn); base=t->l->sum; }
    best=min(best, base+val(t->c));
    if(t->r) best=min(best, base+val(t->c)+t->r->mn);
    t->mn=best;
}
static Node* newNode(char c){ Node* t=new Node(); t->c=c; t->sz=1; t->sum=val(c); t->mn=val(c); t->pri=rnd(); t->l=t->r=nullptr; return t; }
static void split(Node* t,int k,Node*& a,Node*& b){
    if(!t){a=b=nullptr;return;}
    int ls=sz(t->l);
    if(k<=ls){ split(t->l,k,a,t->l); b=t; pull(b); }
    else { split(t->r,k-ls-1,t->r,b); a=t; pull(a); }
}
static Node* merge(Node* a,Node* b){
    if(!a)return b; if(!b)return a;
    if(a->pri>b->pri){ a->r=merge(a->r,b); pull(a); return a; }
    else { b->l=merge(a,b->l); pull(b); return b; }
}
static char charAt(Node* t,int idx){
    while(t){ int ls=sz(t->l); if(idx<ls)t=t->l; else if(idx==ls)return t->c; else {idx-=ls+1;t=t->r;} }
    return 0;
}
static long long findLe(Node* t,long long acc,long long target){
    if(!t) return -1;
    if(t->l){
        if(acc + (long long)t->l->mn <= target) return findLe(t->l,acc,target);
        acc += t->l->sum;
    }
    if(acc + val(t->c) <= target) return (long long)sz(t->l)+1;
    acc += val(t->c);
    if(t->r){ long long r=findLe(t->r,acc,target); if(r!=-1) return (long long)sz(t->l)+1+r; }
    return -1;
}
static Node* root=nullptr;
static long long getMatch(int pos){
    if(pos<0||pos>=sz(root)) return -1;
    if(charAt(root,pos)!='(') return -1;
    Node *a,*b; split(root,pos,a,b);
    long long off=findLe(b,0,0);
    root=merge(a,b);
    if(off<0) return -1;
    return (long long)pos+off-1;
}
// piece: if lit, literal char; else interval [s,e) of the current string
struct Piece{ bool lit; char c; int s,e; };
static int cutIndex(const vector<int>& cuts,int v){ return (int)(lower_bound(cuts.begin(),cuts.end(),v)-cuts.begin()); }
static Node* rebuildFromCuts(const vector<int>& cuts,const vector<Piece>& pieces,Node* rt){
    int m=(int)cuts.size()-1;
    vector<Node*> segs(m,nullptr);
    Node* cur=rt;
    for(int i=0;i<m;i++){
        int len=cuts[i+1]-cuts[i];
        Node *a,*b; split(cur,len,a,b); segs[i]=a; cur=b;
    }
    Node* res=nullptr;
    for(auto&p:pieces){
        if(p.lit){ res=merge(res,newNode(p.c)); }
        else {
            int i=cutIndex(cuts,p.s), j=cutIndex(cuts,p.e);
            for(int k=i;k<j;k++) res=merge(res,segs[k]);
        }
    }
    return res;
}
static bool readAll(const string& path, vector<string>& tok){
    ifstream f(path,ios::binary); if(!f)return false;
    f.seekg(0,ios::end); long long size=f.tellg(); f.seekg(0);
    if(size<0||size>64LL*1024*1024) return false;
    string s((istreambuf_iterator<char>(f)),istreambuf_iterator<char>());
    size_t i=0,n=s.size();
    while(i<n){while(i<n&&isspace((unsigned char)s[i]))i++; if(i>=n)break; size_t j=i; while(j<n&&!isspace((unsigned char)s[j]))j++; tok.push_back(s.substr(i,j-i)); i=j;}
    return true;
}
static bool parseInt(const string&s,long long&v){
    if(s.empty())return false; size_t i=0;bool neg=false;
    if(s[0]=='+'||s[0]=='-'){neg=s[0]=='-';i=1;if(i==s.size())return false;}
    long long r=0;for(;i<s.size();i++){if(s[i]<'0'||s[i]>'9')return false;if(r>(LLONG_MAX-(s[i]-'0'))/10)return false;r=r*10+(s[i]-'0');}
    v=neg?-r:r;return true;
}
static Node* buildString(const string& s){ Node* t=nullptr; for(char c:s) t=merge(t,newNode(c)); return t; }
static bool equalsString(Node* t,const string& s){
    string got; got.reserve(s.size());
    function<void(Node*)> dfs=[&](Node* x){ if(!x)return; dfs(x->l); got.push_back(x->c); dfs(x->r); };
    dfs(t); return got==s;
}
static vector<int> makeCuts(long long L, initializer_list<long long> vals){
    vector<int> c; c.push_back(0); c.push_back((int)L);
    for(long long v:vals){ if(v>=0&&v<=L) c.push_back((int)v); }
    sort(c.begin(),c.end()); c.erase(unique(c.begin(),c.end()),c.end());
    return c;
}
int main(int argc,char**argv){
    if(argc<4){cout<<"POINTS 0\n";return 0;}
    vector<string> in,out; if(!readAll(argv[1],in)||!readAll(argv[2],out)){cout<<"POINTS 0\n";return 0;}
    if(in.size()!=3){cout<<"POINTS 0\n";return 0;}
    long long n; if(!parseInt(in[0],n)||n<1||n>100000){cout<<"POINTS 0\n";return 0;}
    string s1=in[1], s2=in[2];
    if((long long)s1.size()!=2*n||(long long)s2.size()!=2*n){cout<<"POINTS 0\n";return 0;}
    auto validSeq=[&](const string& s){int bal=0;for(char c:s){if(c=='(')bal++;else if(c==')')bal--;else return false;if(bal<0)return false;}return bal==0;};
    if(!validSeq(s1)||!validSeq(s2)){cout<<"POINTS 0\n";return 0;}
    if(out.empty()){cout<<"POINTS 0\n";return 0;}
    long long Q; if(!parseInt(out[0],Q)||Q<0||Q>3*n){cout<<"POINTS 0\n";return 0;}
    if((long long)out.size()!=1+2*Q){cout<<"POINTS 0\n";return 0;}
    root=buildString(s1);
    int used5=0,used6=0;
    for(long long k=0;k<Q;k++){
        long long op,x; if(!parseInt(out[1+2*k],op)||!parseInt(out[2+2*k],x)){cout<<"POINTS 0\n";return 0;}
        if(op<1||op>6){cout<<"POINTS 0\n";return 0;}
        int L=sz(root);
        if(op==5){
            if(++used5>2){cout<<"POINTS 0\n";return 0;}
            if(x<0||x>L){cout<<"POINTS 0\n";return 0;}
            Node *a,*b; split(root,(int)x,a,b);
            root=merge(merge(merge(a,newNode('(')),newNode(')')),b);
        } else if(op==6){
            if(++used6>2){cout<<"POINTS 0\n";return 0;}
            if(x<0||x+1>=L){cout<<"POINTS 0\n";return 0;}
            if(charAt(root,(int)x)!='('||charAt(root,(int)x+1)!=')'){cout<<"POINTS 0\n";return 0;}
            Node *a,*b,*c; split(root,(int)x,a,b); split(b,2,b,c); root=merge(a,c);
        } else {
            if(x<0||x>=L||charAt(root,(int)x)!='('){cout<<"POINTS 0\n";return 0;}
            int xi=(int)x;
            if(op==1){
                long long eo=getMatch(xi); if(eo<0||eo>=L){cout<<"POINTS 0\n";return 0;}
                int p1=xi+1; if(p1>=L||charAt(root,p1)!='('){cout<<"POINTS 0\n";return 0;}
                long long ec=getMatch(p1); if(ec<0||ec>=eo){cout<<"POINTS 0\n";return 0;}
                int p2=xi+2; if(p2>=L||charAt(root,p2)!='('){cout<<"POINTS 0\n";return 0;}
                long long ea=getMatch(p2); if(ea<0||ea>=ec){cout<<"POINTS 0\n";return 0;}
                auto cuts=makeCuts(L,{xi,xi+1,ec+1,eo,eo+1});
                vector<Piece> pc;
                if(xi>0) pc.push_back({false,0,0,xi});
                pc.push_back({false,0,xi+1,(int)ec+1});
                pc.push_back({true,'(',0,0});
                pc.push_back({false,0,(int)ec+1,(int)eo});
                pc.push_back({true,')',0,0});
                if(eo+1<L) pc.push_back({false,0,(int)eo+1,L});
                root=rebuildFromCuts(cuts,pc,root);
            } else if(op==2){
                long long eo=getMatch(xi); if(eo<0){cout<<"POINTS 0\n";return 0;}
                int sA=xi+1; if(sA>=L||charAt(root,sA)!='('){cout<<"POINTS 0\n";return 0;}
                long long eA=getMatch(sA); if(eA<0||eA>=eo){cout<<"POINTS 0\n";return 0;}
                int sB=(int)eA+1; if(sB>=L||charAt(root,sB)!='('){cout<<"POINTS 0\n";return 0;}
                long long eB=getMatch(sB); if(eB<0||eB>=eo){cout<<"POINTS 0\n";return 0;}
                auto cuts=makeCuts(L,{xi,xi+1,eA+1,eA+2,eB,eB+1,eo,eo+1});
                vector<Piece> pc;
                if(xi>0) pc.push_back({false,0,0,xi});
                pc.push_back({true,'(',0,0});
                pc.push_back({false,0,xi+1,(int)eA+1});   // C_A
                pc.push_back({false,0,(int)eA+2,(int)eB}); // B inner
                pc.push_back({true,')',0,0});
                pc.push_back({true,'(',0,0});
                pc.push_back({false,0,(int)eB+1,(int)eo}); // C
                pc.push_back({true,')',0,0});
                if(eo+1<L) pc.push_back({false,0,(int)eo+1,L});
                root=rebuildFromCuts(cuts,pc,root);
            } else if(op==3){
                long long eA=getMatch(xi); if(eA<0){cout<<"POINTS 0\n";return 0;}
                int s=(int)eA+1; if(s>=L||charAt(root,s)!='('){cout<<"POINTS 0\n";return 0;}
                long long eBC=getMatch(s); if(eBC<0||eBC<=eA){cout<<"POINTS 0\n";return 0;}
                int sB=s+1; if(sB>=L||charAt(root,sB)!='('){cout<<"POINTS 0\n";return 0;}
                long long eB=getMatch(sB); if(eB<0||eB>=eBC){cout<<"POINTS 0\n";return 0;}
                auto cuts=makeCuts(L,{xi,eA+1,sB,sB+1,eB,eB+1,eBC,eBC+1});
                vector<Piece> pc;
                if(xi>0) pc.push_back({false,0,0,xi});
                pc.push_back({true,'(',0,0});
                pc.push_back({false,0,xi,(int)eA+1});  // C_A
                pc.push_back({false,0,sB+1,(int)eB});  // B inner
                pc.push_back({true,')',0,0});
                pc.push_back({true,'(',0,0});
                pc.push_back({false,0,(int)eB+1,(int)eBC}); // C
                pc.push_back({true,')',0,0});
                if(eBC+1<L) pc.push_back({false,0,(int)eBC+1,L});
                root=rebuildFromCuts(cuts,pc,root);
            } else {
                long long eA=getMatch(xi); if(eA<0){cout<<"POINTS 0\n";return 0;}
                int sB=(int)eA+1; if(sB>=L||charAt(root,sB)!='('){cout<<"POINTS 0\n";return 0;}
                long long eB=getMatch(sB); if(eB<0){cout<<"POINTS 0\n";return 0;}
                int sC=(int)eB+1; if(sC>=L||charAt(root,sC)!='('){cout<<"POINTS 0\n";return 0;}
                long long eC=getMatch(sC); if(eC<0){cout<<"POINTS 0\n";return 0;}
                auto cuts=makeCuts(L,{xi,eA+1,eA+2,eB,eB+1,eB+2,eC,eC+1});
                vector<Piece> pc;
                if(xi>0) pc.push_back({false,0,0,xi});
                pc.push_back({true,'(',0,0});
                pc.push_back({false,0,xi,(int)eA+1});    // C_A
                pc.push_back({false,0,(int)eA+2,(int)eB}); // B inner
                pc.push_back({true,')',0,0});
                pc.push_back({true,'(',0,0});
                pc.push_back({false,0,(int)eB+2,(int)eC}); // C inner
                pc.push_back({true,')',0,0});
                if(eC+1<L) pc.push_back({false,0,(int)eC+1,L});
                root=rebuildFromCuts(cuts,pc,root);
            }
        }
    }
    if(!equalsString(root,s2)){cout<<"POINTS 0\n";return 0;}
    if(Q==0){cout<<"POINTS 100\n";return 0;}
    double Plow=60.0*max(0.0,((double)3.0*n-(double)Q)/(1.1*(double)n));
    double P;
    if(Plow<=60.0) P=max(0.0,Plow);
    else { double aref=1.9*(double)n; P=min(100.0,60.0+log(aref/(double)Q)); }
    if(!isfinite(P))P=0; P=max(0.0,min(100.0,P));
    cout<<"POINTS "<<setprecision(12)<<P<<"\n";
}
