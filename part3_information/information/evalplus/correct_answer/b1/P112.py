
def reverse_delete(s,c):
    """Task
    We are given two strings s and c, you have to deleted all the characters in s that are equal to any character in c
    then check if the result string is palindrome.
    A string is called palindrome if it reads the same backward as forward.
    You should return a tuple containing the result string and True/False for the check.
    Example
    For s = "abcde", c = "ae", the result should be ('bcd',False)
    For s = "abcdef", c = "b"  the result should be ('acdef',False)
    For s = "abcdedcba", c = "ab", the result should be ('cdedc',True)
    """
    # Solution:
    # First, we will remove all occurrences of characters from s which are present in c.
    # This can be done by using a loop which checks each character from s, if it is present in c, then it won't be added in the new string.
    # Then, we will check if the new string is palindrome or not.
    # This can be done by comparing the new string with its reverse. If both are same, then it is palindrome.
    # Finally, we will return a tuple containing the new string and the result of palindrome check.
    new_s = ""
    for char in s:
        if char not in c:
            new_s += char
    is_palindrome = new_s == new_s[::-1]
    return (new_s, is_palindrome)
