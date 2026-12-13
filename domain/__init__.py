"""滴合 · 公益小额捐赠配捐推荐。按命令和资源名称注册业务入口。"""
from domain import sponsor_handler
from domain import pledge_handler
from domain import recommend_handler
from domain import freeze_handler
from domain import reconcile_handler

ACTIONS = {
    'sponsor': sponsor_handler,
    'pledge': pledge_handler,
    'recommend': recommend_handler,
    'freeze': freeze_handler,
    'reconcile': reconcile_handler,
}
TABLES = {module.TABLE: module.Model for module in ACTIONS.values()}
NAME = '滴合 · 公益小额捐赠配捐推荐'
