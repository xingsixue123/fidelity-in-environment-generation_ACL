#include <bits/stdc++.h>
using namespace std;
struct Fighter { int x, y, cap_fuel, cap_missile, fuel = 0, missile = 0; };
static bool parse_int(const string &s, long long &v) {
    try { size_t z = 0; v = stoll(s, &z); return z == s.size(); } catch (...) { return false; }
}
int main(int argc, char **argv) {
    ios::sync_with_stdio(false); cin.tie(nullptr);
    try {
        if (argc < 3) { cout << "POINTS 0\n"; return 0; }
        ifstream in(argv[1]);
        int n, m; if (!(in >> n >> m) || n < 1 || m < 1 || n > 200 || m > 200) throw 1;
        vector<string> grid(n); for (string &s : grid) if (!(in >> s) || int(s.size()) != m) throw 1;
        vector<long long> fuel_supply(n*m), missile_supply(n*m);
        int nb; if (!(in >> nb) || nb < 0) throw 1;
        for (int i = 0; i < nb; ++i) {
            int x,y; long long g,c,d,v;
            if (!(in >> x >> y >> g >> c >> d >> v) || x<0 || x>=n || y<0 || y>=m || g<0 || c<0) throw 1;
            fuel_supply[x*m+y] += g; missile_supply[x*m+y] += c;
        }
        int nr; if (!(in >> nr) || nr < 0) throw 1;
        vector<int> defense(n*m, -1), damage(n*m);
        vector<unsigned char> destroyed(n*m);
        long long W = 0, V = 0;
        for (int i = 0; i < nr; ++i) {
            int x,y; long long g,c,d,v;
            if (!(in >> x >> y >> g >> c >> d >> v) || x<0 || x>=n || y<0 || y>=m || d<0 || v<0) throw 1;
            int at = x*m+y; defense[at] = d; W += v;
            if (d == 0) { destroyed[at] = 1; V += v; }
        }
        int k; if (!(in >> k) || k < 1 || k > 10) throw 1;
        vector<Fighter> fighters(k);
        for (auto &f : fighters) if (!(in >> f.x >> f.y >> f.cap_fuel >> f.cap_missile)) throw 1;
        ifstream out(argv[2]);
        string line;
        const int dx[4] = {-1,1,0,0}, dy[4] = {0,0,-1,1};
        vector<unsigned char> moved(k), attacked(k);
        for (int frame = 0; frame < 15000 && getline(out, line); ) {
            if (!line.empty() && line.back() == '\r') line.pop_back();
            istringstream ls(line);
            string command; ls >> command;
            if (command == "OK") {
                string extra; if (!(ls >> extra)) { ++frame; fill(moved.begin(),moved.end(),0); fill(attacked.begin(),attacked.end(),0); continue; }
            }
            vector<string> tok; do { tok.push_back(command); } while (ls >> command);
            if (tok.empty()) continue;
            long long id, dir, count;
            if ((tok[0] == "move" || tok[0] == "fuel" || tok[0] == "missile") && tok.size() == 3 &&
                parse_int(tok[1], id) && parse_int(tok[2], dir)) {
                if (id < 0 || id >= k) continue;
                Fighter &f = fighters[id];
                if (tok[0] == "move") {
                    if (dir < 0 || dir > 3 || f.fuel <= 0 || moved[id]) continue;
                    int nx=f.x+dx[dir], ny=f.y+dy[dir];
                    if (nx<0 || nx>=n || ny<0 || ny>=m) continue;
                    int at=nx*m+ny;
                    if (grid[nx][ny] == '#' && !destroyed[at]) continue;
                    f.x=nx; f.y=ny; --f.fuel; moved[id]=1;
                } else {
                    if (dir <= 0 || grid[f.x][f.y] != '*') continue;
                    long long &supply = tok[0] == "fuel" ? fuel_supply[f.x*m+f.y] : missile_supply[f.x*m+f.y];
                    int cap = tok[0] == "fuel" ? f.cap_fuel : f.cap_missile;
                    int &held = tok[0] == "fuel" ? f.fuel : f.missile;
                    long long amount = min(dir, min(supply, (long long)cap-held));
                    supply -= amount; held += amount;
                }
            } else if (tok[0] == "attack" && tok.size() == 4 && parse_int(tok[1], id) &&
                       parse_int(tok[2], dir) && parse_int(tok[3], count)) {
                if (id<0 || id>=k || dir<0 || dir>3 || count<=0 || attacked[id]) continue;
                Fighter &f=fighters[id]; int nx=f.x+dx[dir],ny=f.y+dy[dir];
                if (nx<0 || nx>=n || ny<0 || ny>=m || f.missile<count) continue;
                int at=nx*m+ny;
                if (grid[nx][ny]!='#' || destroyed[at]) continue;
                f.missile -= count; damage[at] += count; attacked[id]=1;
                if (damage[at] >= defense[at]) {
                    destroyed[at]=1;
                }
            }
        }
        in.clear(); in.seekg(0);
        int nn,mm; in>>nn>>mm; vector<string> gg(nn); for(auto &s:gg)in>>s;
        int bcount;in>>bcount;
        for(int i=0;i<bcount;++i){int x,y;long long g,c,d,v;in>>x>>y>>g>>c>>d>>v;}
        int rcount;in>>rcount;V=0;
        for(int i=0;i<rcount;++i){int x,y;long long g,c,d,v;in>>x>>y>>g>>c>>d>>v;if(destroyed[x*m+y])V+=v;}
        double low = W > 0 ? 100.0 * V / W : 0;
        double points = low <= 60 ? max(0.0, low) : min(100.0, 60.0 + log(double(V)/(0.6*W)));
        cout << fixed << setprecision(10) << "POINTS " << points << '\n';
    } catch (...) { cout << "POINTS 0\n"; }
}
