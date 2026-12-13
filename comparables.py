import yfinance as yf

COMPARABLE_COMPANIES = {
    'MSFT': 'Microsoft Corporation',
    'GOOGL': "Alphabet",
    'PLTR': 'Palantir'
}

def inspect_company(symbol):
    company = yf.Ticker(symbol)

    print("\nCOMPANY INFORMATION")
    print("=" * 60)

    for key, value in company.info.items():
        print(f"{key}: {value}")


if __name__ == "__main__":
    inspect_company("MSFT")