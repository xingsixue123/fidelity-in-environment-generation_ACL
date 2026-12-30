// Comparison side lengths s(n) for problem 42 (unit squares in a square).
// n <= 100: best-known packing side lengths as recorded in the literature
// (E. Friedman's "Packing Unit Squares in Squares" survey table), written
// from memory with ~4-6 significant decimals -- see DECISIONS.md.
// n > 100: s(n) = 2 * s(ceil(n/4)), as required by the statement.
#pragma once
#include <cmath>

namespace sref {

inline double small(int n) {
    int r = (int)std::lround(std::sqrt((double)n));
    if (r * r == n) return (double)r;
    const double h = std::sqrt(0.5);  // 1/sqrt(2)
    switch (n) {
        case 2: case 3: return 2.0;
        case 5: return 2.0 + h;                 // 2.707107
        case 6: case 7: case 8: return 3.0;
        case 10: return 3.0 + h;                // 3.707107
        case 11: return 3.877084;
        case 12: case 13: case 14: case 15: return 4.0;
        case 17: return 4.675533;
        case 18: return 3.5 + std::sqrt(7.0) / 2.0;          // 4.822876
        case 19: return 3.0 + 4.0 * std::sqrt(2.0) / 3.0;    // 4.885618
        case 20: case 21: case 22: case 23: case 24: return 5.0;
        case 26: return 3.5 + 1.5 * std::sqrt(2.0);          // 5.621320
        case 27: return 5.0 + h;                              // 5.707107
        case 28: return 3.0 + 2.0 * std::sqrt(2.0);          // 5.828427
        case 29: return 5.934342;
        case 30: case 31: case 32: case 33: case 34: case 35: return 6.0;
        case 37: return 6.598626;
        case 38: return 6.0 + h;
        case 39: return 6.818859;
        case 40: return 6.859089;
        case 41: return 6.947366;
        case 42: case 43: case 44: case 45: case 46: case 47: case 48: return 7.0;
        case 50: return 7.598626;
        case 51: return 7.0 + h;
        case 52: return 7.823182;
        case 53: return 7.848875;
        case 54: case 55: return 7.987090;
        case 56: case 57: case 58: case 59: case 60: case 61: case 62: case 63: return 8.0;
        case 65: return 8.598626;
        case 66: return 8.0 + h;
        case 67: return 8.823182;
        case 68: return 8.854139;
        case 69: return 8.934342;
        case 70: case 71: return 8.987090;
        case 72: case 73: case 74: case 75: case 76: case 77: case 78: case 79: case 80: return 9.0;
        case 82: return 9.598626;
        case 83: return 9.0 + h;
        case 84: return 9.801700;
        case 85: return 9.860810;
        case 86: return 9.916150;
        case 87: return 9.966220;
        case 88: case 89: return 9.987090;
        default: return 10.0;  // 90..99
    }
}

inline double s(long long n) {
    if (n <= 100) return small((int)n);
    return 2.0 * s((n + 3) / 4);
}

}  // namespace sref
