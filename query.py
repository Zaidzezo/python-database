from exceptions import InvalidQueryError, UnsupportedOperatorError

operators = {
    "$gt": lambda a, b: a > b,
    "$gte": lambda a, b: a >= b,
    "$lt": lambda a, b: a < b,
    "$lte": lambda a, b: a <= b,
}


def validate_query(query, operators=operators):
    if not isinstance(query, dict):
        raise TypeError("Query must be a dictionary.")

    for key, value in query.items():
        if not isinstance(key, str):
            raise InvalidQueryError("Query field names must be strings.")

        if key == "$or":
            if not isinstance(value, list):
                raise InvalidQueryError(
                    "$or operator requires a list of queries."
                )

            for subquery in value:
                validate_query(subquery)

        elif key.startswith("$"):
            raise UnsupportedOperatorError(
                f"Unsupported operator: {key}"
            )

        elif (
            isinstance(value, dict)
            and value
            and all(isinstance(k, str) and k.startswith("$") for k in value.keys())
        ):
            for operator, operand in value.items():
                if operator not in operators:
                    raise UnsupportedOperatorError(
                        f"Unsupported operator: {operator}"
                    )

                if type(operand) not in (int, float, str):
                    raise InvalidQueryError(
                        f"Operand must be a number or string, got {type(operand)}"
                    )

        elif isinstance(value, dict):
            validate_query(value)


def evaluate_query(document, key, value):
    if key == "$or":
        if not isinstance(value, list):
            raise InvalidQueryError(
                "$or operator requires a list of queries."
            )

        return any(
            match_query(document, subquery)
            for subquery in value
        )

    elif (
        isinstance(value, dict)
        and value
        and all(isinstance(k, str) and k.startswith("$") for k in value.keys())
    ):
        if key not in document:
            return False

        for operator, operand in value.items():
            if not apply_operator(operator, operand, document[key]):
                return False

        return True

    elif isinstance(value, dict):
        if key not in document:
            return False

        if not isinstance(document[key], dict):
            return False

        return match_query(document[key], value)

    else:
        if key not in document:
            return False

        if isinstance(document[key], bool) != isinstance(value, bool):
            return False

        return document[key] == value


def match_query(document, query):
    for key, value in query.items():
        if not evaluate_query(document, key, value):
            return False

    return True


def apply_operator(operator, operand, stored):
    if type(stored) not in (int, float, str):
        return False

    if type(operand) == str and type(stored) == str:
        return operators[operator](stored, operand)

    elif type(operand) in (int, float) and type(stored) in (int, float):
        return operators[operator](stored, operand)

    return False