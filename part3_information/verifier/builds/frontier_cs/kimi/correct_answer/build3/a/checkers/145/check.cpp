#include "../common.hpp"
using namespace std;
using checker::Reader;

struct LoopSearch {
    struct Trail { uint8_t kind; uint16_t index; int16_t old; };
    vector<array<int,12>> clue;
    vector<vector<int>> clueIds, vertexEdges, edgeCells;
    vector<array<int,2>> cellLocation;
    vector<vector<int>> cellEdges;
    vector<array<int,2>> edgeVertices;
    vector<int8_t> edges = vector<int8_t>(312, -1);
    vector<int> vertexSelected = vector<int>(169), vertexUnknown = vector<int>(169, 4);
    vector<int> clueSelected, clueUnknown, parent = vector<int>(169, -1);
    vector<Trail> trail;
    bool closed = false, timedOut = false;
    int solutions = 0;
    long long nodes = 0;
    chrono::steady_clock::time_point started = chrono::steady_clock::now();

    explicit LoopSearch(const vector<array<int,12>> &input) : clue(input) {
        clueIds.assign(12, vector<int>(12, -1));
        int clues = 0;
        for (int r = 0; r < 12; ++r) for (int c = 0; c < 12; ++c)
            if (clue[r][c] >= 0) clueIds[r][c] = clues++;
        clueSelected.resize(clues);
        clueUnknown.resize(clues, 4);
        cellLocation.resize(clues); cellEdges.resize(clues);
        vertexEdges.resize(169); edgeCells.resize(312); edgeVertices.resize(312);
        for (int r = 0; r <= 12; ++r) for (int c = 0; c < 12; ++c) {
            int id = r*12+c, a = r*13+c, b = a+1;
            edgeVertices[id] = {a,b};
            vertexEdges[a].push_back(id); vertexEdges[b].push_back(id);
            if (r > 0 && clueIds[r-1][c] >= 0) edgeCells[id].push_back(clueIds[r-1][c]);
            if (r < 12 && clueIds[r][c] >= 0) edgeCells[id].push_back(clueIds[r][c]);
        }
        for (int r = 0; r < 12; ++r) for (int c = 0; c <= 12; ++c) {
            int id = 156+r*13+c, a = r*13+c, b = a+13;
            edgeVertices[id] = {a,b};
            vertexEdges[a].push_back(id); vertexEdges[b].push_back(id);
            if (c > 0 && clueIds[r][c-1] >= 0) edgeCells[id].push_back(clueIds[r][c-1]);
            if (c < 12 && clueIds[r][c] >= 0) edgeCells[id].push_back(clueIds[r][c]);
        }
        for (int r = 0; r < 12; ++r) for (int c = 0; c < 12; ++c) if (clueIds[r][c] >= 0)
            cellLocation[clueIds[r][c]] = {r,c};
        for (int edge = 0; edge < 312; ++edge) for (int cell : edgeCells[edge])
            cellEdges[cell].push_back(edge);
        for (int v = 0; v < 169; ++v) vertexUnknown[v] = vertexEdges[v].size();
        trail.reserve(10000);
    }
    void log(uint8_t kind, int index, int old) { trail.push_back({kind,(uint16_t)index,(int16_t)old}); }
    int find(int x) const { while (parent[x] >= 0) x = parent[x]; return x; }
    bool setEdge(int id, int value, vector<int> &todo) {
        if (edges[id] != -1 || (closed && value)) return false;
        log(1,id,-1); edges[id] = value;
        for (int vertex : edgeVertices[id]) {
            log(2,vertex,vertexSelected[vertex]); log(3,vertex,vertexUnknown[vertex]);
            vertexSelected[vertex] += value; --vertexUnknown[vertex]; todo.push_back(vertex);
        }
        for (int cell : edgeCells[id]) {
            log(4,cell,clueSelected[cell]); log(5,cell,clueUnknown[cell]);
            clueSelected[cell] += value; --clueUnknown[cell]; todo.push_back(169+cell);
        }
        if (value) {
            int a = find(edgeVertices[id][0]), b = find(edgeVertices[id][1]);
            if (a == b) {
                log(8,0,closed); closed = true;
                for (int other = 0; other < 312; ++other) if (edges[other] == -1)
                    if (!setEdge(other, 0, todo)) return false;
            } else {
                if (parent[a] > parent[b]) swap(a,b);
                log(6,a,parent[a]); log(6,b,parent[b]);
                parent[a] += parent[b]; parent[b] = a;
            }
        }
        return true;
    }
    bool propagate(vector<int> &todo) {
        for (size_t at = 0; at < todo.size(); ++at) {
            int item = todo[at];
            if (item < 169) {
                int v = item, selected = vertexSelected[v], unknown = vertexUnknown[v];
                if (selected > 2 || (selected == 1 && unknown == 0)) return false;
                int forced = -1;
                if (selected == 2 && unknown) forced = 0;
                else if (selected == 1 && unknown == 1) forced = 1;
                else if (selected == 0 && unknown == 1) forced = 0;
                if (forced >= 0) for (int edge : vertexEdges[v]) if (edges[edge] == -1)
                    if (!setEdge(edge, forced, todo)) return false;
            } else {
                int cell = item-169, selected = clueSelected[cell], unknown = clueUnknown[cell];
                auto [rr, cc] = cellLocation[cell];
                int wanted = clue[rr][cc];
                if (selected > wanted || selected+unknown < wanted) return false;
                int forced = -1;
                if (selected == wanted && unknown) forced = 0;
                else if (selected+unknown == wanted && unknown) forced = 1;
                if (forced >= 0) {
                    for (int edge : cellEdges[cell]) if (edges[edge] == -1)
                        if (!setEdge(edge, forced, todo)) return false;
                }
            }
        }
        return true;
    }
    void undo(size_t mark) {
        while (trail.size() > mark) {
            Trail change = trail.back(); trail.pop_back();
            if (change.kind == 1) edges[change.index] = change.old;
            else if (change.kind == 2) vertexSelected[change.index] = change.old;
            else if (change.kind == 3) vertexUnknown[change.index] = change.old;
            else if (change.kind == 4) clueSelected[change.index] = change.old;
            else if (change.kind == 5) clueUnknown[change.index] = change.old;
            else if (change.kind == 6) parent[change.index] = change.old;
            else closed = change.old;
        }
    }
    void search() {
        if (solutions >= 6 || timedOut) return;
        if ((++nodes & 65535) == 0 && chrono::steady_clock::now()-started > chrono::seconds(8)) {
            timedOut = true; return;
        }
        int chosen = -1, best = -1;
        for (int edge = 0; edge < 312; ++edge) if (edges[edge] == -1) {
            int score = 1;
            for (int v : edgeVertices[edge]) score += 30/max(1,vertexUnknown[v]);
            for (int cell : edgeCells[edge]) score += 60/max(1,clueUnknown[cell]);
            if (find(edgeVertices[edge][0]) == find(edgeVertices[edge][1])) score += 8;
            if (score > best) best = score, chosen = edge;
        }
        if (chosen < 0) { if (closed) ++solutions; return; }
        for (int value = 1; value >= 0; --value) {
            size_t mark = trail.size();
            vector<int> todo;
            if (setEdge(chosen,value,todo) && propagate(todo)) search();
            undo(mark);
            if (solutions >= 6 || timedOut) return;
        }
    }
    int run() {
        vector<int> todo(225);
        iota(todo.begin(),todo.end(),0);
        if (propagate(todo)) search();
        return timedOut && solutions < 6 ? -1 : solutions;
    }
};

int main(int argc, char **argv) {
    try {
        if (argc < 3) return checker::finish(0);
        Reader input(argv[1]);
        int task;
        if (!input.integer(task) || (task != 0 && task != 1)) return checker::finish(0);
        const array<string,12> shape = {
            "?   ?   ??? ", "?? ??  ?   ?", "? ? ?  ?   ?", "? ? ?  ???? ",
            "? ? ?  ?    ", "?   ?  ?    ", "            ", "?  ?   ?????",
            "? ?      ?  ", "??   ? ? ?  ", "? ?  ? ? ?  ", "?  ? ??? ?  "
        };
        ifstream output(argv[2], ios::binary);
        if (!output) return checker::finish(0);
        vector<array<int,12>> clue(12);
        int ones = 0, clueCount = 0;
        for (int r = 0; r < 12; ++r) {
            string line;
            if (!getline(output, line)) return checker::finish(0, "missing grid row");
            if (!line.empty() && line.back() == '\r') line.pop_back();
            if (line.size() != 12 || shape[r].size() != 12)
                return checker::finish(0, "row is not 12 characters");
            for (int c = 0; c < 12; ++c) {
            if (shape[r][c] == ' ') {
                    if (line[c] != ' ') return checker::finish(0, "changed blank cell");
                    clue[r][c] = -1;
            } else {
                    int low = task == 0 ? 0 : 1;
                    if (line[c] < '0'+low || line[c] > '3') return checker::finish(0, "invalid clue");
                    clue[r][c] = line[c]-'0';
                    ++clueCount;
                    ones += clue[r][c] == 1;
                }
            }
        }
        string extra;
        if (getline(output, extra) || clueCount != 56) return checker::finish(0, "extra grid data");

        LoopSearch search(clue);
        int solutions = search.run();
        if (solutions < 0) return checker::finish(0, "search time limit");
        long double u = (long double)ones / 56;
        long double points;
        if (solutions == 0) points = 0;
        else if (solutions >= 6) points = 1 + 9*u;
        else if (solutions == 5) points = 10 + 10*u;
        else if (solutions == 4) points = 20 + 10*u;
        else if (solutions == 3) points = 30 + 10*u;
        else if (solutions == 2) points = 40 + 10*u;
        else {
            int deficit = 56 - ones;
            long double low = 50 + 50*u;
            if (deficit == 0) points = 100;
            else if (low <= 60) points = low;
            else points = min(100.0L, 60.0L + log(44.8L/deficit));
        }
        return checker::finish(points);
    } catch (const exception &error) { return checker::finish(0, error.what()); }
      catch (...) { return checker::finish(0); }
}
