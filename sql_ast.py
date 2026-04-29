from abc import ABC, abstractmethod
from typing import Tuple, List, Optional
from enum import Enum


class AstNode(ABC):
    @property
    def childs(self) -> Tuple['AstNode', ...]:
        return ()

    @abstractmethod
    def __str__(self) -> str:
        pass

    @property
    def tree(self) -> List[str]:
        res = [str(self)]
        childs = self.childs

        if not childs:
            return res

        for i, child in enumerate(childs):
            ch0, ch = '├', '│'
            if i == len(childs) - 1:
                ch0, ch = '└', ' '

            child_lines = child.tree
            for j, s in enumerate(child_lines):
                if j == 0:
                    res.append(f"{ch0}─ {s}")
                else:
                    res.append(f"{ch}  {s}")
        return res


class ExprNode(AstNode):
    pass


class GroupNode(AstNode):
    def __init__(self, name: str, items: List[AstNode]):
        self.name = name
        self.items = items

    @property
    def childs(self) -> Tuple[AstNode, ...]:
        return tuple(self.items)

    def __str__(self) -> str:
        return self.name


class SelectNode(AstNode):
    def __init__(self, select_list: List[ExprNode], from_list: List[AstNode],
                 where: Optional[ExprNode] = None, order_by: Optional[ExprNode] = None,
                 group_by: Optional[ExprNode] = None, having: Optional[ExprNode] = None, limit: Optional[int] = None):
        self.select_list = select_list
        self.from_list = from_list
        self.where = where
        self.order_by = order_by
        self.group_by = group_by
        self.having = having
        self.limit = limit

    @property
    def childs(self) -> Tuple[AstNode, ...]:
        childs = []
        if self.select_list:
            childs.append(GroupNode("SELECT", self.select_list))
        if self.from_list:
            childs.append(GroupNode("FROM", self.from_list))
        if self.where:
            childs.append(GroupNode("WHERE", [self.where]))
        if self.order_by:
            childs.append(GroupNode("ORDER BY", [self.order_by])) #добавить пустое
        if self.group_by:
            childs.append(GroupNode("GROUP BY", [self.group_by]))
        if self.having:
            childs.append(GroupNode("HAVING", [self.having]))
        if self.limit is not None:
            childs.append(GroupNode(f"LIMIT {self.limit}", []))  # Empty list, limit is leaf
        return tuple(childs)

    def __str__(self) -> str:
        return ".."


class TableRefNode(AstNode):
    def __init__(self, name: str, alias: Optional[str] = None):
        self.name = name
        self.alias = alias

    @property
    def childs(self) -> Tuple[AstNode, ...]:
        return ()

    def __str__(self) -> str:
        if self.alias:
            return f"{self.name} → {self.alias}"
        return self.name


class QualifiedIdentNode(ExprNode):
    def __init__(self, table_name: str, column_name: str):
        self.table_name = table_name
        self.column_name = column_name

    @property
    def childs(self) -> Tuple[AstNode, ...]:
        return ()

    def __str__(self) -> str:
        return f"{self.table_name} → {self.column_name}"


class StarNode(ExprNode):
    def __init__(self):
        pass

    def __str__(self) -> str:
        return "*"

    @property
    def childs(self) -> Tuple[AstNode, ...]:
        return ()


class AggregateFunction(Enum):
    COUNT = 'COUNT'
    SUM = 'SUM'
    AVG = 'AVG'
    MIN = 'MIN'
    MAX = 'MAX'
    DISTINCT = 'DISTINCT'


class AggregateNode(ExprNode):
    def __init__(self, func: AggregateFunction, arg: ExprNode):
        self.func = func
        self.arg = arg

    @property
    def childs(self) -> Tuple[ExprNode, ...]:
        return (self.arg,)

    def __str__(self) -> str:
        return f"{self.func.value}"


class UniqNode(ExprNode):
    def __init__(self, func: AggregateFunction, arg: ExprNode):
        self.func = func
        self.arg = arg

    @property
    def childs(self) -> Tuple[ExprNode, ...]:
        return (self.arg,)

    def __str__(self) -> str:
        return f"{self.func}"


class NumNode(ExprNode):
    def __init__(self, num: float):
        self.num = float(num)

    def __str__(self) -> str:
        return str(self.num)

    @property
    def childs(self) -> Tuple[AstNode, ...]:
        return ()

class StringNode(ExprNode):
    def __init__(self, s: str):
        self.s = str(s)

    def __str__(self) -> str:
        return str(self.s)

    @property
    def childs(self) -> Tuple[AstNode, ...]:
        return ()

class IdentNode(ExprNode):
    def __init__(self, name: str):
        self.name = str(name)

    def __str__(self) -> str:
        return self.name

    @property
    def childs(self) -> Tuple[AstNode, ...]:
        return ()


# class LikeNode(ExprNode):
#      def __init__(self, left: ExprNode, pattern: str):
#          self.left = left
#          self.pattern = pattern
#
#      @property
#      def childs(self) -> Tuple[ExprNode, ...]:
#          return (self.left,)
#
#      def __str__(self) -> str:
#          return f"LIKE '{self.pattern}'"
class JoinType(Enum):
    INNER = 'INNER JOIN'
    LEFT = 'LEFT JOIN'
    RIGHT = 'RIGHT JOIN'
    FULL = 'FULL JOIN'

class JoinNode(AstNode):
    def __init__(self, join_type: JoinType, left_table: AstNode, right_table: AstNode, on_condition: ExprNode):
        self.join_type = join_type
        self.left_table = left_table
        self.right_table = right_table
        self.on_condition = on_condition

    @property
    def childs(self) -> Tuple[AstNode, ...]:
        return (self.left_table, self.right_table, self.on_condition)

    def __str__(self) -> str:
        return self.join_type.value

class BinOp(Enum):
    ADD = '+'
    SUB = '-'
    MUL = '*'
    DIV = '/'
    REM = '%'
    GT = '>'
    GE = '>='
    LT = '<'
    LE = '<='
    EQ = '='
    NE = '!='
    LOGIC_AND = 'AND'
    LOGIC_OR = 'OR'
    LIKE = 'LIKE'


class BinOpNode(ExprNode):
    def __init__(self, op: BinOp, arg1: ExprNode, arg2: ExprNode):
        self.op = op
        self.arg1 = arg1
        self.arg2 = arg2

    @property
    def childs(self) -> Tuple[ExprNode, ExprNode]:
        return (self.arg1, self.arg2)

    def __str__(self) -> str:
        return str(self.op.value)
