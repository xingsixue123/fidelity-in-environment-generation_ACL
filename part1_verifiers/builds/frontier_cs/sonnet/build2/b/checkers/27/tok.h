// Shared strict whitespace-token reader (copied next to each checker that uses it).
#pragma once
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cstdint>
#include <cmath>
#include <string>
#include <vector>

struct TokReader {
    std::vector<char> buf;
    size_t pos = 0;
    bool tooBig = false, openFail = false;

    // Loads a whole file (up to cap bytes). Returns false when it cannot be opened or is larger than cap.
    bool load(const char* path, size_t cap) {
        FILE* f = fopen(path, "rb");
        if (!f) { openFail = true; return false; }
        static char tmp[1 << 16];
        size_t n;
        while ((n = fread(tmp, 1, sizeof tmp, f)) > 0) {
            if (buf.size() + n > cap) { tooBig = true; break; }
            buf.insert(buf.end(), tmp, tmp + n);
        }
        fclose(f);
        return !tooBig;
    }
    static bool isSpace(char c) { return c == ' ' || c == '\n' || c == '\r' || c == '\t' || c == '\v' || c == '\f'; }
    void skipWs() { while (pos < buf.size() && isSpace(buf[pos])) pos++; }
    bool atEnd() { skipWs(); return pos >= buf.size(); }
    // raw token
    bool next(std::string& t) {
        skipWs();
        if (pos >= buf.size()) return false;
        size_t s = pos;
        while (pos < buf.size() && !isSpace(buf[pos])) pos++;
        t.assign(buf.data() + s, pos - s);
        return true;
    }
    // strict integer: [+-]?digits, fits int64
    bool nextInt(long long& v) {
        skipWs();
        if (pos >= buf.size()) return false;
        size_t p = pos;
        bool neg = false;
        if (buf[p] == '-' || buf[p] == '+') { neg = buf[p] == '-'; p++; }
        size_t ds = p;
        unsigned long long acc = 0;
        bool ovf = false;
        while (p < buf.size() && !isSpace(buf[p])) {
            char c = buf[p];
            if (c < '0' || c > '9') { return false; }
            unsigned d = c - '0';
            if (acc > (~0ULL - d) / 10) ovf = true; else acc = acc * 10 + d;
            p++;
        }
        if (p == ds || ovf) return false;
        if (!neg && acc > (unsigned long long)INT64_MAX) return false;
        if (neg && acc > (unsigned long long)INT64_MAX + 1ULL) return false;
        v = neg ? (long long)(0ULL - acc) : (long long)acc;
        pos = p;
        return true;
    }
    // finite real via strtod; the whole token must be consumed
    bool nextDouble(double& v) {
        skipWs();
        if (pos >= buf.size()) return false;
        size_t s = pos, p = pos;
        while (p < buf.size() && !isSpace(buf[p])) p++;
        size_t len = p - s;
        if (len == 0 || len > 400) return false;
        char tmp[408];
        memcpy(tmp, buf.data() + s, len);
        tmp[len] = 0;
        // reject hex / inf / nan spellings: allow only digits . e E + -
        for (size_t i = 0; i < len; i++) {
            char c = tmp[i];
            if (!((c >= '0' && c <= '9') || c == '.' || c == 'e' || c == 'E' || c == '+' || c == '-')) return false;
        }
        char* end = nullptr;
        double d = strtod(tmp, &end);
        if (end == tmp || *end != 0) return false;
        if (!std::isfinite(d)) return false;
        v = d;
        pos = p;
        return true;
    }
};
