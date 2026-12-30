#include <bits/stdc++.h>
using namespace std;

int main(int argc, char** argv) {
    if (argc < 3) { cout << "POINTS 0\n"; return 0; }
    ifstream fin(argv[1]);
    int n,m;
    if (!(fin >> n >> m) || n<1 || m<1 || n>30 || m>30) { cout << "POINTS 0\n"; return 0; }
    vector<string> g(n);
    for (int i=0;i<n;i++) if (!(fin >> g[i]) || (int)g[i].size()!=m) { cout << "POINTS 0\n"; return 0; }
    int sr,sc,er,ec;
    if (!(fin >> sr >> sc >> er >> ec)) { cout << "POINTS 0\n"; return 0; }
    sr--; sc--; er--; ec--;
    if (sr<0||sr>=n||sc<0||sc>=m||er<0||er>=n||ec<0||ec>=m) { cout << "POINTS 0\n"; return 0; }
    if (g[sr][sc]!='1' || g[er][ec]!='1') { cout << "POINTS 0\n"; return 0; }
    long long b=0;
    for (auto &s:g) for (char c:s) if(c=='1') b++;

    // read whole output, with a size cap
    ifstream fout(argv[2]);
    string all;
    {
        char buf[1<<16];
        while (fout) {
            fout.read(buf,sizeof(buf));
            streamsize got=fout.gcount();
            if (got<=0) break;
            all.append(buf,(size_t)got);
            if (all.size() > 2000000) break;
        }
    }
    auto trim=[&](string s){ size_t a=0,z=s.size(); while(a<z&&isspace((unsigned char)s[a]))a++; while(z>a&&isspace((unsigned char)s[z-1]))z--; return s.substr(a,z-a); };
    string S=trim(all);
    if (S=="-1") {
        int solvable=-1;
        if (argc>3) {
            ifstream fr(argv[3]);
            long long flag;
            if (fr >> flag) solvable = (flag!=0);
        }
        if (solvable<0) {
            // Fallback certificate check: reachability is necessary.
            vector<char> comp(n*m,0);
            vector<int> q; int st=sr*m+sc; comp[st]=1; q.push_back(st);
            for(size_t qi=0; qi<q.size(); ++qi){
                int v=q[qi], x=v/m, y=v%m;
                int dx[4]={-1,1,0,0}, dy[4]={0,0,-1,1};
                for(int d=0; d<4; ++d){
                    int nx=x+dx[d], ny=y+dy[d];
                    if(nx<0||nx>=n||ny<0||ny>=m) continue;
                    if(g[nx][ny]!='1'||comp[nx*m+ny]) continue;
                    comp[nx*m+ny]=1; q.push_back(nx*m+ny);
                }
            }
            long long reach=0; for(char c:comp) if(c) reach++;
            solvable = (reach==b && comp[er*m+ec]) ? 1 : 0;
        }
        if (solvable==0) { cout.setf(ios::fixed); cout<<setprecision(10)<<"POINTS 100.0000000000\n"; }
        else cout<<"POINTS 0\n";
        return 0;
    }
    for (char c:S) if (c!='L'&&c!='R'&&c!='U'&&c!='D') { cout<<"POINTS 0\n"; return 0; }
    if (S.size() > 1000000) { cout<<"POINTS 0\n"; return 0; }
    for (size_t i=0;i<S.size()/2;i++) if (S[i]!=S[S.size()-1-i]) { cout<<"POINTS 0\n"; return 0; }
    vector<char> vis(n*m,0);
    int x=sr,y=sc; vis[x*m+y]=1;
    long long seen=1;
    for (char c:S) {
        int nx=x,ny=y;
        if (c=='U') nx--;
        else if (c=='D') nx++;
        else if (c=='L') ny--;
        else if (c=='R') ny++;
        if (nx>=0&&nx<n&&ny>=0&&ny<m&&g[nx][ny]=='1') { x=nx; y=ny; }
        if (!vis[x*m+y]) { vis[x*m+y]=1; ++seen; }
    }
    if (x!=er || y!=ec || seen!=b) { cout<<"POINTS 0\n"; return 0; }
    long long len=(long long)S.size();
    double P;
    if (len==0) P=100.0;
    else {
        double B=12.0*(double)b*(double)max(n,m);
        double L=60.0*max(0.0,2.0-(double)len/B);
        if (L<=60.0) P=L;
        else P=min(100.0,60.0+log(B/(double)len));
    }
    if(!isfinite(P))P=0;
    P=max(0.0,min(100.0,P));
    cout.setf(ios::fixed); cout<<setprecision(10);
    cout<<"POINTS "<<P<<"\n";
    return 0;
}
