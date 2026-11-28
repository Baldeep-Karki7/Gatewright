from settings import DEBUG


def start():
    return "debug" if DEBUG else "normal"
