from lark import Lark, Transformer, Token
from sql_ast import *

SQL_GRAMMAR = r"""
%import common.CNAME   -> IDENT
%import common.NUMBER
%import common.WS
%import common.ESCAPED_STRING
%ignore WS

SELECT: "SELECT"i
FROM:   "FROM"i 
WHERE:  "WHERE"i
ORDER: "ORDER BY"i
GROUP: "GROUP BY"i
HAVING: "HAVING"i
LIMIT: "LIMIT"i

AS:     "AS"i
STAR:   "*"
COMMA:  ","
DOT:    "."i 
SEMICOLON: ";"
COUNT: "COUNT"i
SUM:   "SUM"i
AVG:   "AVG"i
MIN:   "MIN"i
MAX:   "MAX"i

join_type: "INNER"i "JOIN"i -> inner_join
         | "LEFT"i "JOIN"i  -> left_join
         | "RIGHT"i "JOIN"i -> right_join
         | "FULL"i "JOIN"i  -> full_join

DISTINCT: "DISTINCT"i

STRING: ESCAPED_STRING

LIKE: "LIKE"i

uniq: DISTINCT expr -> uniq_func

qualified_ident: IDENT DOT IDENT -> qualified_ident

aggregate: (COUNT | SUM | AVG | MIN | MAX) "(" expr ")" -> aggregate_func

?primary: qualified_ident -> ident 
        | IDENT     -> ident
        | NUMBER    -> number
        | STRING    -> string  
        | STAR      -> star
        | uniq
        | aggregate
        | "(" expr ")" -> parens

?mul: primary
    | mul "*" primary    -> mul
    | mul "/" primary    -> div
    | mul "%" primary    -> rem

?add: mul
    | add "+" mul        -> add
    | add "-" mul        -> sub

?compare: add
    | compare "LIKE" add -> like
    | compare ">"  add    -> gt
    | compare ">=" add    -> ge
    | compare "<"  add    -> lt
    | compare "<=" add    -> le
    | compare "="  add    -> eq
    | compare "!=" add    -> ne

?logic: compare
    | logic "AND"i compare -> logic_and
    | logic "OR"i  compare -> logic_or

?expr: logic

select_item: expr | STAR
select_list: select_item (COMMA select_item)*
?table_ref: IDENT (AS? IDENT)?                    -> simple_table
         | table_ref join_type table_ref "ON" expr -> join
table_list: table_ref (COMMA table_ref)*

select_stmt: SELECT select_list FROM table_list (WHERE expr)? (ORDER expr)? (GROUP expr)? (HAVING expr)? (LIMIT NUMBER)? SEMICOLON? -> select_stmt

?start: select_stmt
"""

parser = Lark(SQL_GRAMMAR, start="start")

class SQLASTBuilder(Transformer):
    def select_stmt(self, args):
        select_list = None
        from_list = None
        where = None
        order_by = None
        group_by = None
        having = None
        limit = None

        i = 0
        while i < len(args):
            if isinstance(args[i], Token) and args[i].type == 'SELECT':
                i += 1
                continue
            elif isinstance(args[i], list) and select_list is None:
                select_list = args[i]
                i += 1
                continue
            elif isinstance(args[i], Token) and args[i].type == 'FROM':
                i += 1
                continue
            elif isinstance(args[i], list) and from_list is None:
                from_list = args[i]
                i += 1
                continue
            elif isinstance(args[i], Token) and args[i].type == 'WHERE':
                i += 1
                if i < len(args):
                    where = args[i]
                i += 1
                continue
            elif isinstance(args[i], Token) and args[i].type == 'ORDER':
                i += 1
                if i < len(args):
                    order_by = args[i]
                i += 1
                continue
            elif isinstance(args[i], Token) and args[i].type == 'GROUP':
                i += 1
                if i < len(args):
                    group_by = args[i]
                i += 1
                continue
            elif isinstance(args[i], Token) and args[i].type == 'HAVING':
                i += 1
                if i < len(args):
                    having = args[i]
                i += 1
                continue
            elif isinstance(args[i], Token) and args[i].type == 'LIMIT':
                limit_token = args[i + 1] if i + 1 < len(args) else None
                limit = NumNode(limit_token.value) if limit_token else None  # NumNode вместо int
                i += 2
                continue
            else:
                i += 1

        if select_list is None or from_list is None:
            raise Exception("Не удалось найти select_list или from_list")

        return SelectNode(select_list, from_list, where, order_by, group_by, having, limit)

    def select_list(self, args):
        result = []
        for arg in args:
            if not (isinstance(arg, Token) and arg.type == 'COMMA'):
                result.append(arg)
        return result

    def simple_table(self, args):
        name_token = args[0]
        table_name = name_token.value
        alias_name = None
        if len(args) > 1:
            next_arg = args[1]
            if isinstance(next_arg, Token) and next_arg.type == 'AS':
                if len(args) > 2:
                    alias_name = args[2].value
            else:
                alias_name = next_arg.value
        return TableRefNode(table_name, alias_name)

    def join(self, args):
        left_table = args[0]  # table_ref (recursive)
        join_type = args[1] if isinstance(args[1], JoinType) else None
        right_table = args[2]  # table_ref
        on_condition = args[-1]  # expr after "ON"

        # Fallback: handle older parse shapes where join_type wasn't converted.
        if join_type is None:
            maybe_tokens = args[1]
            if not isinstance(maybe_tokens, list):
                maybe_tokens = [maybe_tokens]
            join_type_str = ' '.join(getattr(t, "value", str(t)).upper() for t in maybe_tokens)
            join_type_map = {
                'INNER JOIN': JoinType.INNER,
                'LEFT JOIN': JoinType.LEFT,
                'RIGHT JOIN': JoinType.RIGHT,
                'FULL JOIN': JoinType.FULL
            }
            join_type = join_type_map.get(join_type_str, JoinType.INNER)

        return JoinNode(join_type, left_table, right_table, on_condition)

    def inner_join(self, args):
        return JoinType.INNER

    def left_join(self, args):
        return JoinType.LEFT

    def right_join(self, args):
        return JoinType.RIGHT

    def full_join(self, args):
        return JoinType.FULL



    def select_item(self, args):
        return args[0]

    def table_list(self, args):
        result = []
        for arg in args:
            if not (isinstance(arg, Token) and arg.type == 'COMMA'):
                result.append(arg)
        return result

    def table_ref(self, args):
        name_token = args[0]
        table_name = name_token.value

        if len(args) > 1:
            alias_token = args[1]
            alias_name = alias_token.value
        else:
            alias_name = None

        return TableRefNode(table_name, alias_name)

    def aggregate_func(self, args):
        func_token = args[0]
        expr = args[1]

        func_name = func_token.value.upper()
        func_map = {
            'COUNT': AggregateFunction.COUNT,
            'SUM': AggregateFunction.SUM,
            'AVG': AggregateFunction.AVG,
            'MIN': AggregateFunction.MIN,
            'MAX': AggregateFunction.MAX,
        }

        func = func_map.get(func_name)
        if not func:
            raise Exception(f"Неизвестная агрегатная функция: {func_name}")

        return AggregateNode(func, expr)

    def uniq_func(self, args):
        func_token = args[0]
        expr = args[1]
        func_name = func_token.value.upper()
        return UniqNode(func_name, expr)

    def ident(self, args):
        arg = args[0]

        if isinstance(arg, QualifiedIdentNode):
            return arg

        # Обычный IDENT token
        if isinstance(arg, Token) and arg.type == 'IDENT':
            return IdentNode(arg.value)

        raise ValueError(f"Неожиданный аргумент в ident: {type(arg)} {arg}")

    def qualified_ident(self, args):
        table_token = args[0]
        dot_token = args[1]
        col_token = args[2]
        return QualifiedIdentNode(table_token.value, col_token.value)

    def simple_table(self, args):
        name_token = args[0]
        table_name = name_token.value

        alias_name = None
        if len(args) > 1:
            next_arg = args[1]
            if isinstance(next_arg, Token) and next_arg.type == 'AS':
                if len(args) > 2:
                    alias_name = args[2].value
            else:
                alias_name = next_arg.value

        return TableRefNode(table_name, alias_name)

    def number(self, args):
        token = args[0]
        return NumNode(token.value)

    def string(self, args):
        token = args[0]
        value = token.value[1:-1]
        return IdentNode(value)

    def star(self, args):
        return StarNode()

    def parens(self, args):
        return args[0]

    def get_bin_op(self, name, arg1, arg2):
        op_map = {
            'mul': BinOp.MUL, 'div': BinOp.DIV, 'rem': BinOp.REM,
            'add': BinOp.ADD, 'sub': BinOp.SUB,
            'gt': BinOp.GT, 'ge': BinOp.GE, 'lt': BinOp.LT, 'le': BinOp.LE,
            'eq': BinOp.EQ, 'ne': BinOp.NE,
            'logic_and': BinOp.LOGIC_AND, 'logic_or': BinOp.LOGIC_OR,
            'like': BinOp.LIKE
        }
        op = op_map[name]
        return BinOpNode(op, arg1, arg2)

    def mul(self, args):
        return self.get_bin_op('mul', args[0], args[1])

    def div(self, args):
        return self.get_bin_op('div', args[0], args[1])

    def rem(self, args):
        return self.get_bin_op('rem', args[0], args[1])

    def add(self, args):
        return self.get_bin_op('add', args[0], args[1])

    def sub(self, args):
        return self.get_bin_op('sub', args[0], args[1])

    def gt(self, args):
        return self.get_bin_op('gt', args[0], args[1])

    def ge(self, args):
        return self.get_bin_op('ge', args[0], args[1])

    def lt(self, args):
        return self.get_bin_op('lt', args[0], args[1])

    def le(self, args):
        return self.get_bin_op('le', args[0], args[1])

    def eq(self, args):
        return self.get_bin_op('eq', args[0], args[1])

    def ne(self, args):
        return self.get_bin_op('ne', args[0], args[1])

    def logic_and(self, args):
        return self.get_bin_op('logic_and', args[0], args[1])

    def logic_or(self, args):
        return self.get_bin_op('logic_or', args[0], args[1])

    def like(self, args):
        return self.get_bin_op('like', args[0], args[1])


def parse_sql(prog: str):
    tree = parser.parse(prog)
    ast = SQLASTBuilder().transform(tree)
    return ast
