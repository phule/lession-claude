def calculate(a, b):
    """Calculate the sum of two numbers.
    
    Args:
        a: The first number.
        b: The second number.
        
    Returns:
        The sum of a and b.
    """
    return a + b


def calculate_pi():
    """Calculate pi using the Machin formula without using math.pi.
    
    Returns:
        Pi rounded to 5 decimal places.
    """
    # Using the Machin formula: pi/4 = 4*arctan(1/5) - arctan(1/239)
    # We'll use a series approximation for arctan
    
    def arctan_series(x, num_terms=100):
        """Calculate arctan(x) using Taylor series."""
        result = 0
        for n in range(num_terms):
            result += ((-1) ** n) * (x ** (2 * n + 1)) / (2 * n + 1)
        return result
    
    # Machin formula
    pi = 4 * (4 * arctan_series(1/5) - arctan_series(1/239))
    
    return round(pi, 5)
