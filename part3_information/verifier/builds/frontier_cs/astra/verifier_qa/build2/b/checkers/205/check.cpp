#include "common.hpp"
using namespace checker;

// An implicit randomized treap stores the current bracket string. Subtree sums
// and minimum nonempty prefix sums locate a matching ')' in logarithmic time.
class Brackets {
    struct Node {
        int left=0, right=0, size=1, value=0, sum=0, minimum=0;
        uint64_t priority=0;
    };
    vector<Node> nodes;
    mt19937_64 rng;
    int root=0;
    int size(int t) const { return t ? nodes[t].size : 0; }
    int sum(int t) const { return t ? nodes[t].sum : 0; }
    int minimum(int t) const { return t ? nodes[t].minimum : 1000000000; }
    void update(int t) {
        Node& q=nodes[t];
        q.size=1+size(q.left)+size(q.right);
        int prefix=sum(q.left)+q.value;
        q.sum=prefix+sum(q.right);
        q.minimum=min({minimum(q.left),prefix,prefix+minimum(q.right)});
    }
    int make(char c) {
        Node q;
        q.value=q.sum=q.minimum=(c == '(' ? 1 : -1);
        q.priority=rng();
        nodes.push_back(q);
        return (int)nodes.size()-1;
    }
    int merge(int a, int b) {
        if (!a || !b) return a ? a : b;
        if (nodes[a].priority > nodes[b].priority) {
            nodes[a].right=merge(nodes[a].right,b);
            update(a);
            return a;
        }
        nodes[b].left=merge(a,nodes[b].left);
        update(b);
        return b;
    }
    pair<int,int> split(int t, int k) {
        if (!t) return {0,0};
        if (size(nodes[t].left) >= k) {
            auto [a,b]=split(nodes[t].left,k);
            nodes[t].left=b;
            update(t);
            return {a,t};
        }
        auto [a,b]=split(nodes[t].right,k-size(nodes[t].left)-1);
        nodes[t].right=a;
        update(t);
        return {t,b};
    }
public:
    explicit Brackets(const string& s)
        : rng(uint64_t(chrono::steady_clock::now().time_since_epoch().count()) ^
              (uint64_t(random_device{}()) << 32) ^ random_device{}()) {
        nodes.reserve(s.size()+5);
        nodes.emplace_back();
        for (char c : s) root=merge(root,make(c));
    }
    int length() const { return size(root); }
    char at(int k) const {
        if (k < 0 || k >= length()) return '?';
        int t=root;
        while (t) {
            int left=size(nodes[t].left);
            if (k < left) t=nodes[t].left;
            else if (k == left) return nodes[t].value == 1 ? '(' : ')';
            else { k-=left+1; t=nodes[t].right; }
        }
        throw Invalid{};
    }
    int close(int k) {
        require(at(k) == '(');
        auto [left,right]=split(root,k);
        int t=right, prefix=0, skipped=0, result=-1;
        while (t) {
            if (prefix+minimum(nodes[t].left) <= 0) t=nodes[t].left;
            else {
                prefix+=sum(nodes[t].left)+nodes[t].value;
                skipped+=size(nodes[t].left);
                if (prefix <= 0) { result=k+skipped; break; }
                ++skipped;
                t=nodes[t].right;
            }
        }
        root=merge(left,right);
        require(result >= 0);
        return result;
    }
    // 'to' is an insertion position in the string AFTER removing 'from'.
    void move(int from, int to) {
        auto [a,b]=split(root,from);
        auto [one,c]=split(b,1);
        root=merge(a,c);
        auto [d,e]=split(root,to);
        root=merge(merge(d,one),e);
    }
    void insert(int x) {
        auto [a,b]=split(root,x);
        int pair=merge(make('('),make(')'));
        root=merge(merge(a,pair),b);
    }
    void erase(int x) {
        auto [a,b]=split(root,x);
        auto [unused,c]=split(b,2);
        (void)unused;
        root=merge(a,c);
    }
    bool equals(const string& s) const {
        if (length() != (int)s.size()) return false;
        vector<int> stack;
        int t=root, index=0;
        while (t || !stack.empty()) {
            while (t) { stack.push_back(t); t=nodes[t].left; }
            t=stack.back(); stack.pop_back();
            if (s[index++] != (nodes[t].value == 1 ? '(' : ')')) return false;
            t=nodes[t].right;
        }
        return true;
    }
};

int main(int argc, char** argv) {
    return run(argc, argv, [](ifstream& in, Output& out, ifstream&) -> long double {
        int n;
        string source,target;
        require(bool(in >> n >> source >> target) && n >= 1 && n <= 100000 &&
                source.size() == 2u*n && target.size() == 2u*n);
        int q=out.integer(0,3*n), inserted=0, removed=0;
        Brackets s(source);
        for (int i=0; i<q; ++i) {
            int op=out.integer(1,6), x=out.integer(0,s.length());
            if (op == 5) {
                require(++inserted <= 2);
                s.insert(x);
            } else if (op == 6) {
                require(++removed <= 2 && s.at(x) == '(' && s.at(x+1) == ')');
                s.erase(x);
            } else {
                require(s.at(x) == '(');
                if (op == 1) {
                    require(s.at(x+1) == '(' && s.at(x+2) == '(');
                    int middleClose=s.close(x+1);
                    s.move(x+2,middleClose);
                } else if (op == 2) {
                    require(s.at(x+1) == '(');
                    int aClose=s.close(x+1), bOpen=aClose+1;
                    require(s.at(bOpen) == '(');
                    int bClose=s.close(bOpen);
                    s.move(bOpen,bClose);
                } else if (op == 3) {
                    int aClose=s.close(x);
                    require(s.at(aClose+1) == '(' && s.at(aClose+2) == '(');
                    int bClose=s.close(aClose+2);
                    s.move(aClose+1,x+1);
                    s.move(aClose+2,bClose);
                } else {
                    int aClose=s.close(x), bOpen=aClose+1;
                    require(s.at(bOpen) == '(');
                    int bClose=s.close(bOpen);
                    require(s.at(bClose+1) == '(');
                    s.move(bOpen,x+1);
                }
            }
        }
        out.finish();
        require(s.equals(target));
        if (q == 0) return 100;
        long double low=60*max(0.0L,(3.0L*n-q)/(1.1L*n));
        return lowerBand(low,1.9L*n/q);
    });
}
