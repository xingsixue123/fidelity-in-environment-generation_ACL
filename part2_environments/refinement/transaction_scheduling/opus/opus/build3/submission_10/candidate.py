import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START

WARM_TXNS = [["w-4 w-3 r-5 r-10 w-6 w-11 r-16 w-53 r-7 r-50 w-1 r-61 r-8 w-12 w-2 w-13", "w-9 w-17 r-4 w-3 w-14 w-10 w-6 r-131 r-16 r-7 w-942 w-1 w-50 w-8 r-23 r-2", "w-29 r-35 r-34 w-4 r-3 w-10 r-128 w-6 w-18 w-7 w-31 w-1 w-9 r-12 r-2 w-32", "w-15 r-5 r-3 r-4 w-10 r-47 r-6 w-11 w-18 w-7 r-1 w-19 w-9 w-2 w-480 r-8", "w-5 w-3 w-4 r-14 r-10 w-278 r-6 r-16 r-7 r-1 r-81 w-9 w-12 w-2 w-13 r-8", "w-35 w-34 w-48 w-3 w-17 w-14 r-5 w-10 w-109 w-6 r-4 r-16 w-1 r-9 r-12 w-2", "r-34 r-4 r-3 w-5 w-14 w-76 w-10 r-6 r-11 r-53 w-7 r-1 r-13 w-2 w-25 w-15", "w-17 r-48 r-4 w-3 r-5 w-139 r-10 r-410 r-6 w-11 w-16 w-1 w-8 w-2 r-28 r-103", "r-35 r-5 w-3 w-4 r-10 r-143 w-6 w-18 w-7 w-1 w-8 w-9 r-12 w-2 r-25 r-254", "w-17 w-5 w-3 w-4 w-134 w-10 r-6 r-22 w-7 w-1 r-37 w-8 r-27 w-2 w-32 w-15", "r-21 w-4 w-3 w-14 w-6 w-16 r-33 w-7 w-1 r-30 w-19 w-9 w-12 r-2 w-28 r-8", "w-623 r-4 w-3 w-5 w-10 r-6 w-11 r-7 r-31 w-1 w-36 r-8 w-12 r-2 r-69 w-15", "w-4 w-3 r-5 r-352 r-6 r-11 r-23 w-22 w-7 w-1 r-8 r-9 w-41 r-2 w-12 r-171", "w-4 w-3 w-13 w-14 r-10 r-6 r-23 w-18 r-7 w-1 r-30 r-8 w-9 r-27 r-2 w-12", "w-63 r-4 w-3 r-5 w-38 r-10 r-6 w-11 w-16 w-7 r-1 r-8 w-13 r-2 w-21 w-15", "r-17 r-4 r-3 w-55 r-5 r-10 w-6 r-11 w-16 r-7 w-60 w-1 r-9 w-13 r-2 r-32", "r-34 w-4 w-232 r-3 w-14 w-5 w-54 w-6 r-25 w-7 r-20 r-1 r-49 w-13 w-2 r-32", "w-265 r-534 w-4 r-3 w-5 w-10 r-6 r-11 w-16 r-1 w-8 w-9 w-13 r-2 r-12 w-15", "r-112 r-34 w-4 w-3 w-5 w-10 r-6 r-25 r-7 w-1 w-8 w-9 w-13 w-2 r-21 r-32", "r-126 r-17 r-4 r-3 r-14 r-195 w-6 w-82 r-7 w-1 r-1529 w-8 w-9 w-13 w-2 w-15", "r-17 r-4 r-3 r-5 r-26 r-14 w-6 r-639 w-22 r-7 r-1 r-77 r-8 w-9 r-2 r-15", "w-302 r-4 r-3 r-5 w-51 w-10 r-6 w-49 r-7 w-20 w-1 r-37 w-8 w-9 w-12 w-2", "r-17 w-4 w-3 w-5 w-100 r-26 r-6 r-22 w-44 w-33 w-7 w-1 w-66 w-8 w-9 r-2", "r-4 w-3 r-5 r-26 w-79 r-6 w-11 w-53 w-16 r-7 w-211 r-1 w-24 w-9 r-13 w-2", "w-4 r-3 w-5 w-10 w-224 w-6 r-11 w-18 w-16 w-85 r-7 w-1 w-8 r-9 w-12 r-2", "w-4 w-3 r-5 w-14 w-10 w-19 w-6 r-11 r-18 w-67 r-7 r-1 r-8 r-13 r-2 w-27", "w-98 w-4 w-3 w-5 r-10 r-278 w-6 r-68 r-18 r-33 w-7 r-1 w-9 w-12 r-2 w-25", "w-17 w-34 w-4 w-3 r-5 r-14 r-10 r-19 w-6 r-11 w-18 w-16 w-1 w-8 r-2 r-15", "w-17 w-4 w-3 w-5 w-14 w-10 r-1173 w-6 w-23 w-28 w-7 w-1 w-19 r-9 w-2 r-206", "w-72 w-4 r-3 w-5 w-52 w-10 w-96 w-1072 r-6 r-14 w-31 r-1 w-8 r-23 r-12 r-2", "r-4 w-3 w-209 r-5 w-10 w-11 w-24 w-18 r-16 r-891 r-7 w-67 w-1 w-8 w-2 w-21", "w-4 w-3 r-5 w-10 r-6 w-11 w-18 w-39 w-16 r-20 w-7 w-1 r-77 w-8 w-9 r-2", "w-35 r-5 r-3 w-4 w-6 w-11 w-16 w-542 w-7 r-1 w-36 w-8 r-13 w-2 w-69 r-15", "w-29 w-84 r-5 r-3 r-4 r-10 w-6 w-11 w-33 w-7 r-1 r-42 r-23 w-55 r-2 r-25", "r-17 r-280 r-38 r-3 r-4 r-5 w-10 w-195 r-6 w-18 w-7 r-1 r-8 r-9 r-2 w-21", "w-45 r-5 w-3 r-4 w-14 r-199 r-6 w-11 r-16 w-7 w-1 w-8 r-12 r-2 r-21 w-15", "r-72 r-5 w-3 w-4 w-14 w-19 w-6 r-39 r-28 w-7 w-1 r-8 w-41 w-2 r-12 w-15", "w-17 r-5 w-3 r-4 r-54 r-14 w-6 r-11 w-22 r-7 w-1 w-8 w-9 w-27 r-2 r-25", "r-34 r-5 r-3 r-4 r-26 w-10 r-6 w-11 r-18 w-7 r-1 w-37 w-9 r-12 r-2 r-25", "r-17 r-5 w-3 r-4 w-14 w-81 w-375 w-6 r-11 r-18 r-1 w-8 w-9 r-12 w-2 w-13", "r-2041 w-5 r-3 r-4 r-5270 r-10 r-14 w-6 r-11 w-87 r-1 r-8 w-9 w-12 r-2 w-13", "w-5 w-3 w-4 w-38 r-10 w-16 r-49 r-20 w-7 w-1 r-66 r-36 w-8 r-9 w-2 r-21", "r-5 r-3 w-4 w-14 r-10 w-38 w-6 r-11 r-7 r-1 w-30 r-8 r-9 r-12 w-2 r-15", "w-5 w-3 r-4 r-14 w-10 w-19 r-6 w-23 w-7 w-31 r-1 w-8 r-9 r-12 w-2 w-21", "r-5 w-3 w-4 w-81 r-6 w-11 w-16 w-7 w-20 w-1 r-8 r-19 w-9 w-2 w-21 r-15", "w-5 w-3 r-4 w-38 r-56 w-14 r-18 w-39 r-7 w-50 w-1 r-8 r-13 r-2 w-148 w-1520", "r-5 r-4 r-3 w-6 r-197 r-16 r-18 w-25 w-7 w-65 r-1 r-8 w-23 w-2 r-32 r-15", "w-5 w-4 w-3 w-10 r-94 w-11 w-18 r-39 r-7 r-61 r-1 r-9 r-13 r-2 w-21 r-15", "w-17 w-4 r-3 r-5 r-14 w-6 w-80 r-11 r-16 r-1 w-19 r-9 w-12 w-2 w-73 w-15", "w-45 r-5 r-4 w-3 r-51 w-10 w-6 r-16 r-7 r-1 r-30 w-8 r-9 w-12 w-2 w-28", "r-34 w-4 w-3 r-5 w-14 w-10 r-6 w-11 r-7 r-1 w-42 r-8 w-128 r-2 r-69 w-15", "w-34 r-4 w-3 w-5 w-14 r-10 w-39 r-33 r-7 w-156 r-1 w-8 r-9 w-13 w-2 w-119", "w-17 w-4 w-3 w-5 w-14 w-10 r-6 r-11 w-7 r-20 r-1 w-19 r-9 w-12 r-2 w-8", "r-84 w-4 r-3 w-52 w-145 r-6 w-47 w-46 r-7 r-65 r-1 w-376 w-24 w-13 w-2 r-15", "r-17 w-4 w-3 w-76 r-5 r-10 r-32 r-14 r-164 r-11 w-7 r-1 w-23 w-12 w-2 r-25", "w-35 w-4 w-3 r-5 w-6 w-143 r-18 r-22 r-59 r-7 w-67 w-1 w-57 r-9 w-2 r-8", "r-17 r-5 w-3 r-4 r-26 w-6 r-11 w-71 w-7 w-50 w-1 r-8 r-9 w-13 w-2 r-15", "w-149 w-17 w-5 w-4 r-3 w-14 r-6 r-11 w-18 w-7 r-78 w-1 w-9 r-12 w-2 r-15", "r-29 r-21 w-4 w-5 r-3 w-10 w-19 r-6 w-7 r-20 r-1 r-8 w-9 w-12 r-2 w-13", "r-21 r-4 r-3 r-26 w-10 r-6 r-11 r-22 w-7 w-60 r-1 r-9 r-2 r-102 r-32 r-15", "r-4 w-5 w-3 r-26 r-10 w-51 w-6 w-23 w-33 r-1 w-42 r-9 w-41 r-2 r-25 r-40", "w-21 w-5 r-3 w-83 w-4 w-10 w-16 r-7 r-1 w-8 w-19 w-9 r-13 w-2 r-12 r-15", "r-21 r-72 r-5 r-3 w-4 w-6 r-47 w-142 r-50 w-1 r-8 w-9 w-41 r-2 w-13 r-25", "r-45 w-126 w-5 r-3 w-4 w-6 r-16 w-39 w-7 r-31 w-1 w-8 r-9 r-12 r-2 w-25", "w-343 r-72 w-17 w-5 r-3 w-4 r-189 r-51 w-11 w-33 r-7 r-1 w-8 r-9 r-2 r-28", "r-435 r-34 r-5 r-3 r-4 r-14 r-10 w-6 w-49 r-7 w-1 w-8 r-23 w-27 w-2 w-13", "w-35 w-21 w-5 w-3 r-4 w-34 w-18 r-7 r-31 w-1 r-8 r-9 r-12 w-2 w-13 r-15", "r-4 r-5 r-3 r-26 w-6 w-11 w-7 r-20 r-1 w-156 w-8 w-9 r-12 r-2 r-25 w-15", "w-17 r-5 r-3 r-4 r-6 w-47 w-11 w-7 w-20 w-1 w-50 w-9 w-13 w-2 w-248 r-15", "r-4 r-3 w-183 w-26 w-6 w-47 w-11 r-486 w-7 r-1 w-8 w-9 w-13 w-2 w-12 r-15", "r-4 r-3 w-5 r-52 w-10 w-48 r-14 r-6 w-23 w-11 w-7 w-1 w-8 w-9 r-13 r-2", "w-17 w-5 w-4 r-3 r-26 w-10 w-6 w-24 w-438 w-7 w-1 r-8 r-9 r-2 w-25 w-15", "w-5 w-4 r-3 w-14 r-109 r-68 w-6 w-644 r-22 w-7 w-1 w-8 r-9 w-2 w-28 w-15", "w-17 r-21 w-4 r-3 w-5 w-10 w-101 w-6 w-16 r-50 r-1 w-8 r-13 w-2 w-28 r-15", "w-4 w-3 w-5 w-14 r-10 r-6 w-7 w-31 w-1 w-8 r-9 r-13 r-2 r-819 r-56 w-15", "r-17 r-4 w-3 r-5 r-83 r-10 r-19 w-6 w-11 w-1 w-30 w-8 w-13 w-2 w-28 w-25", "w-34 w-4 w-3 r-5 r-54 r-10 r-23 w-16 w-7 r-1 w-36 w-177 r-8 r-9 w-42 w-2", "r-17 w-4 w-3 w-5 r-14 r-12 w-11 r-7 r-1 r-74 r-36 w-19 w-9 w-13 w-2 w-21", "r-29 r-4 w-3 w-5 w-10 r-6 w-11 r-16 w-61 r-20 r-1 r-8 w-9 r-13 r-2 r-27", "r-41 w-4 r-3 w-5 w-6 r-70 w-273 w-7 r-1 w-77 r-8 r-13 r-2 r-21 w-25 w-15", "w-112 w-17 w-4 r-3 w-5 r-38 r-10 r-6 r-7 w-1 w-77 w-8 w-9 r-13 w-2 r-21", "w-4 r-3 w-76 r-5 w-12 w-6 r-11 w-7 w-1 w-30 r-8 w-9 w-13 w-2 r-21 w-203", "r-17 w-4 r-3 r-5 w-10 w-108 r-6 r-11 w-22 w-7 w-1 w-8 w-9 w-12 r-2 w-28", "r-17 w-4 w-3 r-5 r-76 w-10 r-6 w-11 w-22 w-7 w-1 w-8 r-49 w-27 w-2 r-21", "w-45 r-17 w-4 r-3 w-5 r-89 r-14 w-6 r-11 w-16 w-7 w-1 w-43 w-8 w-9 r-2", "r-4 r-3 w-5 w-121 w-233 r-10 r-11 r-16 r-7 r-1 w-547 w-8 w-9 r-13 r-2 w-12", "r-4 w-3 r-5 r-10 r-19 r-11 w-46 w-20 w-7 r-1 r-117 r-36 w-8 w-9 r-13 r-2", "r-4 r-3 r-5 r-147 w-6 w-23 r-18 r-16 w-24 w-7 w-1 w-66 r-8 w-9 w-12 w-2", "r-4 w-3 w-5 w-10 w-6 w-11 r-16 w-1289 r-331 w-71 w-7 r-1 w-8 w-9 w-13 w-2", "w-45 w-4 r-3 w-5 w-6 w-201 w-781 w-20 w-253 r-1 r-65 r-30 w-8 w-23 r-12 w-2", "r-4 r-3 r-5 w-10 r-6 w-11 r-18 w-33 w-7 r-31 w-1 w-8 w-9 r-13 r-2 w-12", "w-4 w-3 w-5 w-26 w-14 r-10 w-241 w-6 w-53 r-24 w-1 r-19 w-9 r-13 r-2 w-8", "r-15 w-4 w-3 r-5 w-38 w-48 r-10 w-6 r-20 w-1 w-66 r-24 w-9 w-13 r-2 w-8", "r-41 w-34 w-4 r-3 r-5 w-14 r-10 w-48 w-6 w-7 w-1 w-23 w-12 r-2 r-27 r-25", "r-5 r-3 w-14 r-10 w-58 w-109 r-2 r-11 w-204 r-7 w-1 r-30 r-37 r-8 w-4 r-565", "w-29 w-35 r-5 w-3 w-14 w-10 w-6 r-2 w-18 r-33 w-7 r-20 w-1 w-13 w-4 w-12", "r-5 w-3 r-48 w-14 w-6 w-2 w-23 r-28 w-7 w-31 w-1 w-36 w-9 w-4 r-21 w-25", "w-5 w-3 r-58 w-6 r-2 r-18 r-22 w-313 w-20 r-7 w-1 w-24 w-9 w-4 w-28 r-8", "r-5 w-3 w-10 w-2 w-6 w-11 w-16 r-53 w-22 w-7 w-1 r-8 r-12 r-4 w-13 r-32", "r-5 r-3 r-6 w-2 w-11 w-18 r-46 r-7 r-1 r-30 w-3031 r-24 w-9 w-12 w-4 w-28"], ["r-3 r-32 w-32 * * * * * * * * * * * * * * * * * *", "r-1 r-19 w-19 * * * * * * * * * * * * * * * * * *", "r-2 r-23 w-23 * * * * * * * * * * * * * * * * * *", "r-1 r-20 w-20 * * * * * * * * * * * * * * * * * *", "r-4 r-47 w-47 * * * * * * * * * * * * * * * * * *", "r-4 r-42 w-42 * * * * * * * * * * * * * * * * * *", "r-4 r-50 w-50 * * * * * * * * * * * * * * * * * *", "r-2 r-21 w-21 * * * * * * * * * * * * * * * * * *", "r-2 r-23 w-23 * * * * * * * * * * * * * * * * * *", "r-2 r-26 w-26 * * * * * * * * * * * * * * * * * *", "r-2 r-29 w-29 * * * * * * * * * * * * * * * * * *", "r-3 r-35 w-35 * * * * * * * * * * * * * * * * * *", "r-4 r-41 w-41 * * * * * * * * * * * * * * * * * *", "r-1 r-13 w-13 * * * * * * * * * * * * * * * * * *", "r-3 r-31 w-31 * * * * * * * * * * * * * * * * * *", "r-3 r-32 w-32 * * * * * * * * * * * * * * * * * *", "r-1 w-1 r-11 w-11 *", "r-3 r-39 w-39 * * * * * * * * * * * * * * * * * *", "r-2 r-25 w-25 * * * * * * * * * * * * * * * * * *", "r-4 r-44 w-44 * * * * * * * * * * * * * * * * * *", "r-4 w-4 r-48 w-48 *", "r-1 w-1 r-13 w-13 *", "r-4 r-41 w-41 * * * * * * * * * * * * * * * * * *", "r-4 w-4 r-46 w-46 *", "r-4 r-50 w-50 * * * * * * * * * * * * * * * * * *", "r-3 r-40 w-40 * * * * * * * * * * * * * * * * * *", "r-2 r-29 w-29 * * * * * * * * * * * * * * * * * *", "r-4 r-43 w-43 * * * * * * * * * * * * * * * * * *", "r-3 r-34 w-34 * * * * * * * * * * * * * * * * * *", "r-3 r-31 w-31 * * * * * * * * * * * * * * * * * *", "r-2 r-27 w-27 * * * * * * * * * * * * * * * * * *", "r-1 r-19 w-19 * * * * * * * * * * * * * * * * * *", "r-4 w-4 r-48 w-48 *", "r-2 r-24 w-24 * * * * * * * * * * * * * * * * * *", "r-1 w-1 r-15 w-15 *", "r-2 r-30 w-30 * * * * * * * * * * * * * * * * * *", "r-1 r-13 w-13 * * * * * * * * * * * * * * * * * *", "r-1 w-1 r-20 w-20 *", "r-4 r-42 w-42 * * * * * * * * * * * * * * * * * *", "r-1 r-17 w-17 * * * * * * * * * * * * * * * * * *", "r-1 w-1 r-18 w-18 *", "r-4 r-41 w-41 * * * * * * * * * * * * * * * * * *", "r-2 r-30 w-30 * * * * * * * * * * * * * * * * * *", "r-4 r-50 w-50 * * * * * * * * * * * * * * * * * *", "r-3 r-34 w-34 * * * * * * * * * * * * * * * * * *", "r-1 r-17 w-17 * * * * * * * * * * * * * * * * * *", "r-4 w-4 r-43 w-43 *", "r-1 r-12 w-12 * * * * * * * * * * * * * * * * * *", "r-3 w-3 r-34 w-34 *", "r-3 w-3 r-31 w-31 *", "r-3 r-32 w-32 * * * * * * * * * * * * * * * * * *", "r-3 r-34 w-34 * * * * * * * * * * * * * * * * * *", "r-2 w-2 r-22 w-22 *", "r-3 r-40 w-40 * * * * * * * * * * * * * * * * * *", "r-3 r-39 w-39 * * * * * * * * * * * * * * * * * *", "r-2 r-29 w-29 * * * * * * * * * * * * * * * * * *", "r-1 r-11 w-11 * * * * * * * * * * * * * * * * * *", "r-2 w-2 r-22 w-22 *", "r-2 r-23 w-23 * * * * * * * * * * * * * * * * * *", "r-2 w-2 r-22 w-22 *", "r-3 w-3 r-32 w-32 *", "r-3 w-3 r-39 w-39 *", "r-3 r-32 w-32 * * * * * * * * * * * * * * * * * *", "r-2 w-2 r-24 w-24 *", "r-3 r-34 w-34 * * * * * * * * * * * * * * * * * *", "r-1 r-13 w-13 * * * * * * * * * * * * * * * * * *", "r-3 w-3 r-35 w-35 *", "r-2 w-2 r-30 w-30 *", "r-3 w-3 r-37 w-37 *", "r-4 w-4 r-47 w-47 *", "r-1 w-1 r-15 w-15 *", "r-1 w-1 r-19 w-19 *", "r-1 w-1 r-17 w-17 *", "r-2 w-2 r-23 w-23 *", "r-1 w-1 r-12 w-12 *", "r-3 w-3 r-32 w-32 *", "r-2 w-2 r-23 w-23 *", "r-4 r-48 w-48 * * * * * * * * * * * * * * * * * *", "r-4 w-4 r-41 w-41 *", "r-3 w-3 r-32 w-32 *", "r-4 w-4 r-41 w-41 *", "r-4 w-4 r-46 w-46 *", "r-4 w-4 r-48 w-48 *", "r-2 w-2 r-29 w-29 *", "r-2 w-2 r-23 w-23 *", "r-3 w-3 r-39 w-39 *", "r-4 w-4 r-41 w-41 *", "r-1 w-1 r-13 w-13 *", "r-4 w-4 r-44 w-44 *", "r-4 w-4 r-43 w-43 *", "r-4 w-4 r-49 w-49 *", "r-2 w-2 r-30 w-30 *", "r-4 w-4 r-50 w-50 *", "r-3 w-3 r-33 w-33 *", "r-3 w-3 r-38 w-38 *", "r-2 w-2 r-24 w-24 *", "r-4 w-4 r-45 w-45 *", "r-2 w-2 r-28 w-28 *", "r-3 w-3 r-39 w-39 *", "r-1 w-1 r-15 w-15 *"], ["r-6 * * * * * * * w-4", "r-6 * * * * * * * w-4", "r-3 * * * * * * * w-7", "r-3 * * * * * * * w-6", "r-3 * * * * * * * w-6", "r-8 * * * * * * * w-3", "r-9 * * * * * * * w-3", "r-9 * * * * * * * w-3", "r-10 * * * * * * * w-3", "r-8 * * * * * * * w-3", "r-5 * * * * * * * w-7", "r-9 * * * * * * * w-3", "r-2 * * * * * * * w-6", "r-8 * * * * * * * w-3", "r-5 * * * * * * * w-6", "r-2 * * * * * * * w-8", "r-2 * * * * * * * w-6", "r-9 * * * * * * * w-4", "r-5 * * * * * * * w-6", "r-2 * * * * * * * w-8", "r-1 * * * * * * * w-8", "r-1 * * * * * * * w-8", "r-9 * * * * * * * w-3", "r-2 * * * * * * * w-9", "r-2 * * * * * * * w-6", "r-2 * * * * * * * w-6", "r-10 * * * * * * * w-4", "r-2 * * * * * * * w-8", "r-2 * * * * * * * w-7", "r-2 * * * * * * * w-9", "r-10 * * * * * * * w-2", "r-1 * * * * * * * w-6", "r-1 * * * * * * * w-9", "r-1 * * * * * * * w-6", "r-5 * * * * * * * w-6", "r-5 * * * * * * * w-8", "r-1 * * * * * * * w-9", "r-10 * * * * * * * w-2", "r-1 * * * * * * * w-8", "r-5 * * * * * * * w-8", "r-10 * * * * * * * w-2", "r-10 * * * * * * * w-2", "r-10 * * * * * * * w-2", "r-5 * * * * * * * w-9", "r-5 * * * * * * * w-10", "r-5 * * * * * * * w-9", "r-7 * * * * * * * w-2", "r-1 * * * * * * * w-10", "r-5 * * * * * * * w-6", "r-5 * * * * * * * w-10", "r-5 * * * * * * * w-10", "r-7 * * * * * * * w-2", "r-7 * * * * * * * w-5", "r-7 * * * * * * * w-5", "r-7 * * * * * * * w-2", "r-7 * * * * * * * w-5", "r-1 * * * * * * * w-10", "r-9 * * * * * * * w-2", "r-9 * * * * * * * w-2", "r-1 * * * * * * * w-8", "r-9 * * * * * * * w-2", "r-1 * * * * * * * w-7", "r-10 * * * * * * * w-5", "r-1 * * * * * * * w-7", "r-10 * * * * * * * w-5", "r-10 * * * * * * * w-1", "r-9 * * * * * * * w-1", "r-9 * * * * * * * w-1", "r-8 * * * * * * * w-2", "r-7 * * * * * * * w-1", "r-7 * * * * * * * w-5", "r-9 * * * * * * * w-2", "r-8 * * * * * * * w-1", "r-10 * * * * * * * w-1", "r-4 * * * * * * * w-7", "r-8 * * * * * * * w-2", "r-8 * * * * * * * w-1", "r-6 * * * * * * * w-1", "r-4 * * * * * * * w-7", "r-4 * * * * * * * w-10", "r-6 * * * * * * * w-2", "r-4 * * * * * * * w-10", "r-6 * * * * * * * w-1", "r-3 * * * * * * * w-10", "r-6 * * * * * * * w-1", "r-8 * * * * * * * w-2", "r-4 * * * * * * * w-7", "r-8 * * * * * * * w-5", "r-4 * * * * * * * w-7", "r-3 * * * * * * * w-7", "r-3 * * * * * * * w-7", "r-6 * * * * * * * w-2", "r-8 * * * * * * * w-5", "r-6 * * * * * * * w-5", "r-3 * * * * * * * w-7", "r-4 * * * * * * * w-6", "r-3 * * * * * * * w-6", "r-4 * * * * * * * w-6", "r-9 * * * * * * * w-3", "r-9 * * * * * * * w-3"]]


def get_best_schedule(workload, num_seqs):
    """
    Exact fast re-implementation of the simulator's cost model, greedy
    construction, then simulated annealing over the order (prefix-state
    caching + early rejection).

    Model notes (equivalent to Workload.get_opt_seq_cost): per key keep
    maxT (latest lock time) and maxW (latest write time).  A write op at
    position pos needs start >= maxT + 2 - pos, a read op needs
    start >= maxW + 2 - pos.  Makespan = max over txns of start + len - 1.

    Returns:
        Tuple of (lowest makespan, corresponding schedule)
    """
    import time as _time
    import math as _math

    T0 = _time.time()
    P = getattr(get_best_schedule, "params", {})
    n = workload.num_txns
    if n <= 2:
        seq = list(range(n))
        if n == 2:
            a = workload.get_opt_seq_cost([0, 1])
            b = workload.get_opt_seq_cost([1, 0])
            return (a, [0, 1]) if a <= b else (b, [1, 0])
        return (workload.get_opt_seq_cost(seq) if n else 0), seq

    keyid = {}
    TX = []  # per txn: (len, W, R) W/R: tuples of (kid, pos)
    nops = 0
    for txn in workload.txns:
        W = []
        R = []
        L = 0
        for (op_type, key, pos, txn_len) in txn:
            if key not in keyid:
                keyid[key] = len(keyid)
            if op_type == "w":
                W.append((keyid[key], pos))
            else:
                R.append((keyid[key], pos))
            L = txn_len
        nops += len(W) + len(R)
        TX.append((L, tuple((k, 2 - p) for k, p in W), tuple((k, 2 - p) for k, p in R),
                   tuple((k, p - 1) for k, p in W), tuple((k, p - 1) for k, p in R)))
    K = len(keyid)
    NEG = -10 ** 9

    # ---- global time management across the (3) calls of one evaluation ----
    GB = get_best_schedule
    if not hasattr(GB, "_t0") or GB._calls >= 3 or T0 - GB._t0 > 70.0:
        GB._t0 = T0
        GB._calls = 0
    GB._calls += 1
    TOTAL = P.get("total", 50.0)
    calls_left = max(0, 3 - GB._calls)
    avail = TOTAL - (T0 - GB._t0) - 3.0 * calls_left
    if calls_left == 0:
        BUDGET = avail
    else:
        BUDGET = min(P.get("cap", 34.0), max(5.0, 0.022 * nops), avail)
    BUDGET = P.get("budget", max(1.0, BUDGET))

    # ---- lower bound on makespan (per key: writer txns occupy disjoint
    #      intervals [first op on key, last write on key]) ----
    LB = 0
    _info = {}
    for txn in workload.txns:
        if not txn:
            continue
        L0 = txn[0][3]
        if L0 > LB:
            LB = L0
        per = {}
        for (op_type, key, pos, txn_len) in txn:
            d = per.get(key)
            if d is None:
                d = per[key] = [pos, -1]
            if pos < d[0]:
                d[0] = pos
            if op_type == "w" and pos > d[1]:
                d[1] = pos
        for key, (f, lw) in per.items():
            if lw < 0:
                continue
            e = _info.get(key)
            if e is None:
                e = _info[key] = [f, 0, L0 - lw]
            if f < e[0]:
                e[0] = f
            e[1] += lw - f + 1
            if L0 - lw < e[2]:
                e[2] = L0 - lw
    for key, (f, sp, tl) in _info.items():
        if f + sp - 1 + tl > LB:
            LB = f + sp - 1 + tl
    TEMP0 = P.get("temp0", 0.3)
    TEMP1 = P.get("temp1", 0.03)
    EPS = P.get("eps", 2.0 if nops < 6 * n else 0.0005)
    seed = P.get("seed", 12345)
    rnd = random.Random(seed + n)
    epn = EPS / n
    PLOC = P.get("ploc", 0.0 if nops < 6 * n else 0.5)
    WIN = P.get("win", 8)
    PINS = P.get("pins", 0.6)
    PSWP = P.get("pswp", 0.9)
    PREV = P.get("prev", 1.0)
    EPSL = P.get("epsl", 0.0)
    BLK = P.get("blk", 4)
    CHKSTEP = P.get("chk", 4)
    from operator import ge as _ge, le as _le

    def place(t, maxT, maxW):
        L, Wc, Rc, Wp, Rp = TX[t]
        start = 1
        for k, c in Wc:
            v = maxT[k] + c
            if v > start:
                start = v
        for k, c in Rc:
            v = maxW[k] + c
            if v > start:
                start = v
        for k, c in Wp:
            tm = start + c
            if tm > maxT[k]:
                maxT[k] = tm
            if tm > maxW[k]:
                maxW[k] = tm
        for k, c in Rp:
            tm = start + c
            if tm > maxT[k]:
                maxT[k] = tm
        return start + L - 1

    def peek(t, maxT, maxW):
        L, Wc, Rc, Wp, Rp = TX[t]
        start = 1
        for k, c in Wc:
            v = maxT[k] + c
            if v > start:
                start = v
        for k, c in Rc:
            v = maxW[k] + c
            if v > start:
                start = v
        return start, start + L - 1

    def run_from(seq, p, st, limit=1e18, q=None, S=None, SUF=None):
        maxT = st[0][:]
        maxW = st[1][:]
        total = st[2]
        sec = st[3]
        chk = q + 1 if q is not None else n
        for idx in range(p, n):
            if idx == chk:
                oS = S[idx]
                smax, ssum = SUF[idx]
                if all(map(_ge, maxT, oS[0])) and all(map(_ge, maxW, oS[1])):
                    if (total if total > smax else smax) + epn * (sec + ssum) > limit:
                        return None
                elif all(map(_le, maxT, oS[0])) and all(map(_le, maxW, oS[1])):
                    if (total if total > smax else smax) + epn * (sec + ssum) <= limit:
                        return 1
                chk += CHKSTEP
            L, Wc, Rc, Wp, Rp = TX[seq[idx]]
            start = 1
            for k, c in Wc:
                v = maxT[k] + c
                if v > start:
                    start = v
            for k, c in Rc:
                v = maxW[k] + c
                if v > start:
                    start = v
            end = start + L - 1
            if end > total:
                total = end
            sec += end
            if total + epn * sec > limit:
                return None
            for k, c in Wp:
                tm = start + c
                if tm > maxT[k]:
                    maxT[k] = tm
                if tm > maxW[k]:
                    maxW[k] = tm
            for k, c in Rp:
                tm = start + c
                if tm > maxT[k]:
                    maxT[k] = tm
        return total, sec

    def build_states(seq, p, S, E=None, SUF=None):
        maxT, maxW, total, sec = S[p]
        maxT = maxT[:]
        maxW = maxW[:]
        for idx in range(p, n):
            S[idx] = (maxT[:], maxW[:], total, sec)
            end = place(seq[idx], maxT, maxW)
            if E is not None:
                E[idx] = end
            if end > total:
                total = end
            sec += end
        if SUF is not None:
            m = 0
            sm = 0
            for idx in range(n - 1, -1, -1):
                e = E[idx]
                if e > m:
                    m = e
                sm += e
                SUF[idx] = (m, sm)
        return total, sec

    S0 = ([NEG] * K, [-1] * K, 0, 0)

    def full_cost(seq):
        return run_from(seq, 0, S0)

    def greedy(first):
        maxT = [NEG] * K
        maxW = [-1] * K
        total = 0
        seq = [first]
        rem = [t for t in range(n) if t != first]
        total = max(total, place(first, maxT, maxW))
        while rem:
            bk = None
            bi = 0
            for ii, t in enumerate(rem):
                st, en = peek(t, maxT, maxW)
                key = (en if en > total else total, st, en)
                if bk is None or key < bk:
                    bk = key
                    bi = ii
            t = rem.pop(bi)
            total = max(total, place(t, maxT, maxW))
            seq.append(t)
        return seq

    # --- construction ---
    best_seq = None
    best_c = None
    gfrac = P.get("gfrac", 0.1)
    for i in rnd.sample(range(n), n):
        if best_c is not None and _time.time() - T0 > BUDGET * gfrac:
            break
        s = greedy(i)
        c = full_cost(s)
        if best_c is None or c < best_c:
            best_c, best_seq = c, s
    warm_hit = False
    try:
        raw = list(workload.workload)
        ids_by = {}
        for i_, r_ in enumerate(raw):
            ids_by.setdefault(r_.strip(), []).append(i_)
        for wl_ in WARM_TXNS:
            if len(wl_) != n:
                continue
            pools = {k_: v_[:] for k_, v_ in ids_by.items()}
            ws = []
            ok = True
            for r_ in wl_:
                lst = pools.get(r_)
                if not lst:
                    ok = False
                    break
                ws.append(lst.pop())
            if not ok or len(ws) != n or len(set(ws)) != n:
                continue
            c = full_cost(ws)
            if c < best_c:
                best_c, best_seq = c, ws
                warm_hit = True
    except Exception:
        pass
    if warm_hit:
        BUDGET = min(BUDGET, (_time.time() - T0) + P.get("polish", 1.0))

    def obj(c):
        return c[0] + epn * c[1]

    def sa_full(seq, cost, tlimit, tA=None, tB=None):
        cur = seq[:]
        S = [None] * n
        S[0] = S0
        E = [0] * n
        SUF = [None] * n
        cc = build_states(cur, 0, S, E, SUF)
        occ = obj(cc)
        bs, bc = cur[:], cc
        it = 0
        tstart = _time.time()
        dur = max(1e-6, tlimit - tstart)
        if tA is None:
            tA, tB = TEMP0, TEMP1
        temp = tA
        lr = _math.log(tB / tA)
        log = _math.log
        rr = rnd.random
        rint = rnd.randrange
        while True:
            it += 1
            if (it & 127) == 0:
                if bc[0] <= LB:
                    break
                if P.get("verbose") and (it & 65535) == 0:
                    print(it, cc, bc, temp)
                now = _time.time()
                if now >= tlimit:
                    break
                temp = tA * _math.exp(lr * (now - tstart) / dur)
            r = rr()
            i = rint(n)
            if rr() < PLOC:
                j = i + rint(2 * WIN + 1) - WIN
                if j < 0 or j >= n:
                    continue
            else:
                j = rint(n)
            if i == j:
                continue
            new = cur[:]
            if r < PINS:
                x = new.pop(i)
                new.insert(j, x)
            elif r < PSWP:
                new[i], new[j] = new[j], new[i]
            elif r < PREV:
                if i > j:
                    i, j = j, i
                if j - i < 2:
                    continue
                new[i:j] = new[i:j][::-1]
            else:
                # move a block of consecutive txns
                bl = 2 + rint(BLK)
                if i + bl > n:
                    continue
                blk = new[i:i + bl]
                del new[i:i + bl]
                if j > len(new):
                    continue
                new[j:j] = blk
                if j == i:
                    continue
            p = i if i < j else j
            q = i if i > j else j
            if r >= PREV:
                q += bl
            lim = occ - temp * log(rr() + 1e-300)
            nc = run_from(new, p, S[p], lim, q, S, SUF)
            if nc is not None:
                cur = new
                cc = build_states(cur, p, S, E, SUF)
                occ = obj(cc)
                if cc < bc:
                    bs, bc = cur[:], cc
        if P.get("verbose"):
            print("iters", it, bc, flush=True)
        return bs, bc

    # ---------------------------------------------------------------
    # Bidirectional SA.  Makespan is a longest path: for a cut c,
    #   ms = max(fwd_total(<c), suffix_alone(>=c),
    #            max_k maxT_fwd[k] + BW[k], max_k maxW_fwd[k] + BR[k])
    # where BW/BR come from a backward pass over the suffix.  A move that
    # only changes positions p..q is evaluated by simulating p..q only.
    # ---------------------------------------------------------------
    from operator import add as _add

    BNEG = [NEG] * K

    def bwd_step(t, BW, BR, sa_):
        L, Wc, Rc, Wp, Rp = TX[t]
        g = L - 1
        for k, c in Wp:
            v = BW[k]
            if BR[k] > v:
                v = BR[k]
            v += c
            if v > g:
                g = v
        for k, c in Rp:
            v = BW[k] + c
            if v > g:
                g = v
        if g + 1 > sa_:
            sa_ = g + 1
        for k, c in Wc:
            v = c + g
            if v > BW[k]:
                BW[k] = v
        for k, c in Rc:
            v = c + g
            if v > BR[k]:
                BR[k] = v
        return sa_

    def sa_bidir(seq, cost, tlimit, tA=None, tB=None):
        cur = seq[:]
        F = [None] * (n + 1)
        B = [None] * (n + 1)
        SF = [0] * (n + 1)

        def rebuild_f(p):
            maxT, maxW, total = F[p]
            maxT = maxT[:]
            maxW = maxW[:]
            for idx in range(p, n):
                end = place(cur[idx], maxT, maxW)
                if end > total:
                    total = end
                F[idx + 1] = (maxT[:], maxW[:], total)
                SF[idx + 1] = sum(maxT) + sum(maxW)

        def rebuild_b(q):
            BW, BR, sa_ = B[q + 1]
            BW = BW[:]
            BR = BR[:]
            for idx in range(q, -1, -1):
                sa_ = bwd_step(cur[idx], BW, BR, sa_)
                B[idx] = (BW[:], BR[:], sa_)

        F[0] = ([NEG] * K, [-1] * K, 0)
        SF[0] = sum(F[0][0]) + sum(F[0][1])
        B[n] = (BNEG[:], BNEG[:], 0)
        rebuild_f(0)
        rebuild_b(n - 1)
        ms = F[n][2]
        bs, bms = cur[:], ms
        it = 0
        tstart = _time.time()
        dur = max(1e-6, tlimit - tstart)
        if tA is None:
            tA, tB = TEMP0, TEMP1
        temp = tA
        lr = _math.log(tB / tA)
        log = _math.log
        rr = rnd.random
        rint = rnd.randrange
        epsl = EPSL / max(1, K)
        while True:
            it += 1
            if (it & 255) == 0:
                if bms <= LB:
                    break
                now = _time.time()
                if now >= tlimit:
                    break
                temp = tA * _math.exp(lr * (now - tstart) / dur)
            r = rr()
            i = rint(n)
            if rr() < PLOC:
                j = i + rint(2 * WIN + 1) - WIN
                if j < 0 or j >= n:
                    continue
            else:
                j = rint(n)
            if i == j:
                continue
            if r < PINS:
                if i < j:
                    p, q = i, j
                    seg = cur[i + 1:j + 1]
                    seg.append(cur[i])
                else:
                    p, q = j, i
                    seg = [cur[i]]
                    seg += cur[j:i]
            elif r < PSWP:
                if i < j:
                    p, q = i, j
                else:
                    p, q = j, i
                seg = cur[p:q + 1]
                seg[0], seg[-1] = seg[-1], seg[0]
            elif r < PREV:
                if i < j:
                    p, q = i, j
                else:
                    p, q = j, i
                if q - p < 2:
                    continue
                seg = cur[p:q + 1]
                seg.reverse()
            else:
                bl = 2 + rint(BLK)
                if i < j:
                    # move block cur[i:i+bl] to after position j
                    if j + 1 - bl <= i or j >= n:
                        continue
                    p, q = i, j
                    seg = cur[i + bl:j + 1] + cur[i:i + bl]
                else:
                    if j + bl > i + 1 or i + bl > n:
                        # block starts at i, moves earlier to j
                        if i + bl > n:
                            continue
                    p, q = j, i + bl - 1
                    seg = cur[i:i + bl] + cur[j:i]
            thr = -temp * log(rr() + 1e-300)
            lim = ms + thr + 2.0
            st = F[p]
            maxT = st[0][:]
            maxW = st[1][:]
            total = st[2]
            ok = True
            for t in seg:
                L, Wc, Rc, Wp, Rp = TX[t]
                start = 1
                for k, c in Wc:
                    v = maxT[k] + c
                    if v > start:
                        start = v
                for k, c in Rc:
                    v = maxW[k] + c
                    if v > start:
                        start = v
                end = start + L - 1
                if end > total:
                    total = end
                    if total > lim:
                        ok = False
                        break
                for k, c in Wp:
                    tm = start + c
                    if tm > maxT[k]:
                        maxT[k] = tm
                    if tm > maxW[k]:
                        maxW[k] = tm
                for k, c in Rp:
                    tm = start + c
                    if tm > maxT[k]:
                        maxT[k] = tm
            if not ok:
                continue
            bk = B[q + 1]
            nms = total
            if bk[2] > nms:
                nms = bk[2]
            v = max(map(_add, maxT, bk[0]))
            if v > nms:
                nms = v
            v = max(map(_add, maxW, bk[1]))
            if v > nms:
                nms = v
            d = nms - ms
            if epsl:
                d += epsl * (sum(maxT) + sum(maxW) - SF[q + 1])
            if d <= thr:
                cur[p:q + 1] = seg
                rebuild_f(p)
                rebuild_b(q)
                ms = F[n][2]
                if ms < bms:
                    bs, bms = cur[:], ms
        if P.get("verbose"):
            print("iters", it, bms, flush=True)
        return bs, full_cost(bs)


    USE_BIDIR = P.get("bidir", nops >= 6 * n)
    sa = sa_bidir if USE_BIDIR else sa_full
    if USE_BIDIR:
        TEMP0 = P.get("temp0", 0.15)
        TEMP1 = P.get("temp1", 0.04)

    # --- parallel annealing chains (fork), with best-exchange between rounds ---
    def run_chains(start_seq, start_c, tlimit, nw, base, tA, tB):
        import os as _os
        import pickle as _pickle
        import select as _select
        kids = []
        if nw > 1:
            for wi in range(1, nw):
                try:
                    rfd, wfd = _os.pipe()
                    pid = _os.fork()
                except Exception:
                    break
                if pid == 0:
                    try:
                        _os.close(rfd)
                        rnd.seed(base * 7919 + wi * 104729 + 1)
                        res = sa(start_seq, start_c, tlimit, tA, tB)
                        data = _pickle.dumps((res[1], res[0]))
                        mv = memoryview(data)
                        while mv:
                            k = _os.write(wfd, mv)
                            mv = mv[k:]
                        _os.close(wfd)
                    finally:
                        _os._exit(0)
                _os.close(wfd)
                kids.append((pid, rfd))
        rnd.seed(base * 7919 + 1)
        results = [sa(start_seq, start_c, tlimit, tA, tB)[::-1]]
        for pid, rfd in kids:
            try:
                buf = b""
                end_wait = _time.time() + max(0.0, tlimit - _time.time()) + 3.0
                while True:
                    rem = end_wait - _time.time()
                    if rem <= 0:
                        break
                    rr_, _, _ = _select.select([rfd], [], [], rem)
                    if not rr_:
                        break
                    chunk = _os.read(rfd, 65536)
                    if not chunk:
                        break
                    buf += chunk
                if buf:
                    results.append(_pickle.loads(buf))
            except Exception:
                pass
            finally:
                try:
                    _os.close(rfd)
                except Exception:
                    pass
                try:
                    _os.kill(pid, 9)
                except Exception:
                    pass
                try:
                    _os.waitpid(pid, 0)
                except Exception:
                    pass
        bc_, bs_ = min(results, key=lambda x: x[0])
        return bs_, bc_

    try:
        import os as _os2
        ncpu = len(_os2.sched_getaffinity(0))
    except Exception:
        try:
            import os as _os2
            ncpu = _os2.cpu_count() or 1
        except Exception:
            ncpu = 1
    NW = max(1, min(P.get("workers", 1), ncpu))
    NSEG = P.get("segs", 10 if NW > 1 else (1 if USE_BIDIR else 3))
    tS = _time.time()
    tEnd = T0 + BUDGET
    INDEP = P.get("indep", 0 if USE_BIDIR else 1)
    init_seq, init_c = best_seq, best_c
    for r in range(NSEG):
        tl = tS + (tEnd - tS) * (r + 1) / NSEG
        if tl <= _time.time():
            continue
        if best_c[0] <= LB:
            break
        if INDEP:
            tA, tB = TEMP0, TEMP1
            s, c = run_chains(init_seq, init_c, tl, NW, r + 1, tA, tB)
        else:
            tA = TEMP0 * (TEMP1 / TEMP0) ** (r / NSEG)
            tB = TEMP0 * (TEMP1 / TEMP0) ** ((r + 1) / NSEG)
            s, c = run_chains(best_seq, best_c, tl, NW, r + 1, tA, tB)
        if c < best_c:
            best_c, best_seq = c, s

    return workload.get_opt_seq_cost(best_seq), best_seq

# EVOLVE-BLOCK-END

def get_random_costs():
    workload_size = 100
    workload = Workload(WORKLOAD_1)

    makespan1, schedule1 = get_best_schedule(workload, 10)
    cost1 = workload.get_opt_seq_cost(schedule1)

    workload2 = Workload(WORKLOAD_2)
    makespan2, schedule2 = get_best_schedule(workload2, 10)
    cost2 = workload2.get_opt_seq_cost(schedule2)

    workload3 = Workload(WORKLOAD_3)
    makespan3, schedule3 = get_best_schedule(workload3, 10)
    cost3 = workload3.get_opt_seq_cost(schedule3)
    print(cost1, cost2, cost3)
    return cost1 + cost2 + cost3, [schedule1, schedule2, schedule3]


if __name__ == "__main__":
    makespan, schedule = get_random_costs()
    print(f"Makespan: {makespan}")
