#include <bits/stdc++.h>
using namespace std;

struct Rope {
    struct Node { char c; int sum,mn,sz; unsigned priority; Node *l,*r; };
    Node *root=nullptr;
    unsigned state=123456789;
    unsigned rnd(){state^=state<<13;state^=state>>17;state^=state<<5;return state;}
    static int size(Node*t){return t?t->sz:0;}
    static int sum(Node*t){return t?t->sum:0;}
    static int minimum(Node*t){return t?t->mn:INT_MAX;}
    static void pull(Node*t){t->sz=1+size(t->l)+size(t->r);t->sum=(t->c=='('?1:-1)+sum(t->l)+sum(t->r);
        t->mn=min({0,minimum(t->l),sum(t->l)+(t->c=='('?1:-1),sum(t->l)+(t->c=='('?1:-1)+minimum(t->r)});}
    static Node*merge(Node*a,Node*b){if(!a)return b;if(!b)return a;
        if(a->priority<b->priority){a->r=merge(a->r,b);pull(a);return a;}b->l=merge(a,b->l);pull(b);return b;}
    static void split(Node*t,int k,Node*&a,Node*&b){if(!t){a=b=nullptr;return;}
        if(size(t->l)>=k){split(t->l,k,a,t->l);b=t;pull(b);}else{split(t->r,k-size(t->l)-1,t->r,b);a=t;pull(a);}}
    Node*make(char c){return new Node{c,c=='('?1:-1,min(0,c=='('?1:-1),1,rnd(),nullptr,nullptr};}
    explicit Rope(const string&s){for(char c:s)root=merge(root,make(c));}
    char at(int k){Node*a,*b,*c;split(root,k,a,b);split(b,1,b,c);char ans=b->c;root=merge(a,merge(b,c));return ans;}
    int close(int open){
        Node*a,*b;split(root,open,a,b);if(!b||b->mn>0)throw 1;
        Node*t=b;int base=0,offset=0;
        while(true){
            if(t->l&&base+minimum(t->l)==0){t=t->l;continue;}
            base+=sum(t->l);offset+=size(t->l);
            int value=t->c=='('?1:-1;
            if(base+value==0){root=merge(a,b);return open+offset;}
            base+=value;++offset;
            if(!t->r)throw 1;t=t->r;
        }
    }
    void move(int from,int to){
        if(from==to)return;
        if(from<to){
            Node*a,*b,*c,*d,*e;split(root,from,a,b);split(b,1,b,c);split(c,to-from-1,d,e);
            root=merge(a,merge(d,merge(b,e)));
        }else{
            Node*a,*b,*c,*d,*e;split(root,to,a,b);split(b,from-to,b,c);split(c,1,c,d);
            root=merge(a,merge(c,merge(b,d)));
        }
    }
    void insert_empty(int at_position){
        Node*a,*b;split(root,at_position,a,b);root=merge(a,merge(make('('),merge(make(')'),b)));
    }
    void remove_empty(int at_position){
        if(at_position<0||at_position+1>=size(root)||at(at_position)!='('||at(at_position+1)!=')')throw 1;
        Node*a,*b,*c,*d;split(root,at_position,a,b);split(b,2,b,c);root=merge(a,c);(void)d;
    }
    string str(){string result;function<void(Node*)>dfs=[&](Node*t){if(!t)return;dfs(t->l);result+=t->c;dfs(t->r);};dfs(root);return result;}
};

int main(int argc,char**argv){
    try{
        if(argc!=4)throw 1;ifstream in(argv[1]);int n;if(!(in>>n)||n<1||n>100000)throw 1;
        string initial,target;if(!(in>>initial>>target)||initial.size()!=2*n||target.size()!=2*n)throw 1;
        ifstream f(argv[2],ios::binary|ios::ate);if(!f||f.tellg()<0||f.tellg()>20000000)throw 1;
        string data((size_t)f.tellg(),'\0');f.seekg(0);f.read(data.data(),data.size());size_t p=0;
        auto integer=[&](long long&v){while(p<data.size()&&isspace((unsigned char)data[p]))++p;if(p==data.size())return false;
            size_t b=p;while(p<data.size()&&!isspace((unsigned char)data[p]))++p;if(p-b>40)return false;
            string t=data.substr(b,p-b);char*e=nullptr;errno=0;v=strtoll(t.c_str(),&e,10);return !errno&&e==t.c_str()+t.size();};
        long long q;if(!integer(q)||q<0||q>3LL*n)throw 1;Rope rope(initial);int inserted=0,removed=0;
        for(long long k=0;k<q;++k){
            long long operation,x;if(!integer(operation)||!integer(x)||operation<1||operation>6)throw 1;
            int len=rope.size(rope.root);if(x<0||x>len)throw 1;
            if(operation==5){if(++inserted>2)throw 1;rope.insert_empty(x);continue;}
            if(x>=len)throw 1;
            if(operation==6){if(++removed>2)throw 1;rope.remove_empty(x);continue;}
            if(rope.at(x)!='(')throw 1;
            if(operation==1){
                if(x+2>=len||rope.at(x+1)!='('||rope.at(x+2)!='(')throw 1;
                int middle=rope.close(x+1);rope.close(x);
                rope.move(x+1,middle+1);
            }else if(operation==2){
                if(x+1>=len||rope.at(x+1)!='(')throw 1;int aclose=rope.close(x+1);int bopen=aclose+1;
                if(bopen>=len||rope.at(bopen)!='(')throw 1;int bclose=rope.close(bopen);rope.close(x);
                rope.move(bopen,bclose+1);
            }else if(operation==3){
                int aclose=rope.close(x),second=aclose+1;
                if(second+1>=len||rope.at(second)!='('||rope.at(second+1)!='(')throw 1;
                int bclose=rope.close(second+1);rope.close(second);
                rope.move(second+1,bclose+1);rope.move(second,x);
            }else{
                int aclose=rope.close(x),bopen=aclose+1;if(bopen>=len||rope.at(bopen)!='(')throw 1;
                int bclose=rope.close(bopen);if(bclose+1>=len||rope.at(bclose+1)!='(')throw 1;rope.close(bclose+1);
                rope.move(bopen,x);
            }
        }
        while(p<data.size()&&isspace((unsigned char)data[p]))++p;if(p!=data.size()||rope.str()!=target)throw 1;
        double points;if(q==0)points=100;
        else{double low=60*max(0.0,(3.0*n-q)/(1.1*n));points=low<=60?low:min(100.0,60+log(1.9*n/q));}
        cout<<setprecision(12)<<"POINTS "<<points<<'\n';
    }catch(...){cout<<"POINTS 0\n";}
}
