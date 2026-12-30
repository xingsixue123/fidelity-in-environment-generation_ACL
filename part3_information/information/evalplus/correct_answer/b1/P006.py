from typing import List


def parse_nested_parens(paren_string: str) -> List[int]:
    """ Input to this function is a string represented multiple groups for nested parentheses separated by spaces.
    For each of the group, output the deepest level of nesting of parentheses.
    E.g. (()()) has maximum two levels of nesting while ((())) has three.

    >>> parse_nested_parens('(()()) ((())) () ((())()())')
    [2, 3, 1, 3]
    """
    # Split the string into groups by spaces
    groups = paren_string.split()
    # Initialize a list to store the results
    results = []
    # Loop through each group
    for group in groups:
        # Initialize count and max_count
        count, max_count = 0, 0
        # Loop through each character in the group
        for char in group:
            # If it's a left parenthesis, increment count
            if char == '(':
                count += 1
            # If it's a right parenthesis, decrement count
            elif char == ')':
                count -= 1
            # Update max_count if count is greater
            max_count = max(max_count, count)
        # Append max_count to the results
        results.append(max_count)
    # Return the results
    return results

