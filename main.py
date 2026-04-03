# Импорт НАШЕГО парсера
import sql_parser
import os


def main():
    sql_tests = [
        'SELECT col1, col2 + 1, * FROM table1 t1, table2 WHERE col1 < 10 AND col2 = "abc" ORDER BY col1 GROUP BY col1 HAVING a>b;',
        "SELECT DISTINCT * FROM users u LIMIT 2;",
        'SELECT name FROM users WHERE name LIKE "5";',
        "SELECT COUNT(*),  salary, AVG(DISTINCT age), MIN(score), MAX(score) FROM employees;",
        "SELECT COUNT(department), AVG(salary) FROM employees WHERE salary > 50000;",
        "SELECT name, COUNT(*) FROM users;"
    ]

    for i, sql in enumerate(sql_tests, 1):
        print("\n\n", sql)
        try:
            ast = sql_parser.parse_sql(sql)
            for line in ast.tree:
                print(line)
            print()
        except Exception as e:
            print(e)


if __name__ == "__main__":
    main()