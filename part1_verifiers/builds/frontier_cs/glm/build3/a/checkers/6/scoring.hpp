#ifndef SCORING_HPP
#define SCORING_HPP

#include <algorithm>
#include <cmath>
#include <iomanip>
#include <iostream>

inline void print_points(double points) {
    points = std::max(0.0, std::min(100.0, points));
    std::cout << std::fixed << std::setprecision(6) << points << std::endl;
    std::cout.flush();
}

inline double minimizing_score(long long x, long long reference) {
    if (x <= 0 || reference <= 0) return 0.0;
    double xd = static_cast<double>(x);
    double rd = static_cast<double>(reference);
    return std::min(100.0, 60.0 + std::log(rd / xd));
}

#endif
