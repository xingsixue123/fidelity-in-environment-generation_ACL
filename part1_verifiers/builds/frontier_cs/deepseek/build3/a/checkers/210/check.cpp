#include <bits/stdc++.h>
using namespace std;

struct Base {
    int x=0,y=0;
    long long g=0,c=0,d=0,v=0;
    long long received=0;
    bool destroyed=false;
};
struct Fighter {
    int x=0,y=0;
    long long G=0,C=0;
    long long fuel=0, missiles=0;
};

int main(int argc, char** argv) {
    if (argc < 3) { cout << "POINTS 0\n"; return 0; }
    ifstream fin(argv[1]);
    if (!fin) { cout << "POINTS 0\n"; return 0; }
    int n,m;
    if (!(fin >> n >> m) || n<1 || m<1 || n>200 || m>200) { cout << "POINTS 0\n"; return 0; }
    vector<string> grid(n);
    for (int i=0;i<n;i++) {
        if (!(fin >> grid[i]) || (int)grid[i].size()!=m) { cout << "POINTS 0\n"; return 0; }
    }
    int nb;
    if (!(fin >> nb) || nb<0) { cout << "POINTS 0\n"; return 0; }
    vector<Base> blue(nb);
    for (int i=0;i<nb;i++) {
        if (!(fin >> blue[i].x >> blue[i].y >> blue[i].g >> blue[i].c >> blue[i].d >> blue[i].v)) { cout << "POINTS 0\n"; return 0; }
    }
    int nr;
    if (!(fin >> nr) || nr<0) { cout << "POINTS 0\n"; return 0; }
    vector<Base> red(nr);
    for (int i=0;i<nr;i++) {
        if (!(fin >> red[i].x >> red[i].y >> red[i].g >> red[i].c >> red[i].d >> red[i].v)) { cout << "POINTS 0\n"; return 0; }
        red[i].received=0;
        red[i].destroyed = (red[i].d <= 0);
    }
    int k;
    if (!(fin >> k) || k<1 || k>10) { cout << "POINTS 0\n"; return 0; }
    vector<Fighter> f(k);
    for (int i=0;i<k;i++) {
        if (!(fin >> f[i].x >> f[i].y >> f[i].G >> f[i].C)) { cout << "POINTS 0\n"; return 0; }
        f[i].fuel=0; f[i].missiles=0;
    }

    vector<vector<vector<int>>> redAt(n, vector<vector<int>>(m));
    vector<vector<vector<int>>> blueAt(n, vector<vector<int>>(m));
    for (int i=0;i<nr;i++) {
        if (red[i].x<0||red[i].x>=n||red[i].y<0||red[i].y>=m) continue;
        redAt[red[i].x][red[i].y].push_back(i);
    }
    for (int i=0;i<nb;i++) {
        if (blue[i].x<0||blue[i].x>=n||blue[i].y<0||blue[i].y>=m) continue;
        blueAt[blue[i].x][blue[i].y].push_back(i);
    }

    long long W=0;
    for (auto &b : red) W += b.v;
    auto valueOfDestroyed = [&]() {
        long long V=0; for (auto &b:red) if (b.destroyed) V += b.v; return V;
    };

    ifstream fout(argv[2]);
    if (!fout) {
        double P=0;
        cout.setf(ios::fixed); cout<<setprecision(10)<<"POINTS "<<P<<"\n"; return 0;
    }
    string line;
    int frame=0;
    vector<char> moved(k,0);
    auto trim = [](string s){ size_t a=0,b=s.size(); while(a<b && isspace((unsigned char)s[a]))a++; while(b>a && isspace((unsigned char)s[b-1]))b--; return s.substr(a,b-a); };
    auto endFrame = [&](){ if (frame<15000) { frame++; fill(moved.begin(),moved.end(),0); } };
    long long lineCount=0;
    const long long MAXLINES=5000000LL;
    while (getline(fout,line)) {
        if (++lineCount > MAXLINES) break;
        string s=trim(line);
        if (s.empty()) continue;
        if (s=="OK") { endFrame(); if (frame>=15000) break; continue; }
        if (frame>=15000) break;
        istringstream iss(s);
        string cmd; iss >> cmd;
        if (cmd=="move") {
            long long id, dir;
            if (!(iss>>id>>dir)) continue;
            if (id<0 || id>=k || dir<0 || dir>3) continue;
            if (moved[id]) continue;
            moved[id]=1;
            Fighter &F=f[id];
            int nx=F.x, ny=F.y;
            if (dir==0) nx--;
            else if (dir==1) nx++;
            else if (dir==2) ny--;
            else ny++;
            if (nx<0||nx>=n||ny<0||ny>=m) continue;
            if (F.fuel<=0) continue;
            bool blocked=false;
            for (int ri : redAt[nx][ny]) if (!red[ri].destroyed) { blocked=true; break; }
            if (blocked) continue;
            F.x=nx; F.y=ny; F.fuel--;
        } else if (cmd=="fuel") {
            long long id, cnt;
            if (!(iss>>id>>cnt)) continue;
            if (id<0 || id>=k || cnt<0) continue;
            Fighter &F=f[id];
            long long rem = F.G - F.fuel;
            if (rem<=0) continue;
            for (int bi : blueAt[F.x][F.y]) {
                if (rem<=0) break;
                long long take=min(cnt, min(blue[bi].g, rem));
                if (take>0) { blue[bi].g -= take; F.fuel += take; rem -= take; }
            }
        } else if (cmd=="missile") {
            long long id, cnt;
            if (!(iss>>id>>cnt)) continue;
            if (id<0 || id>=k || cnt<0) continue;
            Fighter &F=f[id];
            long long rem = F.C - F.missiles;
            if (rem<=0) continue;
            for (int bi : blueAt[F.x][F.y]) {
                if (rem<=0) break;
                long long take=min(cnt, min(blue[bi].c, rem));
                if (take>0) { blue[bi].c -= take; F.missiles += take; rem -= take; }
            }
        } else if (cmd=="attack") {
            long long id, dir, cnt;
            if (!(iss>>id>>dir>>cnt)) continue;
            if (id<0 || id>=k || dir<0 || dir>3 || cnt<0) continue;
            Fighter &F=f[id];
            int tx=F.x, ty=F.y;
            if (dir==0) tx--;
            else if (dir==1) tx++;
            else if (dir==2) ty--;
            else ty++;
            if (tx<0||tx>=n||ty<0||ty>=m) continue;
            int target=-1;
            for (int ri : redAt[tx][ty]) if (!red[ri].destroyed) { target=ri; break; }
            if (target<0) continue;
            if (F.missiles < cnt) continue;
            F.missiles -= cnt;
            red[target].received += cnt;
            if (red[target].received >= red[target].d) red[target].destroyed = true;
        }
    }

    long long V = valueOfDestroyed();
    double P = 0.0;
    if (W > 0) {
        double p_low = 100.0 * (double)V / (double)W;
        if (p_low <= 60.0) P = max(0.0, p_low);
        else {
            double a = 0.6 * (double)W;
            double r = (double)V / a;
            P = min(100.0, 60.0 + log(r));
        }
    } else {
        P = 0.0;
    }
    if (!isfinite(P)) P = 0;
    P = max(0.0, min(100.0, P));
    cout.setf(ios::fixed); cout << setprecision(10);
    cout << "POINTS " << P << "\n";
    return 0;
}
