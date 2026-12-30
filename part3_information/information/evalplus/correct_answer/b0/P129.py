def minPath(grid, k):
    n = len(grid)
    
    # Map each value to its coordinates.
    positions = {}
    for r in range(n):
        for c in range(n):
            positions[grid[r][c]] = (r, c)
    
    directions = ((1, 0), (-1, 0), (0, 1), (0, -1))
    
    current = 1
    result = [current]
    
    for _ in range(k - 1):
        r, c = positions[current]
        best = None
        
        for dr, dc in directions:
            nr, nc = r + dr, c + dc
            if 0 <= nr < n and 0 <= nc < n:
                value = grid[nr][nc]
                if best is None or value < best:
                    best = value
        
        current = best
        result.append(current)
    
    return result
