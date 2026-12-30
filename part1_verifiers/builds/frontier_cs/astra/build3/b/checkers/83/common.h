#pragma once
#include <bits/stdc++.h>
#include <fcntl.h>
#include <sys/stat.h>
#include <unistd.h>
using namespace std;

// Bound all work on untrusted output, including whitespace and single tokens.
struct Reader {
    FILE* f = nullptr;
    static constexpr size_t LIMIT = 64ull << 20;
    size_t bytes = 0, at = 0, count = 0;
    unsigned char buf[65536];
    explicit Reader(const char* path) {
        int fd = open(path, O_RDONLY | O_NONBLOCK | O_CLOEXEC);
        if (fd<0) throw runtime_error("cannot open file");
        struct stat st;
        if (fstat(fd, &st) || !S_ISREG(st.st_mode) || st.st_size > (long long)LIMIT) {
            close(fd); throw runtime_error("file too large or not regular");
        }
        f = fdopen(fd, "rb");
        if (!f) {close(fd);throw runtime_error("cannot open stream");}
    }
    ~Reader() { if (f) fclose(f); }
    int get() {
        if (at == count) {
            count = fread(buf, 1, sizeof(buf), f); at = 0;
            if (!count) return EOF;
        }
        if (++bytes > LIMIT) throw runtime_error("file too large");
        return buf[at++];
    }
    static bool space(int c) { return c == ' ' || (c >= 9 && c <= 13); }
    bool token(string& s, size_t cap=256) {
        s.clear(); int c;
        do { c = get(); } while (space(c));
        if (c == EOF) return false;
        do {
            if (s.size() == cap) throw runtime_error("token too long");
            s.push_back((char)c); c = get();
        } while (c != EOF && !space(c));
        return true;
    }
    string word(size_t cap=256) {
        string s; if (!token(s,cap)) throw runtime_error("missing token"); return s;
    }
    long long integer(long long lo, long long hi) {
        string s = word(); size_t i=0; bool neg=false;
        if (s[i]=='+' || s[i]=='-') neg=s[i++]=='-';
        if (i==s.size()) throw runtime_error("bad integer");
        unsigned long long v=0, lim=neg ? (1ull<<63) : (unsigned long long)LLONG_MAX;
        for (; i<s.size(); ++i) {
            if (s[i]<'0' || s[i]>'9') throw runtime_error("bad integer");
            unsigned d=s[i]-'0';
            if (v>(lim-d)/10) throw runtime_error("integer overflow");
            v=v*10+d;
        }
        long long x = neg ? (v==(1ull<<63) ? LLONG_MIN : -(long long)v) : (long long)v;
        if (x<lo || x>hi) throw runtime_error("integer out of range");
        return x;
    }
    double real() {
        string s=word(); char* end=nullptr;
        double x=strtod(s.c_str(), &end);
        if (end!=s.c_str()+s.size() || end==s.c_str() || !isfinite(x))
            throw runtime_error("bad real");
        return x;
    }
    void finish() { string s; if (token(s)) throw runtime_error("extra output"); }
};
inline void require(bool b) { if (!b) throw runtime_error("invalid output"); }
inline long double upper_score(long double ratio) { return min(100.L,60.L+logl(ratio)); }
inline long double max_score(long double x, long double ref) {
    require(ref>0); return x<=ref ? 60*x/ref : upper_score(x/ref);
}
inline long double min_score(long double x, long double ref) {
    require(ref>0); return x==0 ? 100 : (x>=ref ? 60*ref/x : upper_score(ref/x));
}
template<class F> int checked_main(int argc, char** argv, F solve) {
    long double score=0;
    try {
        require(argc==4);
        Reader in(argv[1]), out(argv[2]);
        score=solve(in,out,argv[3]);
        if (!isfinite(score)) score=0;
    } catch (...) { score=0; }
    cout << fixed << setprecision(12) << "POINTS " << max(0.L,min(100.L,score)) << '\n';
    return 0;
}
