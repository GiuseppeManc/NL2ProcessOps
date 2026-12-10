
def process(operator_request):
    if operator_request == "search operation":
        result = SearchOperation.call()
        return result
    else:
        return "Invalid request"

if __name__ == "__main__":
    operator_request = "search operation"  # Example input
    output = process(operator_request)
    print(output)