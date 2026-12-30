#include "../common.hpp"

#include <cstdint>
#include <vector>

using checker::Tokens;

struct Node {
    Node* left = nullptr;
    Node* right = nullptr;
    std::uint64_t priority = 0;
    int value = 0;
    int size = 1;
    int sum = 0;
    int minimumPrefix = 0;
};

static int size(Node* root) { return root ? root->size : 0; }
static int sum(Node* root) { return root ? root->sum : 0; }

static void update(Node* root) {
    root->size = 1 + size(root->left) + size(root->right);
    root->sum = root->value + sum(root->left) + sum(root->right);
    root->minimumPrefix = root->left ? root->left->minimumPrefix : std::numeric_limits<int>::max();
    int afterLeftAndNode = sum(root->left) + root->value;
    root->minimumPrefix = std::min(root->minimumPrefix, afterLeftAndNode);
    if (root->right) root->minimumPrefix = std::min(root->minimumPrefix, afterLeftAndNode + root->right->minimumPrefix);
}

static std::uint64_t randomState = 0x9e3779b97f4a7c15ULL;
static std::uint64_t randomPriority() {
    randomState ^= randomState << 7;
    randomState ^= randomState >> 9;
    return randomState;
}

static Node* mergeTrees(Node* a, Node* b) {
    if (!a) return b;
    if (!b) return a;
    if (a->priority > b->priority) {
        a->right = mergeTrees(a->right, b);
        update(a);
        return a;
    }
    b->left = mergeTrees(a, b->left);
    update(b);
    return b;
}

static void splitTree(Node* root, int count, Node*& a, Node*& b) {
    if (!root) {
        a = b = nullptr;
        return;
    }
    if (size(root->left) >= count) {
        splitTree(root->left, count, a, root->left);
        b = root;
        update(b);
    } else {
        splitTree(root->right, count - size(root->left) - 1, root->right, b);
        a = root;
        update(a);
    }
}

static int characterAt(Node* root, int position) {
    while (true) {
        int leftSize = size(root->left);
        if (position < leftSize) root = root->left;
        else if (position == leftSize) return root->value;
        else {
            position -= leftSize + 1;
            root = root->right;
        }
    }
}

static int firstPrefix(Node* root, int target) {
    int index = 0;
    while (true) {
        if (root->left && root->left->minimumPrefix == target) {
            root = root->left;
            continue;
        }
        int leftSize = size(root->left);
        int atNode = sum(root->left) + root->value;
        if (atNode == target) return index + leftSize;
        index += leftSize + 1;
        target -= atNode;
        root = root->right;
    }
}

static bool matchingClose(Node*& root, int open, int& close) {
    if (open < 0 || open >= size(root) || characterAt(root, open) != 1) return false;
    Node *a, *b;
    splitTree(root, open + 1, a, b);
    bool valid = b && b->minimumPrefix == -1;
    if (valid) close = open + 1 + firstPrefix(b, -1);
    root = mergeTrees(a, b);
    return valid;
}

static void moveCharacter(Node*& root, int source, int destination) {
    Node *a, *b, *middle, *c;
    splitTree(root, source, a, b);
    splitTree(b, 1, middle, c);
    root = mergeTrees(a, c);
    if (destination > source) --destination;
    splitTree(root, destination, a, b);
    root = mergeTrees(mergeTrees(a, middle), b);
}

int main(int argc, char** argv) {
    if (argc < 3) return checker::reject("arguments");
    std::ifstream input(argv[1]);
    int n;
    std::string initial, target;
    if (!(input >> n >> initial >> target)) return checker::reject("input");
    Tokens output(argv[2]);
    long long declared;
    if (!output.integer(declared) || declared < 0 || declared > 3LL * n)
        return checker::reject("operation count");
    int operations = static_cast<int>(declared);
    std::vector<Node> storage(2 * n + 5);
    int used = 0;
    auto makeNode = [&](int value) {
        Node* node = &storage[used++];
        *node = Node{};
        node->value = value;
        node->priority = randomPriority();
        update(node);
        return node;
    };
    Node* root = nullptr;
    for (char c : initial) root = mergeTrees(root, makeNode(c == '(' ? 1 : -1));
    int insertions = 0, removals = 0;
    for (int operationIndex = 0; operationIndex < operations; ++operationIndex) {
        int type, x;
        if (!output.integer(type) || !output.integer(x) || type < 1 || type > 6)
            return checker::reject("operation format");
        int length = size(root);
        if (type == 5) {
            if (++insertions > 2 || x < 0 || x > length) return checker::reject("insertion");
            Node *a, *b;
            splitTree(root, x, a, b);
            root = mergeTrees(mergeTrees(mergeTrees(a, makeNode(1)), makeNode(-1)), b);
            continue;
        }
        if (type == 6) {
            if (++removals > 2 || x < 0 || x + 1 >= length || characterAt(root, x) != 1 ||
                characterAt(root, x + 1) != -1) return checker::reject("removal");
            Node *a, *b, *middle, *c;
            splitTree(root, x, a, b);
            splitTree(b, 2, middle, c);
            root = mergeTrees(a, c);
            continue;
        }
        if (x < 0 || x >= length || characterAt(root, x) != 1)
            return checker::reject("pattern position");
        if (type == 1) {
            if (x + 2 >= length || characterAt(root, x + 1) != 1 || characterAt(root, x + 2) != 1)
                return checker::reject("operation 1 pattern");
            int closeA, closeB, closeOuter;
            if (!matchingClose(root, x + 2, closeA) || !matchingClose(root, x + 1, closeB) ||
                !matchingClose(root, x, closeOuter) || !(closeA < closeB && closeB < closeOuter))
                return checker::reject("operation 1 pattern");
            moveCharacter(root, x + 1, closeB + 1);
        } else if (type == 2) {
            if (x + 1 >= length || characterAt(root, x + 1) != 1)
                return checker::reject("operation 2 pattern");
            int closeA, closeOuter;
            if (!matchingClose(root, x + 1, closeA) || !matchingClose(root, x, closeOuter))
                return checker::reject("operation 2 pattern");
            int openB = closeA + 1;
            if (openB >= closeOuter || characterAt(root, openB) != 1)
                return checker::reject("operation 2 pattern");
            int closeB;
            if (!matchingClose(root, openB, closeB) || closeB >= closeOuter)
                return checker::reject("operation 2 pattern");
            moveCharacter(root, openB, closeB + 1);
        } else if (type == 3) {
            int closeA;
            if (!matchingClose(root, x, closeA)) return checker::reject("operation 3 pattern");
            int openOuter = closeA + 1;
            if (openOuter + 1 >= length || characterAt(root, openOuter) != 1 ||
                characterAt(root, openOuter + 1) != 1)
                return checker::reject("operation 3 pattern");
            int closeB, closeOuter;
            if (!matchingClose(root, openOuter + 1, closeB) ||
                !matchingClose(root, openOuter, closeOuter) || closeB >= closeOuter)
                return checker::reject("operation 3 pattern");
            moveCharacter(root, openOuter + 1, closeB + 1);
            moveCharacter(root, openOuter, x + 1);
        } else {
            int closeA;
            if (!matchingClose(root, x, closeA)) return checker::reject("operation 4 pattern");
            int openB = closeA + 1;
            if (openB >= length || characterAt(root, openB) != 1)
                return checker::reject("operation 4 pattern");
            int closeB;
            if (!matchingClose(root, openB, closeB) || closeB + 1 >= length ||
                characterAt(root, closeB + 1) != 1)
                return checker::reject("operation 4 pattern");
            int closeC;
            if (!matchingClose(root, closeB + 1, closeC))
                return checker::reject("operation 4 pattern");
            moveCharacter(root, openB, x + 1);
        }
    }
    if (!output.done()) return checker::reject("trailing content");
    if (size(root) != static_cast<int>(target.size())) return checker::reject("wrong result");
    std::string result;
    result.reserve(target.size());
    std::vector<Node*> stack;
    Node* current = root;
    while (current || !stack.empty()) {
        while (current) {
            stack.push_back(current);
            current = current->left;
        }
        current = stack.back();
        stack.pop_back();
        result.push_back(current->value == 1 ? '(' : ')');
        current = current->right;
    }
    if (result != target) return checker::reject("wrong result");
    if (operations == 0) return checker::award(100);
    long double lower = 60 * std::max(0.0L, (3.0L * n - operations) / (1.1L * n));
    return checker::award(checker::logarithmicScore(operations, 1.9L * n, lower, false));
}
