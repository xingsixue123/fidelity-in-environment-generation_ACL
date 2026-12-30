#include "../common.hpp"
struct Node {
    Node *left = nullptr, *right = nullptr;
    uint32_t priority;
    int size = 1, sum = 0, minimum = 0;
    char bracket;
};
struct Rope {
    std::vector<Node> pool;
    size_t used = 0;
    uint32_t state = 123456789;
    Node *root = nullptr;
    explicit Rope(size_t capacity) : pool(capacity + 5) {}
    uint32_t random() { state ^= state << 13; state ^= state >> 17; state ^= state << 5; return state; }
    static int size(Node *node) { return node ? node->size : 0; }
    static int sum(Node *node) { return node ? node->sum : 0; }
    static int minimum(Node *node) { return node ? node->minimum : 0; }
    static void pull(Node *node) {
        node->size = 1 + size(node->left) + size(node->right);
        node->sum = sum(node->left) + (node->bracket == '(' ? 1 : -1) + sum(node->right);
        int own = node->bracket == '(' ? 1 : -1;
        constexpr int INF=std::numeric_limits<int>::max()/4;
        int leftMinimum=node->left?minimum(node->left):INF;
        int ownPrefix=sum(node->left)+own;
        int rightMinimum=node->right?ownPrefix+minimum(node->right):INF;
        node->minimum=std::min({leftMinimum,ownPrefix,rightMinimum});
    }
    Node *make(char bracket) {
        Node *node = &pool[used++];
        node->left=node->right=nullptr; node->size=1;
        node->bracket=bracket; node->priority=random();
        node->sum=bracket == '(' ? 1 : -1; node->minimum=node->sum;
        return node;
    }
    static Node *merge(Node *left, Node *right) {
        if (!left) return right;
        if (!right) return left;
        if (left->priority > right->priority) { left->right=merge(left->right,right); pull(left); return left; }
        right->left=merge(left,right->left); pull(right); return right;
    }
    static void split(Node *node,int count,Node *&left,Node *&right) {
        if (!node) { left=right=nullptr; return; }
        if (size(node->left) >= count) {
            Node *oldLeft=node->left, *newRight=nullptr;
            split(oldLeft,count,left,newRight);
            node->left=newRight; right=node; pull(right);
        } else {
            Node *oldRight=node->right, *newLeft=nullptr;
            split(oldRight,count-size(node->left)-1,newLeft,right);
            node->right=newLeft; left=node; pull(left);
        }
    }
    void append(Node *&destination,Node *node) { destination=merge(destination,node); }
    Node *build(const std::string &text,int left,int right) {
        if (left >= right) return nullptr;
        int middle=(left+right)/2;
        Node *node=make(text[middle]);
        node->left=build(text,left,middle); node->right=build(text,middle+1,right); pull(node); return node;
    }
    static char at(Node *root,int position) {
        while (true) {
            int left=size(root->left);
            if (position < left) root=root->left;
            else if (position == left) return root->bracket;
            else { position-=left+1; root=root->right; }
        }
    }
    static int prefixSum(Node *node,int count) {
        if (!node || count<=0) return 0;
        if (count>=size(node)) return sum(node);
        int leftSize=size(node->left);
        if (count<=leftSize) return prefixSum(node->left,count);
        return sum(node->left)+(node->bracket=='('?1:-1)+prefixSum(node->right,count-leftSize-1);
    }
    static int findPrefix(Node *node,int start,int target,int &index,int &balance) {
        if (!node) return -1;
        if (start>=index+size(node)) { index+=size(node); balance+=sum(node); return -1; }
        if (start<index && balance+minimum(node)>target) { index+=size(node); balance+=sum(node); return -1; }
        int result=findPrefix(node->left,start,target,index,balance);
        if (result!=-1) return result;
        balance+=node->bracket=='('?1:-1;
        if (index>=start && balance==target) return index;
        ++index;
        return findPrefix(node->right,start,target,index,balance);
    }
    static int match(Node *root,int position) {
        int target=prefixSum(root,position),index=0,balance=0;
        return findPrefix(root,position,target,index,balance);
    }
    void move(int from,int to) {
        if (from==to) return;
        Node *a=nullptr,*b=nullptr,*c=nullptr,*middle=nullptr;
        split(root,from,a,b); split(b,1,middle,c); root=merge(a,c);
        a=b=nullptr; split(root,to,a,b); root=merge(merge(a,middle),b);
    }
};
static bool operation205(Rope &rope,int op,int x) {
    if (op==5) {
        if (x<0 || x>Rope::size(rope.root) || rope.used+2>rope.pool.size()) return false;
        Node *leftPart,*rightPart; Rope::split(rope.root,x,leftPart,rightPart);
        rope.root=Rope::merge(Rope::merge(leftPart,rope.make('(')),Rope::merge(rope.make(')'),rightPart));
        return true;
    }
    if (op==6) {
        if (x<0 || x+1>=Rope::size(rope.root) || Rope::at(rope.root,x)!='(' || Rope::at(rope.root,x+1)!=')') return false;
        Node *a,*b,*c,*middle; Rope::split(rope.root,x,a,b); Rope::split(b,2,middle,c); rope.root=Rope::merge(a,c); return true;
    }
    if (op<1 || op>4 || x<0 || x>=Rope::size(rope.root)) return false;
    Node *prefix,*suffix; Rope::split(rope.root,x,prefix,suffix);
    auto matching=[&](int position) { return Rope::match(suffix,position); };
    bool valid=true; int closeA=-1,closeB=-1,closeOuter=-1,cStart=-1,openA=-1,openB=-1,openC=-1;
    if (Rope::at(suffix,0)!='(') valid=false;
    if (valid && op==1) {
        if (Rope::size(suffix)<4 || Rope::at(suffix,1)!='(' || Rope::at(suffix,2)!='(') valid=false;
        else {
            openA=2; closeA=matching(2); closeOuter=matching(1); int closeAll=matching(0);
            if (closeA<0 || closeOuter<0 || closeAll<0 || closeA+1>closeOuter || closeOuter+1>closeAll) valid=false;
            else cStart=closeOuter+1;
        }
    } else if (valid && op==2) {
        if (Rope::size(suffix)<3 || Rope::at(suffix,1)!='(') valid=false;
        else {
            closeA=matching(1); closeOuter=matching(0);
            if (closeA<0 || closeOuter<0 || closeA+1>=closeOuter || Rope::at(suffix,closeA+1)!='(') valid=false;
            else {
                openB=closeA+1; closeB=matching(openB); cStart=closeB+1;
                if (closeB<0 || closeB>=closeOuter) valid=false;
            }
        }
    } else if (valid && op==3) {
        closeA=matching(0);
        if (closeA<0 || closeA+2>=Rope::size(suffix) || Rope::at(suffix,closeA+1)!='(' || Rope::at(suffix,closeA+2)!='(') valid=false;
        else {
            openC=closeA+1; openB=closeA+2; closeB=matching(openB); closeOuter=matching(openC); cStart=closeB+1;
            if (closeB<0 || closeOuter<0 || closeB>=closeOuter) valid=false;
        }
    } else if (valid && op==4) {
        closeA=matching(0);
        if (closeA<0 || closeA+1>=Rope::size(suffix) || Rope::at(suffix,closeA+1)!='(') valid=false;
        else {
            openB=closeA+1; closeB=matching(openB);
            if (closeB<0 || closeB+1>=Rope::size(suffix) || Rope::at(suffix,closeB+1)!='(') valid=false;
            else { openC=closeB+1; closeOuter=matching(openC); if (closeOuter<0) valid=false; }
        }
    }
    if (!valid) { rope.root=Rope::merge(prefix,suffix); return false; }
    rope.root=Rope::merge(prefix,suffix);
    if (op==1) rope.move(x+openA,x+cStart-1);
    else if (op==2) rope.move(x+openB,x+cStart-1);
    else if (op==4) rope.move(x+openB,x+1);
    else {
        rope.move(x+openB,x+1);
        rope.move(x+openC+1,x+cStart-1);
    }
    return true;
}
static void flattenInto(Node *root,std::string &result) {
    if (!root) return;
    flattenInto(root->left,result);
    result.push_back(root->bracket);
    flattenInto(root->right,result);
}
static std::string flatten(Node *root) {
    std::string result; result.reserve(Rope::size(root)); flattenInto(root,result); return result;
}
int main(int argc,char **argv) {
    if (argc!=4) return reject();
    try {
        TokenReader input(argv[1]),output(argv[2]);
        long long n,q;
        std::string initial,target;
        if (!input.integer(n) || n<1 || n>100000 || !input.token(initial) || !input.token(target) || !input.done() ||
            initial.size()!=2*n || target.size()!=2*n) return reject();
        if (!output.integer(q) || q<0 || q>3*n) return reject();
        Rope rope(initial.size()+4); rope.root=rope.build(initial,0,initial.size());
        int insertions=0,removals=0;
        for (long long k=0;k<q;++k) {
            long long op,x;
            if (!output.integer(op) || !output.integer(x) || op<1 || op>6 || x<0 || x>std::numeric_limits<int>::max()) return reject();
            if (op==5 && ++insertions>2) return reject();
            if (op==6 && ++removals>2) return reject();
            if (!operation205(rope,op,x)) return reject();
        }
        if (!output.done() || flatten(rope.root)!=target) return reject();
        if (q==0) return award(100);
        double low=60.0*std::max(0.0,(3.0*n-q)/(1.1*n));
        return award(low<=60?low:upper_min(q,1.9*n));
    } catch (...) { return reject(); }
}
