import unittest
from main import calculate, calculate_pi


class TestCalculate(unittest.TestCase):
    """Test cases for the calculate function."""
    
    def test_calculate_positive_numbers(self):
        """Test calculate with positive numbers."""
        self.assertEqual(calculate(2, 3), 5)
    
    def test_calculate_negative_numbers(self):
        """Test calculate with negative numbers."""
        self.assertEqual(calculate(-2, -3), -5)
    
    def test_calculate_mixed_numbers(self):
        """Test calculate with mixed positive and negative numbers."""
        self.assertEqual(calculate(5, -3), 2)
    
    def test_calculate_zero(self):
        """Test calculate with zero."""
        self.assertEqual(calculate(0, 5), 5)
        self.assertEqual(calculate(5, 0), 5)
        self.assertEqual(calculate(0, 0), 0)
    
    def test_calculate_floats(self):
        """Test calculate with floating point numbers."""
        self.assertAlmostEqual(calculate(1.5, 2.5), 4.0)
        self.assertAlmostEqual(calculate(0.1, 0.2), 0.3, places=5)


class TestCalculatePi(unittest.TestCase):
    """Test cases for the calculate_pi function."""
    
    def test_calculate_pi_returns_number(self):
        """Test that calculate_pi returns a number."""
        result = calculate_pi()
        self.assertIsInstance(result, float)
    
    def test_calculate_pi_correct_value(self):
        """Test that calculate_pi returns approximately 3.14159 (pi rounded to 5 decimals)."""
        result = calculate_pi()
        # Pi rounded to 5 decimal places should be 3.14159
        self.assertEqual(result, 3.14159)
    
    def test_calculate_pi_range(self):
        """Test that calculate_pi returns a value close to actual pi."""
        result = calculate_pi()
        # Pi is approximately 3.14159265359
        # Our result should be between 3.1 and 3.2
        self.assertGreater(result, 3.1)
        self.assertLess(result, 3.2)
    
    def test_calculate_pi_precision(self):
        """Test that the result is rounded to exactly 5 decimal places."""
        result = calculate_pi()
        # Convert to string and check decimal places
        result_str = str(result)
        decimal_part = result_str.split('.')[1] if '.' in result_str else ''
        self.assertLessEqual(len(decimal_part), 5)


if __name__ == '__main__':
    unittest.main()
