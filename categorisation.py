CATEGORIES = ['Food','Shopping','Groceries','Education','Transportation','Entertainment',
              'Healthcare','Rent','Subscriptions','Other','Income','Transfer']
KEYWORDS = {
    'Food': ('swiggy','zomato','cafe','canteen','pizza','lunch'),
    'Shopping': ('amazon','myntra','clothing'),
    'Groceries': ('grocer','supermarket','blinkit'),
    'Education': ('fees','university','books','college'),
    'Transportation': ('uber','ola','metro','bus','fuel'),
    'Entertainment': ('movie','cinema','concert'),
    'Healthcare': ('clinic','pharmacy','hospital'),
    'Rent': ('rent',),
    'Subscriptions': ('netflix','spotify','subscription')
}

def categorise(name, notes, kind):
    if kind != 'Expense':
        return kind
    description = f'{name} {notes}'.casefold()
    return next((category for category, words in KEYWORDS.items()
                 if any(word in description for word in words)), 'Other')
