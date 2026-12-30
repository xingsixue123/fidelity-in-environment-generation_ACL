
def sort_array(arr):
    """
    In this Kata, you have to sort an array of non-negative integers according to
    number of ones in their binary representation in ascending order.
    For similar number of ones, sort based on decimal value.

    It must be implemented like this:
    >>> sort_array([1, 5, 2, 3, 4]) == [1, 2, 3, 4, 5]
    >>> sort_array([-2, -3, -4, -5, -6]) == [-6, -5, -4, -3, -2]
    >>> sort_array([1, 0, 2, 3, 4]) [0, 1, 2, 3, 4]
    """
    # First, we'll convert each integer to its binary representation, count the number of ones,
    # and store the result along with the original integer in a tuple.
    # We'll then sort these tuples, first by the count of ones, and then by the original integer.
    # Finally, we'll extract the original integers from the sorted list of tuples.

    arr = [(str(bin(i)).count('1'), i) for i in arr]
    arr.sort()
    arr = [i[1] for i in arr]

    return arr
