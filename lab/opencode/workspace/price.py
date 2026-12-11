"""Example Corp's price calculator (made up for Lab T4)."""


def total(price, quantity, discount_percent=0):
    """Price for `quantity` items with a discount in percent."""
    subtotal = price * quantity
    return subtotal - subtotal * discount_percent      # bug: the discount is a percent, so this should divide by 100


if __name__ == "__main__":
    print(total(10.0, 3, 10))   # should print 27.0
