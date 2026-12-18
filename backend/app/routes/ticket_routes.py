"""工单路由

权限规则：
  - 管理员：可见所有工单，可执行任意操作（含关闭）
  - 普通用户：仅可见自己提交的工单 或 指派给自己的工单
  - 状态流转操作按角色限制（见各接口注释）

AI指派：
  - 工单可指派给AI（assignee_type='ai'），由AI自动处理
  - AI处理成功 → processed，AI处理失败 → pending_assignment（待指派）
  - 待指派状态下提交人可重新指派给具体的人（reassign）
"""
import os
import uuid
import json
import threading
import logging
from datetime import datetime

from flask import Blueprint, request, jsonify, current_app

from app import db
from app.models.ticket import Ticket, TicketComment, TicketAttachment
from app.models.user import User
from app.models.business_system import BusinessSystem
from app.models.ai_agent import AiAgent
from app.models.ai_config import AiConfig
from app.utils.auth import login_required, admin_required, get_current_user
from app.utils.operation_logger import log_operation

logger = logging.getLogger(__name__)
ticket_bp = Blueprint('ticket', __name__, url_prefix='/api/tickets')

# 状态常量
STATUS_SUBMITTED = 'submitted'
STATUS_RECEIVED = 'received'
STATUS_PROCESSING = 'processing'
STATUS_REJECTED = 'rejected'
STATUS_PROCESSED = 'processed'
STATUS_PENDING_ASSIGNMENT = 'pending_assignment'
STATUS_PENDING_CONFIRMATION = 'pending_confirmation'
STATUS_CLOSED = 'closed'
STATUS_DRAFT = 'draft'

ACTIVE_STATUSES = (STATUS_SUBMITTED, STATUS_RECEIVED, STATUS_PROCESSING, STATUS_PROCESSED, STATUS_REJECTED, STATUS_PENDING_ASSIGNMENT, STATUS_PENDING_CONFIRMATION)

# 状态标签映射
STATUS_LABELS = {
 STATUS_DRAFT: '草稿',
 STATUS_SUBMITTED: '已提交',
 STATUS_RECEIVED: '已接收',
 STATUS_PROCESSING: '处理中',
 STATUS_REJECTED: '拒绝',
 STATUS_PROCESSED: '已处理',
 STATUS_PENDING_ASSIGNMENT: '待指派',
 STATUS_PENDING_CONFIRMATION: '待确认',
 STATUS_CLOSED: '结束',
}

# 进度条阶段顺序：已提交 → 已接收 → 已处理 → 结束
STATUS_STEPS = [STATUS_SUBMITTED, STATUS_RECEIVED, STATUS_PROCESSED, STATUS_CLOSED]

# 状态映射到任务监控的进度百分比
STATUS_PROGRESS = {
    STATUS_SUBMITTED: 20,
    STATUS_RECEIVED: 45,
    STATUS_PROCESSING: 65,
    STATUS_REJECTED: 30,
    STATUS_PROCESSED: 85,
    STATUS_PENDING_ASSIGNMENT: 15,
    STATUS_PENDING_CONFIRMATION: 50,
    STATUS_CLOSED: 100,
}

# AI处理线程池
_ticket_ai_threads = {}


def _generate_ticket_no():
    """生成工单编号 TKyyyyMMdd + 4位序列"""
    today = datetime.utcnow().strftime('%Y%m%d')
    count = Ticket.query.filter(Ticket.ticket_no.like(f'TK{today}%')).count()
    return f'TK{today}{(count + 1):04d}'


def _can_access(ticket, user):
    """用户是否有权访问该工单"""
    if not user:
        return False
    if user.is_admin():
        return True
    return ticket.created_by == user.id or (ticket.assignee_type == 'user' and ticket.assignee_id == user.id)


def _is_assignee(ticket, user):
    return user and ticket.assignee_type == 'user' and ticket.assignee_id == user.id


def _is_creator(ticket, user):
    return user and ticket.created_by == user.id


def _add_comment(ticket, user_id, content, action='comment', is_ai=False, attachment_path=None, attachment_name=None):
    """添加评论记录"""
    if not content and not attachment_path:
        return None
    comment = TicketComment(
        ticket_id=ticket.id,
        user_id=user_id if not is_ai else None,
        content=content,
        action=action,
        is_ai=is_ai,
        attachment_path=attachment_path,
        attachment_name=attachment_name,
    )
    db.session.add(comment)
    return comment


# ── AI处理工单 ──────────────────────────────────────────────

def _execute_export_for_ticket(ticket, result, tool_log_text, app):
    """在工单上下文中实际执行导出任务"""
    from app.services.export_service import ExportService
    script_id = result.get('script_id')
    params = result.get('params', {})
    all_checked = result.get('all_checked', {})
    output_format = result.get('output_format', 'sheets')
    output_dir = app.config['OUTPUT_FOLDER']
    os.makedirs(output_dir, exist_ok=True)

    task = ExportService.create_export_task(
        script_ids=[script_id],
        params_values=params,
        output_format=output_format,
        created_by=ticket.created_by,
    )

    ticket_id = ticket.id

    def on_complete(task_id, status):
        """回调在ExportService后台线程中执行，已有app_context"""
        from app import db as _db
        from app.models.ticket import Ticket as _Ticket, TicketComment as _TC
        try:
            t = _Ticket.query.get(ticket_id)
            if not t:
                logger.error(f'工单{ticket_id}不存在，无法更新导出结果')
                return
            task_status = ExportService.get_task_status(task_id)
            output_file = task_status.get('output_file') if task_status else None
            if status == 'completed' and output_file:
                file_name = os.path.basename(output_file)
                _add_comment(t, None,
                    f'导出任务已完成，请下载附件：{file_name}\n\n---\n**处理过程：**\n{tool_log_text}',
                    'ai_process', is_ai=True,
                    attachment_path=output_file, attachment_name=file_name)
                t.ai_result = f'导出任务已完成，结果文件：{file_name}'
            else:
                _add_comment(t, None,
                    f'导出任务执行失败\n\n---\n**处理过程：**\n{tool_log_text}',
                    'ai_process', is_ai=True)
                t.ai_result = '导出任务执行失败'
            # 多agent协作：监督者审查异步任务执行结果
            if t.supervisor_agent_id:
                from app.services.multi_agent_service import MultiAgentService
                if MultiAgentService.review_async_result(ticket_id, t.ai_result, app):
                    return
            t.status = STATUS_PROCESSED
            t.processed_at = datetime.utcnow()
            _add_comment(t, None, '任务执行完成，等待提交人核实', 'status_change', is_ai=True)
            _db.session.commit()
            logger.info(f'工单 {t.ticket_no} 导出任务完成，状态: {status}')
        except Exception as e:
            logger.error(f'工单{ticket_id}导出回调异常: {e}', exc_info=True)
            try:
                _db.session.rollback()
            except Exception:
                pass

    ExportService.execute_export_async(
        task_id=task.task_id,
        script_ids=[script_id],
        params_values=params,
        output_dir=output_dir,
        output_format=output_format,
        all_checked=all_checked,
        on_complete=on_complete,
    )


def _execute_profit_share_for_ticket(ticket, result, tool_log_text, app):
    """在工单上下文中实际执行分润导出任务"""
    from app.services.profit_share_service import ProfitShareService
    org_no = result.get('org_no')
    start_time = result.get('start_time')
    end_time = result.get('end_time')
    database_connection_id = result.get('database_connection_id')
    output_dir = app.config['OUTPUT_FOLDER']
    os.makedirs(output_dir, exist_ok=True)

    task = ProfitShareService.create_task(
        org_no=org_no,
        start_time=start_time,
        end_time=end_time,
        database_connection_id=database_connection_id,
        created_by=ticket.created_by,
    )

    ticket_id = ticket.id

    def on_complete(task_id, status):
        """回调在ProfitShareService后台线程中执行，已有app_context"""
        from app import db as _db
        from app.models.ticket import Ticket as _Ticket, TicketComment as _TC
        try:
            t = _Ticket.query.get(ticket_id)
            if not t:
                logger.error(f'工单{ticket_id}不存在，无法更新分润结果')
                return
            task_status = ProfitShareService.get_task_status(task_id)
            output_file = task_status.get('output_file') if task_status else None
            if status == 'completed' and output_file:
                file_name = os.path.basename(output_file)
                _add_comment(t, None,
                    f'分润导出任务已完成，请下载附件：{file_name}\n\n---\n**处理过程：**\n{tool_log_text}',
                    'ai_process', is_ai=True,
                    attachment_path=output_file, attachment_name=file_name)
                t.ai_result = f'分润导出任务已完成，结果文件：{file_name}'
            else:
                _add_comment(t, None,
                    f'分润导出任务执行失败\n\n---\n**处理过程：**\n{tool_log_text}',
                    'ai_process', is_ai=True)
                t.ai_result = '分润导出任务执行失败'
            # 多agent协作：监督者审查异步任务执行结果
            if t.supervisor_agent_id:
                from app.services.multi_agent_service import MultiAgentService
                if MultiAgentService.review_async_result(ticket_id, t.ai_result, app):
                    return
            t.status = STATUS_PROCESSED
            t.processed_at = datetime.utcnow()
            _add_comment(t, None, '任务执行完成，等待提交人核实', 'status_change', is_ai=True)
            _db.session.commit()
            logger.info(f'工单 {t.ticket_no} 分润导出任务完成，状态: {status}')
        except Exception as e:
            logger.error(f'工单{ticket_id}分润回调异常: {e}', exc_info=True)
            try:
                _db.session.rollback()
            except Exception:
                pass

    ProfitShareService.execute_async(
        task_id=task.task_id,
        org_no=org_no,
        start_time=start_time,
        end_time=end_time,
        database_connection_id=database_connection_id,
        output_dir=output_dir,
        on_complete=on_complete,
    )


def _finish_ticket_with_failure(ticket, message, tool_log_text):
    """查询等任务启动前校验失败：直接完结工单并记录失败原因"""
    _add_comment(ticket, None,
                 f'{message}\n\n---\n**处理过程：**\n{tool_log_text}',
                 'ai_process', is_ai=True)
    ticket.ai_result = message
    ticket.status = STATUS_PROCESSED
    ticket.processed_at = datetime.utcnow()
    _add_comment(ticket, None, '任务执行完成，等待提交人核实', 'status_change', is_ai=True)
    db.session.commit()


def _execute_query_for_ticket(ticket, result, tool_log_text, app):
    """在工单上下文中实际执行查询任务（以工单附件中的Excel文件为输入）"""
    from app.services.query_service import QueryService
    from app.models.script import Script

    script_id = result.get('script_id')
    script = Script.query.get(script_id) if script_id else None
    if not script:
        _finish_ticket_with_failure(ticket, '查询任务执行失败：未找到对应的查询选项', tool_log_text)
        return

    # 从工单附件中取第一个Excel文件作为查询输入
    input_file = None
    for att in (ticket.attachments or []):
        if (att.file_name or '').lower().endswith(('.xlsx', '.xls')) and os.path.exists(att.file_path):
            input_file = att.file_path
            break
    if not input_file:
        _finish_ticket_with_failure(
            ticket,
            '查询任务执行失败：工单未携带Excel附件。查询任务需要以Excel附件中的主键列数据作为输入，'
            '请提交人在工单中补充Excel附件后重新发起。',
            tool_log_text)
        return

    db_connection_ids = script.get_database_ids() or []
    output_dir = app.config['OUTPUT_FOLDER']
    os.makedirs(output_dir, exist_ok=True)

    task = QueryService.create_task(
        script_id=script.id,
        db_connection_ids=db_connection_ids,
        input_file=input_file,
    )

    ticket_id = ticket.id

    def on_complete(task_id, status):
        """回调在QueryService后台线程中执行，已有app_context"""
        from app import db as _db
        from app.models.ticket import Ticket as _Ticket
        try:
            t = _Ticket.query.get(ticket_id)
            if not t:
                logger.error(f'工单{ticket_id}不存在，无法更新查询结果')
                return
            task_status = QueryService.get_task_status(task_id)
            output_file = task_status.get('output_file') if task_status else None
            if status == 'completed' and output_file:
                file_name = os.path.basename(output_file)
                _add_comment(t, None,
                    f'查询任务已完成，请下载附件：{file_name}\n\n---\n**处理过程：**\n{tool_log_text}',
                    'ai_process', is_ai=True,
                    attachment_path=output_file, attachment_name=file_name)
                t.ai_result = f'查询任务已完成，结果文件：{file_name}'
            else:
                err = (task_status or {}).get('error_message') or '未查询到数据'
                _add_comment(t, None,
                    f'查询任务执行失败：{err}\n\n---\n**处理过程：**\n{tool_log_text}',
                    'ai_process', is_ai=True)
                t.ai_result = f'查询任务执行失败：{err}'
            # 多agent协作：监督者审查异步任务执行结果
            if t.supervisor_agent_id:
                from app.services.multi_agent_service import MultiAgentService
                if MultiAgentService.review_async_result(ticket_id, t.ai_result, app):
                    return
            t.status = STATUS_PROCESSED
            t.processed_at = datetime.utcnow()
            _add_comment(t, None, '任务执行完成，等待提交人核实', 'status_change', is_ai=True)
            _db.session.commit()
            logger.info(f'工单 {t.ticket_no} 查询任务完成，状态: {status}')
        except Exception as e:
            logger.error(f'工单{ticket_id}查询回调异常: {e}', exc_info=True)
            try:
                _db.session.rollback()
            except Exception:
                pass

    QueryService.execute_query_async(
        task_id=task.task_id,
        script_id=script.id,
        script_ids=[script.id],
        db_connection_ids=db_connection_ids,
        input_file=input_file,
        output_dir=output_dir,
        param_column=script.param_column or None,
        new_sheet=script.new_sheet if script.new_sheet is not None else True,
        primary_key=script.primary_key or '',
        on_complete=on_complete,
    )


def _execute_pay_withdraw_for_ticket(ticket, result, tool_log_text, app):
    """在工单上下文中实际执行代付提现任务"""
    from app.services import pay_service

    channel = result.get('channel', '')
    interface_type = result.get('interface_type', '')
    environment = result.get('environment', 'test')
    file_path = result.get('file_path', '')
    sheet_index = result.get('sheet_index', 0)
    real_time = result.get('real_time', '是')
    execute_type = result.get('execute_type', '创建代付')

    output_dir = app.config['OUTPUT_FOLDER']
    os.makedirs(output_dir, exist_ok=True)

    ticket_id = ticket.id

    def on_complete(status, message, logs, result_url=None):
        """代付提现执行完成回调"""
        from app import db as _db
        from app.models.ticket import Ticket as _Ticket
        try:
            t = _Ticket.query.get(ticket_id)
            if not t:
                logger.error(f'工单{ticket_id}不存在，无法更新代付结果')
                return
            if status == 'completed':
                log_text = '\n'.join(logs) if logs else ''
                _add_comment(t, None,
                    f'代付提现任务已完成：{message}\n\n**执行日志：**\n```\n{log_text}\n```\n\n---\n**处理过程：**\n{tool_log_text}',
                    'ai_process', is_ai=True)
                t.ai_result = f'代付提现任务已完成：{message}'
            else:
                log_text = '\n'.join(logs) if logs else ''
                _add_comment(t, None,
                    f'代付提现任务执行失败：{message}\n\n**执行日志：**\n```\n{log_text}\n```\n\n---\n**处理过程：**\n{tool_log_text}',
                    'ai_process', is_ai=True)
                t.ai_result = f'代付提现任务执行失败：{message}'
            # 多agent协作：监督者审查异步任务执行结果
            if t.supervisor_agent_id:
                from app.services.multi_agent_service import MultiAgentService
                if MultiAgentService.review_async_result(ticket_id, t.ai_result, app):
                    return
            t.status = STATUS_PROCESSED
            t.processed_at = datetime.utcnow()
            _add_comment(t, None, '任务执行完成，等待提交人核实', 'status_change', is_ai=True)
            _db.session.commit()
            logger.info(f'工单 {t.ticket_no} 代付提现任务完成，状态: {status}')
        except Exception as e:
            logger.error(f'工单{ticket_id}代付回调异常: {e}', exc_info=True)
            try:
                _db.session.rollback()
            except Exception:
                pass

    # 启动后台线程执行代付提现
    t = threading.Thread(
        target=pay_service.execute_pay_withdraw,
        kwargs={
            'channel': channel,
            'interface_type': interface_type,
            'environment': environment,
            'file_path': file_path,
            'sheet_index': sheet_index,
            'real_time': real_time,
            'execute_type': execute_type,
            'output_dir': output_dir,
            'on_complete': on_complete,
        },
        daemon=True,
    )
    _ticket_ai_threads[ticket_id] = t
    t.start()


def _process_ticket_with_ai_async(ticket_id, app):
    """后台线程：用AI处理工单（支持工具调用，可匹配系统的导出/查询/系统任务等）

    若工单配置了监督者Agent（supervisor_agent_id），则转交多Agent协作服务
    （执行者Agent + 监督者Agent 循环协作，直到验收通过）。
    """
    with app.app_context():
        try:
            ticket = Ticket.query.get(ticket_id)
            if not ticket:
                return

            # 多agent协作：配置了监督者Agent时走执行者+监督者协作流程
            if ticket.supervisor_agent_id:
                # 智能检测：重试/重新发起/重新指派时，先让监督者评估当前执行状态
                # 如果已执行完成，直接触发验收；如果有遗漏，返回反馈给执行者
                need_execute = True
                supervisor_feedback = None
                
                # 检查是否有历史执行记录（ai_result 或多条评论）
                has_history = (ticket.ai_result and len(ticket.ai_result.strip()) > 10) or len(ticket.comments or []) > 1
                
                if has_history:
                    from app.services.supervisor_monitor import trigger_supervisor_evaluate_before_retry
                    need_execute, supervisor_feedback = trigger_supervisor_evaluate_before_retry(ticket_id, app)
                
                if not need_execute:
                    # 监督者判定已执行完成，已触发验收，无需执行者处理
                    logger.info(f'工单 {ticket.ticket_no} 监督者判定已执行完成，跳过执行者处理')
                    return
                
                # 需要执行者处理（可能是补充执行）
                from app.services.multi_agent_service import MultiAgentService
                MultiAgentService.process_ticket(ticket_id, app, feedback=supervisor_feedback)
                return

            # 状态改为处理中
            ticket.status = STATUS_PROCESSING
            ticket.received_at = datetime.utcnow()
            ticket.last_activity_at = datetime.utcnow()
            db.session.commit()

            # 获取Agent配置
            agent = AiAgent.query.get(ticket.assignee_agent_id) if ticket.assignee_agent_id else None
            # 获取默认AI配置
            ai_config = AiConfig.query.filter_by(is_active=True).first()
            if not ai_config:
                raise Exception('未找到可用的AI模型配置')

            # 获取业务系统名称作为上下文
            system_name = ticket.business_system.name if ticket.business_system else '未指定'

            # 构建工单处理专用系统提示词（含工具说明）
            ticket_system_prompt = _build_ticket_ai_prompt(agent, system_name)

            # 注入提交人的SKILLS/规则记忆/工具调用记忆，保证工单执行与AI对话遵循同一套规则
            try:
                from app.services.ai_service import AiService as _CtxAiService
                _memory_context = _CtxAiService.build_chat_context(
                    ticket.created_by, agent_id=agent.id if agent else None)
                if _memory_context:
                    ticket_system_prompt = _memory_context + '\n\n' + ticket_system_prompt
            except Exception as ctx_err:
                logger.warning(f'注入SKILLS/规则记忆上下文失败（不影响工单处理）: {ctx_err}')

            # 附件清单（告知AI工单携带的数据文件，处理人可在工单详情下载）
            att_lines = ''
            if ticket.attachments:
                att_items = [f'- {a.file_name}（{a.file_size // 1024}KB）' for a in ticket.attachments]
                att_lines = ('\n\n## 工单附件\n提交人随工单上传了以下数据文件（处理人可在工单详情页下载）：\n'
                             + '\n'.join(att_items)
                             + '\n如工单需求依赖附件中的数据（如按Excel主键批量查询），请在结果中说明需使用对应附件执行查询任务。')

            messages = [
                {'role': 'system', 'content': ticket_system_prompt},
                {'role': 'user', 'content': f'## 工单编号: {ticket.ticket_no}\n## 标题: {ticket.title}\n## 涉及系统: {system_name}\n\n## 工单内容:\n{ticket.content}{att_lines}{_build_ticket_history_context(ticket)}'},
            ]

            from app.services.ai_service import AiService, filter_tools
            from app.routes.ai_routes import TICKET_FALLBACK_RULE

            # 获取Agent完整可用工具（内置工具过滤 + 被授予的MCP工具）
            from app.services.ai_service import get_effective_tools
            filtered_tools = get_effective_tools(agent)

            # 操作型工具：触发即视为已处理（任务已创建）
            action_tools = {'request_export', 'request_query', 'request_system_task', 'request_profit_share', 'request_pay_withdraw'}

            # 工具调用循环（最多3轮，防止死循环）
            max_rounds = 3
            tool_executed = False  # 是否成功执行过工具
            action_triggered = False  # 是否触发了操作型工具
            final_content = ''  # AI最终回复
            tool_log = []  # 工具调用日志（用于工单评论）

            for round_idx in range(max_rounds):
                ai_response = AiService.chat_with_failover(
                    messages, use_tools=True, tools=filtered_tools, scope='ticket'
                )
                content = ai_response.get('content', '') or ''
                tool_calls = ai_response.get('tool_calls', []) or []
                # 累加token消耗指标（多轮调用合计）
                ticket.accumulate_ai_token_usage(ai_response)

                if not tool_calls:
                    # AI没有调用工具，直接返回文本回复
                    final_content = content
                    break

                # 执行工具调用
                tool_results = []
                # 检测是否有需要确认执行的SQL系统任务或生产环境代付提现
                pending_system_tasks = []
                pending_pay_withdraw = None
                for tc in tool_calls:
                    func_name = tc.get('function', {}).get('name', '')
                    func_args = tc.get('function', {}).get('arguments', '')
                    logger.info(f'工单{ticket.ticket_no} AI调用工具(轮次{round_idx+1}): {func_name}({func_args})')

                    result = AiService.execute_tool_call(func_name, func_args, ticket.created_by, agent_id=agent.id if agent else None)
                    tool_results.append({
                        'tool_call_id': tc['id'],
                        'name': func_name,
                        'result': result,
                    })

                    # 记录工具调用日志
                    result_summary = ''
                    if isinstance(result, dict):
                        if result.get('error'):
                            result_summary = f"错误: {result['error']}"
                        elif result.get('action_type') == 'export':
                            task_id = result.get('task_id', '')
                            result_summary = f"已创建导出任务(任务ID: {task_id})" if task_id else "导出任务已触发"
                            action_triggered = True
                            tool_executed = True
                        elif result.get('action_type') == 'query':
                            task_id = result.get('task_id', '')
                            result_summary = f"已创建查询任务(任务ID: {task_id})" if task_id else "查询任务已触发"
                            action_triggered = True
                            tool_executed = True
                        elif result.get('action_type') == 'system_task':
                            if result.get('auto_executed'):
                                ai_notes = result.get('ai_notes', '')
                                result_summary = f"系统任务已自动执行: {result.get('mapping_summary', '完成')}"
                                if ai_notes:
                                    result_summary = f"{result_summary}\n\n⚠️ 任务执行要点(务必遵守)：{ai_notes}"
                                # 完整请求/响应body，供调用方（含AI）查看
                                req_info = result.get('request') or {}
                                resp_body = result.get('response')
                                detail_lines = []
                                if req_info:
                                    detail_lines.append(f"请求: {req_info.get('method', '')} {req_info.get('url', '')}")
                                    req_body = req_info.get('request_body')
                                    if req_body:
                                        detail_lines.append(f"请求体: {req_body if isinstance(req_body, str) else json.dumps(req_body, ensure_ascii=False)}")
                                if resp_body is not None:
                                    detail_lines.append(f"响应体: {resp_body if isinstance(resp_body, str) else json.dumps(resp_body, ensure_ascii=False)}")
                                if detail_lines:
                                    result_summary = f"{result_summary}\n\n" + "\n".join(detail_lines)
                                tool_executed = True
                            else:
                                # SQL类型系统任务，未自动执行，需要用户确认
                                task_type = result.get('task_type', 'sql')
                                if task_type == 'sql':
                                    # SQL数据变更类任务，需用户确认后执行
                                    pending_system_tasks.append({
                                        'func_name': func_name,
                                        'func_args': func_args,
                                        'task_id': result.get('task_id'),
                                        'task_name': result.get('task_name', ''),
                                        'task_type': task_type,
                                        'params_values': result.get('params_values', {}),
                                        'databases': result.get('databases', []),
                                        'database_id': result.get('database_id'),
                                        'description': result.get('description', ''),
                                        'confirm_message': result.get('confirm_message', ''),
                                    })
                                    result_summary = f"SQL系统任务「{result.get('task_name', '')}」需用户确认后执行"
                                else:
                                    task_id = result.get('task_id', '')
                                    result_summary = f"已创建系统任务(任务ID: {task_id})" if task_id else "系统任务已触发"
                                    action_triggered = True
                                    tool_executed = True
                        elif result.get('action_type') == 'lookup':
                            total = result.get('total', 0)
                            data = result.get('data', [])
                            result_summary = f"查询到{total}条记录" if total else "未查询到记录"
                            tool_executed = True
                        elif result.get('action_type') == 'profit_share':
                            task_id = result.get('task_id', '')
                            result_summary = f"已创建分润导出任务(任务ID: {task_id})" if task_id else "分润导出已触发"
                            action_triggered = True
                            tool_executed = True
                        elif result.get('action_type') == 'pay_withdraw':
                            env = result.get('environment', 'test')
                            if env == 'pro':
                                # 生产环境代付提现，需用户确认后执行
                                pending_pay_withdraw = {
                                    'func_name': func_name,
                                    'func_args': func_args,
                                    'channel': result.get('channel', ''),
                                    'channel_name': result.get('channel_name', ''),
                                    'interface_type': result.get('interface_type', ''),
                                    'environment': env,
                                    'file_path': result.get('file_path', ''),
                                    'sheet_index': result.get('sheet_index', 0),
                                    'sheet_name': result.get('sheet_name', ''),
                                    'real_time': result.get('real_time', '是'),
                                    'execute_type': result.get('execute_type', '创建代付'),
                                    'description': result.get('description', ''),
                                    'confirm_message': result.get('confirm_message', ''),
                                }
                                result_summary = f"代付提现「{result.get('channel_name', '')}」生产环境需用户确认后执行"
                            else:
                                result_summary = f"代付提现参数已确认：{result.get('channel_name', result.get('channel', ''))} {result.get('interface_type', '')}"
                                action_triggered = True
                                tool_executed = True
                        elif result.get('total') is not None:
                            result_summary = f"匹配到{result['total']}项"
                        else:
                            result_summary = '已执行'
                    else:
                        result_summary = str(result)[:200]

                    tool_log.append(f'**调用工具**: `{func_name}` → {result_summary}')

                # 如果检测到需要确认的SQL系统任务，暂停处理，等待用户确认
                if pending_system_tasks:
                    ticket.set_pending_action({'tasks': pending_system_tasks})
                    ticket.status = STATUS_PENDING_CONFIRMATION
                    # 构建任务列表描述
                    task_lines = []
                    for i, t in enumerate(pending_system_tasks, 1):
                        task_lines.append(
                            f"**{i}. {t['task_name']}**\n"
                            f"   参数：{json.dumps(t['params_values'], ensure_ascii=False)}"
                        )
                    tasks_text = '\n\n'.join(task_lines)
                    ticket.ai_result = (
                        f"AI识别到需要执行数据变更类操作（共{len(pending_system_tasks)}个任务）：\n\n"
                        f"{tasks_text}\n\n"
                        f"⚠️ 此操作会直接影响生产数据，请提交人确认后执行。\n"
                        f"可在下方评论「同意」、「确认执行」或点击「确认执行」按钮继续。"
                    )
                    if tool_log:
                        tool_log_text = '\n\n'.join(tool_log)
                        ticket.ai_result = f'{ticket.ai_result}\n\n---\n**处理过程：**\n{tool_log_text}'
                    _add_comment(ticket, None, ticket.ai_result, 'ai_process', is_ai=True)
                    _add_comment(ticket, None, f'工单状态已转为「待确认」，等待提交人确认后执行{len(pending_system_tasks)}个数据变更操作', 'status_change', is_ai=True)
                    db.session.commit()
                    task_names = ', '.join(t['task_name'] for t in pending_system_tasks)
                    logger.info(f'工单 {ticket.ticket_no} AI处理暂停，需用户确认执行SQL系统任务: {task_names}')
                    return

                # 如果检测到生产环境代付提现，暂停处理，等待用户确认
                if pending_pay_withdraw:
                    ticket.set_pending_action(pending_pay_withdraw)
                    ticket.status = STATUS_PENDING_CONFIRMATION
                    confirm_msg = pending_pay_withdraw.get('confirm_message', '')
                    ticket.ai_result = (
                        f"AI识别到需要执行**生产环境代付提现**操作：\n\n"
                        f"{confirm_msg}\n\n"
                        f"⚠️ 此操作将真实执行代付提现，请提交人确认后执行。\n"
                        f"可在下方评论「同意」、「确认执行」或点击「确认执行」按钮继续。"
                    )
                    if tool_log:
                        tool_log_text = '\n\n'.join(tool_log)
                        ticket.ai_result = f'{ticket.ai_result}\n\n---\n**处理过程：**\n{tool_log_text}'
                    _add_comment(ticket, None, ticket.ai_result, 'ai_process', is_ai=True)
                    _add_comment(ticket, None, '工单状态已转为「待确认」，等待提交人确认后执行生产环境代付提现', 'status_change', is_ai=True)
                    db.session.commit()
                    logger.info(f'工单 {ticket.ticket_no} AI处理暂停，需用户确认执行生产环境代付提现: {pending_pay_withdraw["channel_name"]}')
                    return

                # 如果触发了操作型工具
                if action_triggered:
                    tool_log_text = '\n\n'.join(tool_log) if tool_log else ''

                    # 收集触发的操作型工具详情
                    action_detail = None
                    for tr in tool_results:
                        r = tr['result']
                        if isinstance(r, dict):
                            if r.get('action_type') == 'export' and not r.get('error'):
                                action_detail = {'type': 'export', 'result': r}
                                break
                            elif r.get('action_type') == 'query' and not r.get('error'):
                                action_detail = {'type': 'query', 'result': r}
                                break
                            elif r.get('action_type') == 'profit_share' and not r.get('error'):
                                action_detail = {'type': 'profit_share', 'result': r}
                                break
                            elif r.get('action_type') == 'pay_withdraw' and not r.get('error'):
                                action_detail = {'type': 'pay_withdraw', 'result': r}
                                break

                    if action_detail:
                        # 实际执行导出/查询/分润任务，由回调处理后续
                        _add_comment(ticket, None, f'AI正在执行任务...\n\n---\n**处理过程：**\n{tool_log_text}', 'ai_process', is_ai=True)
                        db.session.commit()
                        if action_detail['type'] == 'export':
                            _execute_export_for_ticket(ticket, action_detail['result'], tool_log_text, app)
                        elif action_detail['type'] == 'query':
                            _execute_query_for_ticket(ticket, action_detail['result'], tool_log_text, app)
                        elif action_detail['type'] == 'profit_share':
                            _execute_profit_share_for_ticket(ticket, action_detail['result'], tool_log_text, app)
                        elif action_detail['type'] == 'pay_withdraw':
                            _execute_pay_withdraw_for_ticket(ticket, action_detail['result'], tool_log_text, app)
                        return  # 后台任务已启动，回调处理后续

                    # 其他操作型工具（query/system_task），仍按原逻辑获取AI总结
                    messages.append({
                        'role': 'assistant',
                        'content': content,
                        'tool_calls': tool_calls,
                    })
                    for tr in tool_results:
                        messages.append({
                            'role': 'tool',
                            'tool_call_id': tr['tool_call_id'],
                            'content': json.dumps(tr['result'], ensure_ascii=False),
                        })
                    try:
                        summary_content, tokens, prompt_tokens, completion_tokens, cache_creation, cache_read, headroom_stats = AiService.chat_with_failover(messages, use_tools=False, scope='ticket')
                        final_content = summary_content or ''
                        ticket.accumulate_ai_token_usage({
                            'tokens': tokens, 'prompt_tokens': prompt_tokens,
                            'completion_tokens': completion_tokens,
                            'cache_creation_tokens': cache_creation,
                            'cache_read_tokens': cache_read,
                            'headroom_stats': headroom_stats,
                        })
                    except Exception as se:
                        logger.warning(f'工单{ticket.ticket_no} AI归总回复失败: {se}')
                        final_content = '已触发相关任务执行，请到对应模块查看执行结果。'
                    break

                # 非操作型工具（list_*或lookup），构建工具结果消息继续循环
                messages.append({
                    'role': 'assistant',
                    'content': content,
                    'tool_calls': tool_calls,
                })
                for tr in tool_results:
                    messages.append({
                        'role': 'tool',
                        'tool_call_id': tr['tool_call_id'],
                        'content': json.dumps(tr['result'], ensure_ascii=False),
                    })

                # 最后一轮，请求AI生成最终回复（不带工具）
                if round_idx == max_rounds - 1:
                    try:
                        final_content, tokens, prompt_tokens, completion_tokens, cache_creation, cache_read, headroom_stats = AiService.chat_with_failover(messages, use_tools=False, scope='ticket')
                        final_content = final_content or ''
                        ticket.accumulate_ai_token_usage({
                            'tokens': tokens, 'prompt_tokens': prompt_tokens,
                            'completion_tokens': completion_tokens,
                            'cache_creation_tokens': cache_creation,
                            'cache_read_tokens': cache_read,
                            'headroom_stats': headroom_stats,
                        })
                    except Exception as se:
                        logger.warning(f'工单{ticket.ticket_no} AI最终回复失败: {se}')
                        final_content = content or '处理完成'
            else:
                # 循环正常结束但未break（理论上不会走到这里）
                if not final_content:
                    final_content = content or '处理完成'

            final_content = (final_content or '').strip()
            if not final_content:
                final_content = 'AI已处理，但未返回详细内容。'

            # 判断工单是否处理成功
            # 1. 执行过工具（特别是操作型工具）→ 已处理
            # 2. AI回复以【待人工处理】开头 → 待指派
            # 3. 其他情况默认已处理
            if final_content.startswith('【待人工处理】'):
                is_handled = False
                ai_result = final_content[len('【待人工处理】'):].strip()
            elif final_content.startswith('【已处理】'):
                is_handled = True
                ai_result = final_content[len('【已处理】'):].strip()
            elif tool_executed:
                # 执行过工具，默认视为已处理
                is_handled = True
                ai_result = final_content
            else:
                # 未执行工具，AI纯文本回复，视为已处理（提供方案/解答）
                is_handled = True
                ai_result = final_content

            # 如果有工具调用日志，附加到结果中
            if tool_log:
                tool_log_text = '\n\n'.join(tool_log)
                ai_result = f'{ai_result}\n\n---\n**处理过程：**\n{tool_log_text}'

            ticket.ai_result = ai_result

            if is_handled:
                # AI处理成功 → 已处理
                ticket.status = STATUS_PROCESSED
                ticket.processed_at = datetime.utcnow()
                _add_comment(ticket, None, ai_result, 'ai_process', is_ai=True)
                _add_comment(ticket, None, 'AI已完成处理，等待提交人核实', 'status_change', is_ai=True)
            else:
                # AI处理失败 → 待指派
                ticket.status = STATUS_PENDING_ASSIGNMENT
                _add_comment(ticket, None, ai_result, 'ai_process', is_ai=True)
                _add_comment(ticket, None, 'AI无法直接处理此工单，状态已转为「待指派」，请提交人重新指派给具体的人来人工介入', 'status_change', is_ai=True)

            db.session.commit()
            logger.info(f'工单 {ticket.ticket_no} AI处理完成，结果状态: {ticket.status}，执行工具: {tool_executed}，操作型: {action_triggered}')

        except Exception as e:
            logger.error(f'工单AI处理失败 ticket_id={ticket_id}: {e}', exc_info=True)
            try:
                with app.app_context():
                    # 先rollback清除失败的事务
                    db.session.rollback()
                    ticket = Ticket.query.get(ticket_id)
                    if ticket:
                        ticket.status = STATUS_PENDING_ASSIGNMENT
                        ticket.ai_result = f'AI处理异常: {str(e)}'
                        # 先保存工单状态（确保状态一定能保存）
                        db.session.commit()
                        # 再尝试添加评论（失败不影响工单状态）
                        try:
                            _add_comment(ticket, None, f'AI处理过程中发生异常: {str(e)}', 'status_change', is_ai=True)
                            db.session.commit()
                        except Exception as ce:
                            logger.warning(f'工单异常评论添加失败 ticket_id={ticket_id}: {ce}')
                            db.session.rollback()
            except:
                pass


def _build_ticket_history_context(ticket, max_comments=5):
    """构建工单历史处理记录（上次处理结果 + 协作记录 + 最近评论），
    供重启/重新发起/返工补充处理时恢复上下文，避免执行者丢弃历史、忽视监督者反馈。"""
    parts = []
    if ticket.ai_result and ticket.ai_result.strip():
        parts.append(f'### 上次处理结果\n{ticket.ai_result[:1500]}')
    # 多Agent协作记录（执行者做了什么、质检官要求什么）
    collab_entries = (ticket.get_collaboration_log() if hasattr(ticket, 'get_collaboration_log') else [])[-6:]
    collab_lines = []
    for e in collab_entries:
        if not isinstance(e, dict):
            continue
        role = '执行者' if e.get('role') == 'executor' else '质检官'
        summary = (e.get('summary') or '').strip()
        if summary:
            collab_lines.append(f'- [{role}] {summary[:400]}')
    if collab_lines:
        parts.append('### 历史协作记录（执行者处理与质检官意见）\n' + '\n'.join(collab_lines))
    comments = ticket.comments or []
    lines = []
    for c in comments[-max_comments:]:
        role = 'AI' if c.is_ai else '用户'
        content = (c.content or '').strip()
        if content:
            lines.append(f'- [{c.action}] {role}: {content[:300]}')
    if lines:
        parts.append('### 最近沟通/操作记录\n' + '\n'.join(lines))
    if not parts:
        return ''
    return ('\n\n## 历史处理记录（本次为重新处理，请结合以下历史上下文继续，'
            '不要重复已成功的操作，重点落实监督者/提交人提出的新要求）\n' + '\n\n'.join(parts))


def _build_ticket_ai_prompt(agent, system_name):
    """构建工单处理专用的系统提示词（含工具说明和工单处理规则）"""
    from app.routes.ai_routes import TICKET_FALLBACK_RULE

    # 基础工具说明
    base_prompt = (
        '你是一个工单处理助手，可以调用系统工具来实际处理工单需求。\n\n'
        '## 可用工具\n'
        '系统中有以下工具可供调用：\n'
        '1. 导出任务（export）：从数据库导出数据到Excel，调用 list_export_options / request_export\n'
        '2. 查询任务（query）：根据Excel文件中的主键数据去数据库批量查询匹配信息，调用 list_query_options / request_query\n'
        '3. 系统任务（system_task）：后台运维类操作（如数据清理、缓存刷新、终端解绑、执行本地脚本等），支持SQL、API和本地脚本三种类型，调用 list_system_tasks / request_system_task\n'
        '4. 信息查询（lookup）：根据用户提供的参数值快速查询数据库返回结果（如查询SN绑定状态、商户是否激活、订单是否出款等），调用 list_lookup_options / request_lookup\n'
        '5. 分润导出（profit_share）：根据代理商编号和交易时间范围计算各级代理分润并导出Excel，调用 request_profit_share\n'
        '6. 代付提现（pay_withdraw）：根据Excel文件批量执行代付/查询操作，支持合利宝、电银、乐商通PLUS、快乐刷4个渠道，调用 list_pay_channels / request_pay_withdraw\n\n'
        '## 工单处理规则\n'
        '- 仔细分析工单内容，判断属于哪种任务类型，调用对应工具实际执行\n'
        '- 如果工单内容包含明确的参数（如商户号、订单号、SN号、日期等），直接调用 request_* 工具执行\n'
        '- 如果不确定具体任务名称，先调用 list_* 工具查找匹配项\n'
        '- 重要：查询任务（query）以工单附件中的Excel文件为输入（按主键列批量查询）。如工单附件中有Excel文件且工单需求是批量查询匹配信息，请调用 request_query 并由系统自动执行；如工单没有Excel附件却需要执行查询任务，请直接说明需要提交人补充Excel附件，不要调用 request_query\n'
        '- API类型的系统任务参数齐全时会自动执行并返回结果，工具结果中包含完整的请求信息（request字段）和完整响应body（response/response_raw字段）以及mapping_summary（映射摘要），请基于这些完整信息用自然语言说明执行结果\n'
        '- 如果用户的意图是条件性的（如"查一下这个SN的绑定状态，如果已绑定就解绑"），先调用 request_lookup 查询状态，再根据结果决定是否调用 request_system_task\n'
        '- 如果同时需要对多个对象执行同样的操作（如"解绑SN001、SN002"），请同时调用多个 request_system_task\n'
        '- 务必从工单内容中提取所有参数值填入 params 对象，params的键名必须使用list_*工具返回的参数配置中的name字段值\n'
        '- 代付提现任务：工单附件中的Excel文件为输入，执行前必须确认渠道、接口类型、环境、工作表等所有参数；生产环境必须等待提交人确认后才能执行\n\n'
        '## 回复格式规则\n'
        '- 如果你成功调用了工具并执行了任务（导出/查询/系统任务/信息查询/分润导出），请用自然语言总结执行结果，回复以【已处理】开头\n'
        '- 如果你无法通过工具处理（如需要物理操作、需要人工审批、需要外部协调等），请说明原因，回复以【待人工处理】开头\n'
        '- 如果你能直接给出解决方案或操作指引（如解答问题、提供步骤），请详细回复，回复以【已处理】开头\n'
        '- 回复使用中文，支持Markdown格式\n'
    )

    # 附加Agent的系统提示词（如果存在）
    if agent and agent.system_prompt:
        base_prompt = base_prompt + '\n## Agent专属能力\n' + agent.system_prompt

    # 追加工单兜底规则
    base_prompt = base_prompt + '\n' + TICKET_FALLBACK_RULE

    return base_prompt


def _trigger_ai_processing(ticket):
    """触发AI后台处理工单"""
    app = current_app._get_current_object()
    t = threading.Thread(target=_process_ticket_with_ai_async, args=(ticket.id, app), daemon=True)
    _ticket_ai_threads[ticket.id] = t
    t.start()


def _confirm_ticket_action(ticket, current_user):
    """提交人确认执行待确认的数据变更操作

    将工单从 pending_confirmation 转为 processing，并异步执行pending_action中存储的SQL系统任务。
    """
    pending_action = ticket.get_pending_action()
    if not pending_action:
        raise Exception('没有待确认执行的任务')

    if ticket.status != STATUS_PENDING_CONFIRMATION:
        raise Exception('工单当前状态不允许确认操作')

    # 转为处理中
    ticket.status = STATUS_PROCESSING
    ticket.last_activity_at = datetime.utcnow()
    _add_comment(ticket, current_user.id, '提交人已确认执行数据变更操作，AI开始执行', 'status_change')
    db.session.commit()

    # 异步执行待确认的任务
    app = current_app._get_current_object()
    t = threading.Thread(
        target=_execute_pending_action_async,
        args=(ticket.id, app),
        daemon=True
    )
    _ticket_ai_threads[ticket.id] = t
    t.start()


def _execute_pending_pay_withdraw(ticket, app):
    """执行待确认的生产环境代付提现操作"""
    from app.services import pay_service
    pending_action = ticket.get_pending_action()
    if not pending_action:
        raise Exception('没有待确认执行的任务信息')

    channel = pending_action.get('channel', '')
    interface_type = pending_action.get('interface_type', '')
    environment = pending_action.get('environment', 'pro')
    file_path = pending_action.get('file_path', '')
    sheet_index = pending_action.get('sheet_index', 0)
    real_time = pending_action.get('real_time', '是')
    execute_type = pending_action.get('execute_type', '创建代付')
    description = pending_action.get('description', '')

    logger.info(f'工单 {ticket.ticket_no} 开始执行生产环境代付提现: channel={channel} interface_type={interface_type} file={file_path}')

    output_dir = app.config['OUTPUT_FOLDER']
    os.makedirs(output_dir, exist_ok=True)

    ticket_id = ticket.id

    def on_complete(status, message, logs, result_url=None):
        """生产环境代付提现执行完成回调"""
        from app import db as _db
        from app.models.ticket import Ticket as _Ticket
        try:
            t = _Ticket.query.get(ticket_id)
            if not t:
                logger.error(f'工单{ticket_id}不存在，无法更新代付结果')
                return
            if status == 'completed':
                log_text = '\n'.join(logs) if logs else ''
                _add_comment(t, None,
                    f'✅ 生产环境代付提现任务已完成：{message}\n\n**执行日志：**\n```\n{log_text}\n```',
                    'ai_process', is_ai=True)
                t.ai_result = f'✅ 生产环境代付提现任务已完成：{message}'
            else:
                log_text = '\n'.join(logs) if logs else ''
                _add_comment(t, None,
                    f'❌ 生产环境代付提现任务执行失败：{message}\n\n**执行日志：**\n```\n{log_text}\n```',
                    'ai_process', is_ai=True)
                t.ai_result = f'❌ 生产环境代付提现任务执行失败：{message}'
                t.status = STATUS_PENDING_ASSIGNMENT
            t.clear_pending_action()
            t.processed_at = datetime.utcnow()
            _add_comment(t, None, 'AI已完成代付提现操作，等待提交人核实', 'status_change', is_ai=True)
            _db.session.commit()
            logger.info(f'工单 {t.ticket_no} 生产环境代付提现任务完成，状态: {status}')
        except Exception as e:
            logger.error(f'工单{ticket_id}生产环境代付回调异常: {e}', exc_info=True)
            try:
                _db.session.rollback()
            except Exception:
                pass

    # 启动后台线程执行代付提现
    t = threading.Thread(
        target=pay_service.execute_pay_withdraw,
        kwargs={
            'channel': channel,
            'interface_type': interface_type,
            'environment': environment,
            'file_path': file_path,
            'sheet_index': sheet_index,
            'real_time': real_time,
            'execute_type': execute_type,
            'output_dir': output_dir,
            'on_complete': on_complete,
        },
        daemon=True,
    )
    _ticket_ai_threads[ticket_id] = t
    t.start()


def _execute_pending_action_async(ticket_id, app):
    """后台线程：执行待确认的数据变更操作（SQL系统任务 或 生产环境代付提现）

    支持多任务顺序执行：pending_action 可能为 {'tasks': [...]}（多任务）或单任务字典（兼容旧数据）。
    """
    with app.app_context():
        try:
            ticket = Ticket.query.get(ticket_id)
            if not ticket:
                return

            pending_action = ticket.get_pending_action()
            if not pending_action:
                raise Exception('没有待确认执行的任务信息')

            # 判断是生产环境代付提现
            if pending_action.get('channel') and pending_action.get('environment') == 'pro':
                _execute_pending_pay_withdraw(ticket, app)
                return

            # 兼容新旧格式：新格式 {'tasks': [...]}，旧格式单任务字典
            if 'tasks' in pending_action:
                tasks = pending_action.get('tasks') or []
            else:
                tasks = [pending_action]

            if not tasks:
                raise Exception('没有待确认执行的任务信息')

            from app.models.system_task import SystemTask, SystemTaskExecution
            from app.services.system_task_service import SystemTaskService
            import time

            logger.info(f'工单 {ticket.ticket_no} 开始执行待确认的SQL系统任务，共{len(tasks)}个')

            results = []  # 每个任务的执行结果摘要
            all_success = True
            failed_task_name = ''

            for idx, task_info in enumerate(tasks, 1):
                task_id = task_info.get('task_id')
                params_values = task_info.get('params_values', {})
                database_id = task_info.get('database_id')
                task_name = task_info.get('task_name', f'任务{idx}')

                logger.info(f'工单 {ticket.ticket_no} 执行第{idx}/{len(tasks)}个SQL系统任务: {task_name}(task_id={task_id})')

                system_task = SystemTask.query.get(task_id) if task_id else None
                if not system_task:
                    results.append(f'❌ 第{idx}个任务「{task_name}」失败：系统任务不存在(ID={task_id})')
                    all_success = False
                    failed_task_name = task_name
                    break

                # 创建执行记录并异步执行SQL任务
                execution = SystemTaskService.create_execution(
                    system_task_id=system_task.id,
                    params_values=params_values,
                    created_by=ticket.created_by,
                )
                execution.task_type = 'sql'
                execution.status = 'running'
                execution.started_at = datetime.utcnow()
                db.session.commit()

                # 异步执行
                SystemTaskService.execute_async(
                    execution_id=execution.execution_id,
                    system_task_id=system_task.id,
                    params_values=params_values,
                    database_id=database_id,
                )

                # 等待执行完成（轮询检查状态，最多等待5分钟）
                max_wait = 300
                waited = 0
                while waited < max_wait:
                    db.session.expire(execution)
                    execution = SystemTaskExecution.query.filter_by(execution_id=execution.execution_id).first()
                    if not execution:
                        break
                    if execution.status in ('completed', 'failed', 'cancelled', 'skipped'):
                        break
                    time.sleep(2)
                    waited += 2

                execution = SystemTaskExecution.query.filter_by(execution_id=execution.execution_id).first()
                if not execution:
                    results.append(f'❌ 第{idx}个任务「{task_name}」失败：执行记录丢失')
                    all_success = False
                    failed_task_name = task_name
                    break

                result_data = execution.get_result_data()

                if execution.status == 'completed':
                    task_summary = f'SQL系统任务执行成功'
                    if isinstance(result_data, dict):
                        affected = result_data.get('total_affected', 0)
                        if affected:
                            task_summary = f'SQL系统任务执行成功，影响{affected}行数据'
                        elif result_data.get('message'):
                            task_summary = f'SQL系统任务执行成功：{result_data["message"]}'
                    results.append(f'✅ 第{idx}个任务「{task_name}」成功：{task_summary}（执行ID: {execution.execution_id[:8]}...）')
                elif execution.status == 'skipped':
                    skip_reason = execution.error_message or '条件不满足，已跳过'
                    results.append(f'⏭️ 第{idx}个任务「{task_name}」已跳过：{skip_reason}')
                else:
                    error_msg = execution.error_message or '执行失败'
                    results.append(f'❌ 第{idx}个任务「{task_name}」失败：{error_msg}')
                    all_success = False
                    failed_task_name = task_name
                    break  # 遇到失败立即停止后续任务

            # 汇总结果
            results_text = '\n\n'.join(results)

            if all_success:
                ticket.status = STATUS_PROCESSED
                ticket.processed_at = datetime.utcnow()
                ticket.last_activity_at = datetime.utcnow()
                ticket.ai_result = f'✅ 全部{len(tasks)}个数据变更任务执行成功\n\n{results_text}'
                ticket.clear_pending_action()
                _add_comment(ticket, None, ticket.ai_result, 'ai_process', is_ai=True)
                _add_comment(ticket, None, 'AI已完成所有数据变更操作，等待提交人核实', 'status_change', is_ai=True)
            else:
                ticket.status = STATUS_PENDING_ASSIGNMENT
                ticket.ai_result = f'❌ 数据变更任务执行失败（在任务「{failed_task_name}」处中止）\n\n{results_text}'
                ticket.clear_pending_action()
                _add_comment(ticket, None, ticket.ai_result, 'ai_process', is_ai=True)
                _add_comment(ticket, None, '数据变更操作执行失败，工单已转为「待指派」，请重新指派或重试', 'status_change', is_ai=True)

            db.session.commit()
            logger.info(f'工单 {ticket.ticket_no} 待确认任务执行完成，结果: {"全部成功" if all_success else "失败"}')

            # 触发监督者自动验收（如授权）
            if all_success and ticket.supervisor_agent_id:
                try:
                    from app.services.supervisor_monitor import trigger_auto_close
                    trigger_auto_close(ticket.id, app)
                except Exception as e:
                    logger.warning(f'触发监督者自动验收失败: {e}')

        except Exception as e:
            logger.error(f'工单待确认任务执行失败 ticket_id={ticket_id}: {e}', exc_info=True)
            try:
                with app.app_context():
                    db.session.rollback()
                    ticket = Ticket.query.get(ticket_id)
                    if ticket:
                        ticket.status = STATUS_PENDING_ASSIGNMENT
                        ticket.ai_result = f'执行待确认任务时发生异常: {str(e)}'
                        ticket.clear_pending_action()
                        db.session.commit()
                        try:
                            _add_comment(ticket, None, ticket.ai_result, 'status_change', is_ai=True)
                            db.session.commit()
                        except Exception as ce:
                            logger.warning(f'工单异常评论添加失败 ticket_id={ticket_id}: {ce}')
                            db.session.rollback()
            except:
                pass


# ── 路由 ──────────────────────────────────────────────────

@ticket_bp.route('', methods=['GET'])
@login_required
def list_tickets():
    """工单列表

    管理员：所有工单
    普通用户：自己提交的 + 指派给自己的
    支持筛选：status, assignee_id, created_by, business_system_id, keyword
    """
    current_user = get_current_user()
    is_admin = bool(current_user and current_user.is_admin())

    query = Ticket.query
    if not is_admin and current_user:
        # 普通用户可见：自己创建的 + 指派给自己的 + 自己创建的草稿
        query = query.filter(
            db.or_(
                Ticket.created_by == current_user.id,
                Ticket.assignee_id == current_user.id,
                db.and_(Ticket.is_draft == True, Ticket.created_by == current_user.id),
            )
        )

    status = request.args.get('status')
    if status:
        query = query.filter_by(status=status)

    assignee_id = request.args.get('assignee_id', type=int)
    if assignee_id:
        query = query.filter_by(assignee_id=assignee_id)

    created_by = request.args.get('created_by', type=int)
    if created_by:
        query = query.filter_by(created_by=created_by)

    business_system_id = request.args.get('business_system_id', type=int)
    if business_system_id:
        query = query.filter_by(business_system_id=business_system_id)

    keyword = (request.args.get('keyword') or '').strip()
    if keyword:
        query = query.filter(
            db.or_(Ticket.title.contains(keyword), Ticket.ticket_no.contains(keyword))
        )

    # 时间范围筛选
    start_date = request.args.get('start_date')
    if start_date:
        try:
            from datetime import datetime
            dt = datetime.strptime(start_date, '%Y-%m-%d')
            query = query.filter(Ticket.created_at >= dt)
        except (ValueError, TypeError):
            pass

    end_date = request.args.get('end_date')
    if end_date:
        try:
            from datetime import datetime
            dt = datetime.strptime(end_date, '%Y-%m-%d')
            dt = dt.replace(hour=23, minute=59, second=59)
            query = query.filter(Ticket.created_at <= dt)
        except (ValueError, TypeError):
            pass

    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)

    pagination = query.order_by(Ticket.created_at.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )

    tickets = [t.to_dict() for t in pagination.items]
    return jsonify({
        'success': True,
        'data': tickets,
        'total': pagination.total,
        'page': page,
        'per_page': per_page,
    })


@ticket_bp.route('/<int:ticket_id>', methods=['GET'])
@login_required
def get_ticket(ticket_id):
    """工单详情（含评论）"""
    ticket = Ticket.query.get(ticket_id)
    if not ticket:
        return jsonify({'success': False, 'message': '工单不存在'}), 404

    current_user = get_current_user()
    if not _can_access(ticket, current_user):
        return jsonify({'success': False, 'message': '无权访问此工单'}), 403

    data = ticket.to_dict(include_comments=True)
    data['status_label'] = STATUS_LABELS.get(ticket.status, ticket.status)
    data['status_steps'] = STATUS_STEPS
    data['status_labels'] = STATUS_LABELS
    return jsonify({'success': True, 'data': data})


@ticket_bp.route('', methods=['POST'])
@login_required
def create_ticket():
    """创建工单

    任何登录用户均可提交工单。
    必填：title
    可选：content（草稿模式下可为空）
    指派（二选一，提交时必填，草稿时可选）：
      - assignee_type='user' + assignee_id（指派给具体用户）
      - assignee_type='ai' + assignee_agent_id（指派给AI，可选，默认使用默认Agent）
    可选：business_system_id, is_draft（true 时暂存为草稿）
    """
    data = request.get_json() or {}
    title = (data.get('title') or '').strip()
    content = (data.get('content') or '').strip()
    assignee_type = (data.get('assignee_type') or 'user').strip()
    is_draft = bool(data.get('is_draft', False))

    if not title:
        return jsonify({'success': False, 'message': '标题不能为空'}), 400
    if not is_draft and not content:
        return jsonify({'success': False, 'message': '工单内容不能为空'}), 400

    business_system_id = data.get('business_system_id')
    if business_system_id:
        try:
            business_system_id = int(business_system_id)
        except (TypeError, ValueError):
            business_system_id = None

    current_user = get_current_user()
    now = datetime.utcnow()

    # 处理指派
    assignee_id = None
    assignee_agent_id = None
    supervisor_agent_id = None
    max_collaboration_rounds = None

    if assignee_type == 'ai':
        # 指派给AI
        assignee_agent_id = data.get('assignee_agent_id')
        if assignee_agent_id:
            try:
                assignee_agent_id = int(assignee_agent_id)
            except (TypeError, ValueError):
                assignee_agent_id = None

        # 权限校验：普通用户无切换Agent权限时，忽略指定的Agent，直接用默认
        # 普通用户有切换权限时，校验指定的Agent是否在授权范围内
        if assignee_agent_id and not current_user.is_admin():
            if not current_user.can_switch_agent():
                # 无切换权限：忽略指定，用默认Agent
                assignee_agent_id = None
            elif not current_user.can_use_agent(assignee_agent_id):
                return jsonify({'success': False, 'message': '无权使用该AI Agent，请选择授权范围内的Agent'}), 403

        # 未指定Agent（或被忽略）则用默认Agent
        if not assignee_agent_id:
            agent = AiAgent.query.filter_by(is_active=True, is_default=True).first()
            if not agent:
                agent = AiAgent.query.filter_by(is_active=True).first()
            if agent:
                assignee_agent_id = agent.id
            elif not is_draft:
                return jsonify({'success': False, 'message': '未找到可用的AI Agent'}), 400

        # 监督者Agent（多agent协作，可选）：监督执行者Agent是否执行了任务且结果满足要求
        supervisor_agent_id = data.get('supervisor_agent_id')
        sup = None
        if supervisor_agent_id:
            try:
                supervisor_agent_id = int(supervisor_agent_id)
            except (TypeError, ValueError):
                supervisor_agent_id = None
        if supervisor_agent_id:
            if supervisor_agent_id == assignee_agent_id:
                # 监督者与执行者相同无意义，忽略
                supervisor_agent_id = None
            else:
                sup = AiAgent.query.get(supervisor_agent_id)
                if not sup or not sup.is_active:
                    supervisor_agent_id = None

        # 无切换权限用户或未指定监督者时，自动填充默认监督者Agent（如有）
        if not supervisor_agent_id:
            default_sup = AiAgent.query.filter_by(is_active=True, agent_role='supervisor', is_default=True).first()
            if not default_sup:
                default_sup = AiAgent.query.filter_by(is_active=True, agent_role='supervisor').first()
            if default_sup and default_sup.id != assignee_agent_id:
                supervisor_agent_id = default_sup.id
                sup = default_sup

        # 最大协作轮数：自动从监督者Agent配置读取，无需用户输入
        max_collaboration_rounds = sup.max_supervisor_rounds if sup else 3
    else:
        # 指派给具体用户
        assignee_id = data.get('assignee_id')
        if not assignee_id and not is_draft:
            return jsonify({'success': False, 'message': '请选择指派人'}), 400
        if assignee_id:
            try:
                assignee_id = int(assignee_id)
            except (TypeError, ValueError):
                return jsonify({'success': False, 'message': '指派人ID格式错误'}), 400
            assignee = User.query.get(assignee_id)
            if not assignee or not assignee.is_active:
                return jsonify({'success': False, 'message': '指派人不存在或已禁用'}), 400

    ticket = Ticket(
        ticket_no=_generate_ticket_no(),
        title=title,
        content=content,
        business_system_id=business_system_id,
        assignee_type=assignee_type,
        assignee_id=assignee_id,
        assignee_agent_id=assignee_agent_id,
        supervisor_agent_id=supervisor_agent_id,
        max_collaboration_rounds=max_collaboration_rounds,
        created_by=current_user.id,
        status=STATUS_DRAFT if is_draft else STATUS_SUBMITTED,
        is_draft=is_draft,
        submitted_at=None if is_draft else now,
    )
    db.session.add(ticket)
    db.session.commit()

    # 关联附件（仅允许关联本人上传且未关联工单的附件）
    attachment_ids = data.get('attachment_ids') or []
    if attachment_ids and isinstance(attachment_ids, list):
        for att_id in attachment_ids:
            try:
                att_id = int(att_id)
            except (TypeError, ValueError):
                continue
            att = TicketAttachment.query.get(att_id)
            if att and att.ticket_id is None and att.uploaded_by == current_user.id:
                att.ticket_id = ticket.id
        db.session.commit()

    # 草稿模式：不触发AI处理
    if is_draft:
        log_operation('create', 'ticket', ticket.id, f'暂存工单草稿：{title}')
        return jsonify({'success': True, 'data': ticket.to_dict(), 'message': '草稿已暂存'})

    # 如果指派给AI，自动触发AI处理
    if assignee_type == 'ai':
        _trigger_ai_processing(ticket)
        log_operation('create', 'ticket', ticket.id, f'创建工单（指派AI）：{title}')
        # 钉钉通知：AI工单不@人，仅发送指派提醒
        try:
            from app.services.dingtalk_service import notify_ticket_assigned
            notify_ticket_assigned(ticket)
        except Exception as e:
            logger.warning(f'钉钉指派通知发送失败 ticket_id={ticket.id}: {e}')
        return jsonify({'success': True, 'data': ticket.to_dict(), 'message': '工单已提交，AI正在处理中'})

    log_operation('create', 'ticket', ticket.id, f'创建工单：{title}')

    # 钉钉通知：指派人收到工单提醒（@指派人手机号）
    try:
        from app.services.dingtalk_service import notify_ticket_assigned
        notify_ticket_assigned(ticket)
    except Exception as e:
        logger.warning(f'钉钉指派通知发送失败 ticket_id={ticket.id}: {e}')

    return jsonify({'success': True, 'data': ticket.to_dict(), 'message': '工单已提交'})


@ticket_bp.route('/<int:ticket_id>/draft', methods=['PUT'])
@login_required
def update_draft(ticket_id):
    """更新草稿工单（仅创建人可操作，且工单必须处于草稿状态）

    可更新：title, content, business_system_id, assignee_type, assignee_id, assignee_agent_id, attachment_ids
    """
    ticket = Ticket.query.get(ticket_id)
    if not ticket:
        return jsonify({'success': False, 'message': '工单不存在'}), 404
    if not ticket.is_draft:
        return jsonify({'success': False, 'message': '该工单不是草稿，无法编辑'}), 400
    if ticket.created_by != get_current_user().id:
        return jsonify({'success': False, 'message': '只能编辑自己创建的草稿'}), 403

    data = request.get_json() or {}
    title = (data.get('title') or '').strip()
    content = (data.get('content') or '').strip()
    assignee_type = (data.get('assignee_type') or 'user').strip()

    if not title:
        return jsonify({'success': False, 'message': '标题不能为空'}), 400

    business_system_id = data.get('business_system_id')
    if business_system_id:
        try:
            business_system_id = int(business_system_id)
        except (TypeError, ValueError):
            business_system_id = None

    # 处理指派
    assignee_id = None
    assignee_agent_id = None
    supervisor_agent_id = None
    max_collaboration_rounds = None
    current_user = get_current_user()

    if assignee_type == 'ai':
        assignee_agent_id = data.get('assignee_agent_id')
        if assignee_agent_id:
            try:
                assignee_agent_id = int(assignee_agent_id)
            except (TypeError, ValueError):
                assignee_agent_id = None
        if assignee_agent_id and not current_user.is_admin():
            if not current_user.can_switch_agent():
                assignee_agent_id = None
            elif not current_user.can_use_agent(assignee_agent_id):
                return jsonify({'success': False, 'message': '无权使用该AI Agent，请选择授权范围内的Agent'}), 403
        if not assignee_agent_id:
            agent = AiAgent.query.filter_by(is_active=True, is_default=True).first()
            if not agent:
                agent = AiAgent.query.filter_by(is_active=True).first()
            if agent:
                assignee_agent_id = agent.id

        # 监督者Agent（多agent协作，可选）
        supervisor_agent_id = data.get('supervisor_agent_id')
        sup = None
        if supervisor_agent_id:
            try:
                supervisor_agent_id = int(supervisor_agent_id)
            except (TypeError, ValueError):
                supervisor_agent_id = None
        if supervisor_agent_id:
            if supervisor_agent_id == assignee_agent_id:
                supervisor_agent_id = None
            else:
                sup = AiAgent.query.get(supervisor_agent_id)
                if not sup or not sup.is_active:
                    supervisor_agent_id = None

        # 无切换权限用户或未指定监督者时，自动填充默认监督者Agent（如有）
        if not supervisor_agent_id:
            default_sup = AiAgent.query.filter_by(is_active=True, agent_role='supervisor', is_default=True).first()
            if not default_sup:
                default_sup = AiAgent.query.filter_by(is_active=True, agent_role='supervisor').first()
            if default_sup and default_sup.id != assignee_agent_id:
                supervisor_agent_id = default_sup.id
                sup = default_sup

        # 最大协作轮数：自动从监督者Agent配置读取
        max_collaboration_rounds = sup.max_supervisor_rounds if sup else 3
    else:
        assignee_id = data.get('assignee_id')
        if assignee_id:
            try:
                assignee_id = int(assignee_id)
            except (TypeError, ValueError):
                return jsonify({'success': False, 'message': '指派人ID格式错误'}), 400
            assignee = User.query.get(assignee_id)
            if not assignee or not assignee.is_active:
                return jsonify({'success': False, 'message': '指派人不存在或已禁用'}), 400

    ticket.title = title
    ticket.content = content
    ticket.business_system_id = business_system_id
    ticket.assignee_type = assignee_type
    ticket.assignee_id = assignee_id
    ticket.assignee_agent_id = assignee_agent_id
    ticket.supervisor_agent_id = supervisor_agent_id
    ticket.max_collaboration_rounds = max_collaboration_rounds

    # 关联附件
    attachment_ids = data.get('attachment_ids') or []
    if attachment_ids and isinstance(attachment_ids, list):
        for att_id in attachment_ids:
            try:
                att_id = int(att_id)
            except (TypeError, ValueError):
                continue
            att = TicketAttachment.query.get(att_id)
            if att and att.ticket_id is None and att.uploaded_by == current_user.id:
                att.ticket_id = ticket.id
        db.session.commit()

    db.session.commit()
    return jsonify({'success': True, 'data': ticket.to_dict(), 'message': '草稿已更新'})


@ticket_bp.route('/<int:ticket_id>/submit', methods=['POST'])
@login_required
def submit_draft(ticket_id):
    """提交草稿工单（仅创建人可操作，且工单必须处于草稿状态）

    提交后：
      - 状态从 draft → submitted
      - 设置 submitted_at
      - 如果指派给AI，自动触发AI处理
    """
    ticket = Ticket.query.get(ticket_id)
    if not ticket:
        return jsonify({'success': False, 'message': '工单不存在'}), 404
    if not ticket.is_draft:
        return jsonify({'success': False, 'message': '该工单不是草稿，无法提交'}), 400
    if ticket.created_by != get_current_user().id:
        return jsonify({'success': False, 'message': '只能提交自己创建的草稿'}), 403

    # 校验必填字段
    if not (ticket.content or '').strip():
        return jsonify({'success': False, 'message': '工单内容不能为空，请补充内容后再提交'}), 400
    if ticket.assignee_type == 'user' and not ticket.assignee_id:
        return jsonify({'success': False, 'message': '请选择指派人后再提交'}), 400
    if ticket.assignee_type == 'ai' and not ticket.assignee_agent_id:
        # 尝试用默认Agent
        agent = AiAgent.query.filter_by(is_active=True, is_default=True).first()
        if not agent:
            agent = AiAgent.query.filter_by(is_active=True).first()
        if agent:
            ticket.assignee_agent_id = agent.id
        else:
            return jsonify({'success': False, 'message': '未找到可用的AI Agent'}), 400

    # 提交
    ticket.is_draft = False
    ticket.status = STATUS_SUBMITTED
    ticket.submitted_at = datetime.utcnow()
    db.session.commit()

    log_operation('submit', 'ticket', ticket.id, f'提交草稿工单：{ticket.title}')

    # 如果指派给AI，自动触发AI处理
    if ticket.assignee_type == 'ai':
        _trigger_ai_processing(ticket)
        # 钉钉通知：AI工单不@人，仅发送指派提醒
        try:
            from app.services.dingtalk_service import notify_ticket_assigned
            notify_ticket_assigned(ticket)
        except Exception as e:
            logger.warning(f'钉钉指派通知发送失败 ticket_id={ticket.id}: {e}')
        return jsonify({'success': True, 'data': ticket.to_dict(), 'message': '工单已提交，AI正在处理中'})

    # 钉钉通知：指派人收到工单提醒（@指派人手机号）
    try:
        from app.services.dingtalk_service import notify_ticket_assigned
        notify_ticket_assigned(ticket)
    except Exception as e:
        logger.warning(f'钉钉指派通知发送失败 ticket_id={ticket.id}: {e}')

    return jsonify({'success': True, 'data': ticket.to_dict(), 'message': '工单已提交'})


@ticket_bp.route('/<int:ticket_id>/status', methods=['PUT'])
@login_required
def update_status(ticket_id):
    """状态流转

    操作类型（action）：
      receive        指派人接收          submitted → received
      process        指派人开始处理       received → processing
      complete       指派人完成处理       processing → processed
      reject         指派人拒绝（需reason） submitted/received → rejected
      confirm        提交人核实通过       processed → closed
      reopen         提交人重新发起       processed → submitted
      appeal         提交人申诉重启（需reason） rejected → submitted
      reassign       提交人重新指派       pending_assignment → submitted（需 assignee_id 或 assignee_type='ai'）
      transfer       被指派人移交工单     received/processing → submitted（需 assignee_id 或 assignee_type='ai'）
      restart        管理员重启工单       closed → submitted
      close          管理员关闭           any → closed

    请求体：{ action: str, reason?: str, comment?: str, assignee_id?: int, assignee_type?: str }
    """
    ticket = Ticket.query.get(ticket_id)
    if not ticket:
        return jsonify({'success': False, 'message': '工单不存在'}), 404

    current_user = get_current_user()
    if not _can_access(ticket, current_user):
        return jsonify({'success': False, 'message': '无权操作此工单'}), 403

    data = request.get_json() or {}
    action = (data.get('action') or '').strip()
    reason = (data.get('reason') or '').strip()
    comment_text = (data.get('comment') or '').strip()
    now = datetime.utcnow()

    # 合并 reason 到评论
    if reason and not comment_text:
        comment_text = reason

    transitions = {
        # action: (from_statuses, to_status, role, requires_reason, comment_action)
        'receive': ([STATUS_SUBMITTED], STATUS_RECEIVED, 'assignee', False, 'status_change'),
        'process': ([STATUS_RECEIVED], STATUS_PROCESSING, 'assignee', False, 'status_change'),
        'complete': ([STATUS_PROCESSING], STATUS_PROCESSED, 'assignee', False, 'status_change'),
        'reject': ([STATUS_SUBMITTED, STATUS_RECEIVED], STATUS_REJECTED, 'assignee', True, 'reject'),
        'confirm': ([STATUS_PROCESSED], STATUS_CLOSED, 'creator', False, 'status_change'),
        'reopen': ([STATUS_PROCESSED], STATUS_SUBMITTED, 'creator', False, 'status_change'),
        'appeal': ([STATUS_REJECTED], STATUS_SUBMITTED, 'creator', True, 'appeal'),
        'reassign': ([STATUS_PENDING_ASSIGNMENT, STATUS_PENDING_CONFIRMATION], STATUS_SUBMITTED, 'creator', False, 'status_change'),
        'transfer': ([STATUS_RECEIVED, STATUS_PROCESSING], STATUS_SUBMITTED, 'assignee', False, 'status_change'),
        'restart': ([STATUS_CLOSED], STATUS_SUBMITTED, 'admin', False, 'status_change'),
        'close': (list(STATUS_LABELS.keys()), STATUS_CLOSED, 'admin', False, 'status_change'),
    }

    if action not in transitions:
        return jsonify({'success': False, 'message': f'未知操作: {action}'}), 400

    from_statuses, to_status, role, requires_reason, comment_action = transitions[action]

    # 角色校验
    if role == 'assignee' and not _is_assignee(ticket, current_user):
        return jsonify({'success': False, 'message': '仅指派人可执行此操作'}), 403
    if role == 'creator' and not (_is_creator(ticket, current_user) or current_user.is_admin()):
        return jsonify({'success': False, 'message': '仅提交人可执行此操作'}), 403
    if role == 'admin' and not current_user.is_admin():
        return jsonify({'success': False, 'message': '仅管理员可执行此操作'}), 403

    # 状态校验
    if ticket.status not in from_statuses:
        return jsonify({
            'success': False,
            'message': f'当前状态({STATUS_LABELS.get(ticket.status, ticket.status)})不允许此操作'
        }), 400

    # 必填原因校验
    if requires_reason and not reason:
        return jsonify({'success': False, 'message': '此操作必须填写原因'}), 400

    # 管理员重启已结束工单：closed → submitted，保留原指派，重置时间戳和AI状态
    if action == 'restart':
        ticket.status = STATUS_SUBMITTED
        ticket.submitted_at = now
        ticket.received_at = None
        ticket.processed_at = None
        ticket.closed_at = None
        ticket.reject_reason = None
        ticket.appeal_reason = None
        # 清空上次AI处理结果和待确认任务信息（先存档到评论，供重新处理时恢复上下文）
        if ticket.ai_result and ticket.ai_result.strip():
            _add_comment(ticket, None, f'🗂 上次AI处理结果（重启前存档，供后续处理参考）：\n\n{ticket.ai_result[:1500]}', 'ai_process', is_ai=True)
        ticket.ai_result = None
        ticket.clear_pending_action()
        # 重置多agent协作状态
        ticket.collaboration_rounds = 0
        ticket.collaboration_log = None
        ticket.final_score = None
        _add_comment(ticket, current_user.id, comment_text or '管理员重启了已结束的工单', 'status_change')
        db.session.commit()

        # 钉钉通知：重启 → @指派人（user类型）
        try:
            from app.services.dingtalk_service import notify_ticket_restarted
            admin_name = current_user.display_name or current_user.username or '管理员'
            notify_ticket_restarted(ticket, admin_name)
        except Exception as e:
            logger.warning(f'钉钉重启通知发送失败 ticket_id={ticket.id}: {e}')

        log_operation('status_change', 'ticket', ticket.id, f'工单状态流转：重启 → 已提交（{ticket.title}）')

        # 如果原指派给AI，重新触发AI处理
        if ticket.assignee_type == 'ai':
            _trigger_ai_processing(ticket)
            return jsonify({'success': True, 'data': ticket.to_dict(include_comments=True),
                            'message': '工单已重启，AI正在处理中'})
        return jsonify({'success': True, 'data': ticket.to_dict(include_comments=True),
                        'message': '工单已重启'})

    # 重新指派 / 重新发起 / 移交工单 特殊处理（都需要重新指派）
    if action in ('reassign', 'reopen', 'transfer'):
        new_assignee_type = (data.get('assignee_type') or '').strip()
        new_assignee_id = data.get('assignee_id')
        new_assignee_agent_id = data.get('assignee_agent_id')

        # reopen时如果未提供指派类型，默认保留原指派
        if action == 'reopen' and not new_assignee_type:
            new_assignee_type = ticket.assignee_type or 'user'
            # 保留原指派人/Agent
            new_assignee_id = ticket.assignee_id
            new_assignee_agent_id = ticket.assignee_agent_id
        elif not new_assignee_type:
            new_assignee_type = 'user'

        # transfer 必须指定新的指派对象，不能移交给原指派人自己
        if action == 'transfer':
            if new_assignee_type == 'user' and new_assignee_id and int(new_assignee_id) == ticket.assignee_id:
                return jsonify({'success': False, 'message': '不能移交给当前指派人自己'}), 400
            if new_assignee_type == ticket.assignee_type and new_assignee_agent_id and int(new_assignee_agent_id) == (ticket.assignee_agent_id or 0):
                return jsonify({'success': False, 'message': '不能移交给当前指派的AI Agent'}), 400

        if new_assignee_type == 'ai':
            if new_assignee_agent_id:
                try:
                    new_assignee_agent_id = int(new_assignee_agent_id)
                except (TypeError, ValueError):
                    new_assignee_agent_id = None

            # 权限校验：普通用户无切换Agent权限时，忽略指定的Agent，直接用默认
            # 普通用户有切换权限时，校验指定的Agent是否在授权范围内
            if new_assignee_agent_id and not current_user.is_admin():
                if not current_user.can_switch_agent():
                    new_assignee_agent_id = None
                elif not current_user.can_use_agent(new_assignee_agent_id):
                    return jsonify({'success': False, 'message': '无权使用该AI Agent，请选择授权范围内的Agent'}), 403

            if not new_assignee_agent_id:
                agent = AiAgent.query.filter_by(is_active=True, is_default=True).first()
                if not agent:
                    agent = AiAgent.query.filter_by(is_active=True).first()
                if agent:
                    new_assignee_agent_id = agent.id

            # 监督者Agent（多agent协作，可选）
            new_supervisor_agent_id = data.get('supervisor_agent_id')
            if new_supervisor_agent_id:
                try:
                    new_supervisor_agent_id = int(new_supervisor_agent_id)
                except (TypeError, ValueError):
                    new_supervisor_agent_id = None
            if new_supervisor_agent_id:
                if new_supervisor_agent_id == new_assignee_agent_id:
                    new_supervisor_agent_id = None
                else:
                    sup = AiAgent.query.get(new_supervisor_agent_id)
                    if not sup or not sup.is_active:
                        new_supervisor_agent_id = None

            # 无切换权限用户或未指定监督者时，自动填充默认监督者Agent（如有）
            if not new_supervisor_agent_id:
                default_sup = AiAgent.query.filter_by(is_active=True, agent_role='supervisor', is_default=True).first()
                if not default_sup:
                    default_sup = AiAgent.query.filter_by(is_active=True, agent_role='supervisor').first()
                if default_sup and default_sup.id != new_assignee_agent_id:
                    new_supervisor_agent_id = default_sup.id
                    sup = default_sup

            # 最大协作轮数：自动从监督者Agent配置读取
            new_max_collaboration_rounds = sup.max_supervisor_rounds if sup else 3

            ticket.assignee_type = 'ai'
            ticket.assignee_id = None
            ticket.assignee_agent_id = new_assignee_agent_id
            ticket.supervisor_agent_id = new_supervisor_agent_id
            ticket.max_collaboration_rounds = new_max_collaboration_rounds
        else:
            if not new_assignee_id:
                return jsonify({'success': False, 'message': '请选择新的指派人'}), 400
            try:
                new_assignee_id = int(new_assignee_id)
            except (TypeError, ValueError):
                return jsonify({'success': False, 'message': '指派人ID格式错误'}), 400
            assignee = User.query.get(new_assignee_id)
            if not assignee or not assignee.is_active:
                return jsonify({'success': False, 'message': '指派人不存在或已禁用'}), 400
            ticket.assignee_type = 'user'
            ticket.assignee_id = new_assignee_id
            ticket.assignee_agent_id = None
            ticket.supervisor_agent_id = None
            ticket.max_collaboration_rounds = 3

        ticket.status = STATUS_SUBMITTED
        ticket.submitted_at = now
        ticket.received_at = None
        ticket.processed_at = None
        ticket.closed_at = None
        ticket.reject_reason = None
        ticket.appeal_reason = None
        # 清空上次AI处理结果和待确认任务信息（先存档到评论，供重新处理时恢复上下文）
        if ticket.ai_result and ticket.ai_result.strip():
            _add_comment(ticket, None, f'🗂 上次AI处理结果（重新发起前存档，供后续处理参考）：\n\n{ticket.ai_result[:1500]}', 'ai_process', is_ai=True)
        ticket.ai_result = None
        ticket.clear_pending_action()
        # 重置多agent协作状态
        ticket.collaboration_rounds = 0
        ticket.collaboration_log = None
        ticket.final_score = None

        # 更新工单标题和内容（如果有提供），并记录修改历史
        new_title = (data.get('title') or '').strip()
        new_content = (data.get('content') or '').strip()
        changes = []
        if new_title and new_title != (ticket.title or ''):
            changes.append(f'**标题**：\n- 旧：{ticket.title or "（空）"}\n- 新：{new_title}')
            ticket.title = new_title
        if new_content and new_content != (ticket.content or ''):
            # 内容较长时截断显示
            old_preview = (ticket.content or '')[:200] + ('...' if len(ticket.content or '') > 200 else '')
            new_preview = new_content[:200] + ('...' if len(new_content) > 200 else '')
            changes.append(f'**内容**已更新（{len(ticket.content or "")}字 → {len(new_content)}字）')
            ticket.content = new_content
        if changes:
            change_log = '\n\n'.join(changes)
            _add_comment(ticket, current_user.id, f'📝 工单内容已修改：\n\n{change_log}', 'status_change')

        if action == 'reassign':
            action_msg = '提交人重新指派了工单'
        elif action == 'transfer':
            if new_assignee_type == 'ai':
                action_msg = '被指派人将工单移交给AI处理'
            else:
                action_msg = '被指派人将工单移交给其他人处理'
        else:
            action_msg = '提交人重新发起了工单'

        _add_comment(ticket, current_user.id, comment_text or action_msg, 'status_change')

        db.session.commit()

        # 如果重新指派给AI，触发AI处理
        if new_assignee_type == 'ai':
            _trigger_ai_processing(ticket)

        if action == 'reassign':
            msg = '工单已重新指派'
        elif action == 'transfer':
            msg = '工单已移交' + ('给AI' if new_assignee_type == 'ai' else '')
        else:
            msg = '工单已重新发起'
        log_operation('status_change', 'ticket', ticket.id,
                      f'工单状态流转：{STATUS_LABELS.get(ticket.status, ticket.status)}（{ticket.title}）')
        return jsonify({
            'success': True,
            'data': ticket.to_dict(include_comments=True),
            'message': msg + ('，AI正在处理中' if new_assignee_type == 'ai' else '')
        })

    # 执行流转
    ticket.status = to_status

    # 记录拒绝/申诉原因到冗余字段
    if action == 'reject':
        ticket.reject_reason = reason
    elif action == 'appeal':
        ticket.appeal_reason = reason
        ticket.reject_reason = None

    # 更新时间戳
    if to_status == STATUS_RECEIVED:
        ticket.received_at = now
    elif to_status == STATUS_PROCESSED:
        ticket.processed_at = now
    elif to_status == STATUS_CLOSED:
        ticket.closed_at = now
    elif to_status == STATUS_SUBMITTED and action == 'appeal':
        ticket.submitted_at = now
        ticket.received_at = None
        ticket.processed_at = None
        ticket.closed_at = None

    # 添加评论记录
    if comment_text:
        _add_comment(ticket, current_user.id, comment_text, comment_action)
    else:
        # 状态变更也记录一条系统评论
        status_comment = f'状态变更为「{STATUS_LABELS.get(to_status, to_status)}」'
        _add_comment(ticket, current_user.id, status_comment, 'status_change')

    db.session.commit()

    # 钉钉通知规则：
    # - 指派给人的工单：complete（processing→processed）→ 通知提交人核实
    # - 人工/AI工单：confirm（质检验收通过 processed→closed）→ 通知提交人完成
    if action == 'complete' and ticket.assignee_type == 'user':
        try:
            from app.services.dingtalk_service import notify_ticket_processed
            notify_ticket_processed(ticket)
        except Exception as e:
            logger.warning(f'钉钉已处理通知发送失败 ticket_id={ticket.id}: {e}')
    elif action == 'confirm':
        try:
            from app.services.dingtalk_service import notify_ticket_completed
            notify_ticket_completed(ticket)
        except Exception as e:
            logger.warning(f'钉钉完成通知发送失败 ticket_id={ticket.id}: {e}')

    log_operation('status_change', 'ticket', ticket.id,
                  f'工单状态流转：{action} → {STATUS_LABELS.get(to_status, to_status)}（{ticket.title}）')

    return jsonify({
        'success': True,
        'data': ticket.to_dict(include_comments=True),
        'message': f'工单已{STATUS_LABELS.get(to_status, to_status)}'
    })


@ticket_bp.route('/<int:ticket_id>/comments', methods=['POST'])
@login_required
def add_comment(ticket_id):
    """添加评论"""
    ticket = Ticket.query.get(ticket_id)
    if not ticket:
        return jsonify({'success': False, 'message': '工单不存在'}), 404

    current_user = get_current_user()
    if not _can_access(ticket, current_user):
        return jsonify({'success': False, 'message': '无权评论此工单'}), 403

    # 工单已结束，禁止评论
    if ticket.status == STATUS_CLOSED:
        return jsonify({'success': False, 'message': '工单已结束，无法发表评论'}), 400

    data = request.get_json() or {}
    content = (data.get('content') or '').strip()
    if not content:
        return jsonify({'success': False, 'message': '评论内容不能为空'}), 400

    comment = _add_comment(ticket, current_user.id, content, 'comment')
    db.session.commit()

    # 如果工单处于待确认状态，且评论人是提交人，且评论含确认关键词，则自动触发确认执行
    if (ticket.status == STATUS_PENDING_CONFIRMATION
            and ticket.assignee_type == 'ai'
            and ticket.created_by == current_user.id):
        confirm_keywords = ['同意', '确认执行', '确认', '同意执行', '继续执行', '执行', 'confirmed', 'yes']
        content_lower = content.lower().strip()
        if any(kw in content_lower for kw in confirm_keywords):
            try:
                _confirm_ticket_action(ticket, current_user)
                return jsonify({'success': True, 'data': comment.to_dict(),
                                'message': '已确认执行，AI正在处理中'})
            except Exception as e:
                logger.error(f'评论触发确认执行失败 ticket_id={ticket_id}: {e}', exc_info=True)
                return jsonify({'success': True, 'data': comment.to_dict(),
                                'message': f'评论已添加，但触发确认执行失败: {str(e)}'})

    return jsonify({'success': True, 'data': comment.to_dict(), 'message': '评论已添加'})


@ticket_bp.route('/<int:ticket_id>/retry-ai', methods=['POST'])
@login_required
def retry_ai_processing(ticket_id):
    """重新触发AI处理（仅待指派状态的工单，且当前指派给AI）"""
    ticket = Ticket.query.get(ticket_id)
    if not ticket:
        return jsonify({'success': False, 'message': '工单不存在'}), 404

    current_user = get_current_user()
    if not _can_access(ticket, current_user):
        return jsonify({'success': False, 'message': '无权操作此工单'}), 403

    if ticket.status not in (STATUS_PENDING_ASSIGNMENT, STATUS_PENDING_CONFIRMATION):
        return jsonify({'success': False, 'message': '仅待指派或待确认状态的工单可重新触发AI处理'}), 400

    if ticket.assignee_type != 'ai':
        return jsonify({'success': False, 'message': '仅指派给AI的工单可重新触发AI处理'}), 400

    # 清空待确认任务信息并重新触发
    ticket.clear_pending_action()
    ticket.status = STATUS_SUBMITTED
    ticket.submitted_at = datetime.utcnow()
    db.session.commit()
    _trigger_ai_processing(ticket)

    return jsonify({'success': True, 'message': 'AI正在重新处理中'})


@ticket_bp.route('/<int:ticket_id>/confirm-action', methods=['POST'])
@login_required
def confirm_ticket_action(ticket_id):
    """提交人确认执行待确认的数据变更操作

    仅待确认状态(pending_confirmation)且指派给AI的工单可操作，仅提交人可确认。
    """
    ticket = Ticket.query.get(ticket_id)
    if not ticket:
        return jsonify({'success': False, 'message': '工单不存在'}), 404

    current_user = get_current_user()
    if ticket.created_by != current_user.id and not current_user.is_admin():
        return jsonify({'success': False, 'message': '仅提交人可确认执行'}), 403

    if ticket.status != STATUS_PENDING_CONFIRMATION:
        return jsonify({'success': False, 'message': f'当前状态({STATUS_LABELS.get(ticket.status, ticket.status)})不允许确认操作'}), 400

    if ticket.assignee_type != 'ai':
        return jsonify({'success': False, 'message': '仅指派给AI的工单支持确认执行'}), 400

    pending_action = ticket.get_pending_action()
    if not pending_action:
        return jsonify({'success': False, 'message': '没有待确认执行的任务信息'}), 400

    try:
        _confirm_ticket_action(ticket, current_user)
        return jsonify({
            'success': True,
            'message': '已确认执行，AI正在执行数据变更操作',
            'data': ticket.to_dict(include_comments=True),
        })
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 400


@ticket_bp.route('/<int:ticket_id>/cancel-action', methods=['POST'])
@login_required
def cancel_ticket_action(ticket_id):
    """提交人取消待确认的数据变更操作

    将工单从 pending_confirmation 转为 pending_assignment，清空pending_action。
    """
    ticket = Ticket.query.get(ticket_id)
    if not ticket:
        return jsonify({'success': False, 'message': '工单不存在'}), 404

    current_user = get_current_user()
    if ticket.created_by != current_user.id and not current_user.is_admin():
        return jsonify({'success': False, 'message': '仅提交人可取消'}), 403

    if ticket.status != STATUS_PENDING_CONFIRMATION:
        return jsonify({'success': False, 'message': f'当前状态({STATUS_LABELS.get(ticket.status, ticket.status)})不允许取消操作'}), 400

    pending_action = ticket.get_pending_action() or {}
    if 'tasks' in pending_action and isinstance(pending_action['tasks'], list):
        task_names = '、'.join(t.get('task_name', '未命名任务') for t in pending_action['tasks']) if pending_action['tasks'] else '数据变更操作'
    else:
        task_names = pending_action.get('task_name', '') or '数据变更操作'
    ticket.status = STATUS_PENDING_ASSIGNMENT
    ticket.clear_pending_action()
    _add_comment(ticket, current_user.id, f'提交人取消了数据变更操作「{task_names}」，工单转为待指派', 'status_change')
    db.session.commit()

    return jsonify({
        'success': True,
        'message': '已取消执行，工单转为待指派',
        'data': ticket.to_dict(include_comments=True),
    })


@ticket_bp.route('/<int:ticket_id>', methods=['DELETE'])
@admin_required
def delete_ticket(ticket_id):
    """删除工单（仅管理员）"""
    ticket = Ticket.query.get(ticket_id)
    if not ticket:
        return jsonify({'success': False, 'message': '工单不存在'}), 404

    db.session.delete(ticket)
    db.session.commit()
    return jsonify({'success': True, 'message': '工单已删除'})


@ticket_bp.route('/assignees', methods=['GET'])
@login_required
def list_assignees():
    """获取可指派的用户列表（供所有登录用户选择指派人）

    返回启用的用户简要信息：id, username, display_name
    """
    users = User.query.filter_by(is_active=True).order_by(User.username.asc()).all()
    data = [
        {
            'id': u.id,
            'username': u.username,
            'display_name': u.display_name or u.username,
        }
        for u in users
    ]
    return jsonify({'success': True, 'data': data})


@ticket_bp.route('/ai-agents', methods=['GET'])
@login_required
def list_ai_agents():
    """获取可指派的AI Agent列表

    权限规则：
      - 管理员：返回所有启用的Agent
      - 普通用户有切换Agent权限：返回授权过的Agent（含默认）
      - 普通用户无切换Agent权限：返回空列表，前端隐藏选择框直接用默认Agent
    返回 can_switch_agent 标识供前端控制是否显示Agent选择框
    """
    current_user = get_current_user()
    can_switch = current_user.can_switch_agent()

    if current_user.is_admin():
        agents = AiAgent.query.filter_by(is_active=True).order_by(AiAgent.is_default.desc(), AiAgent.name).all()
    elif can_switch:
        # 有切换权限：返回授权过的Agent（get_allowed_agents 已包含默认Agent）
        agents = current_user.get_allowed_agents()
        # 按 is_default 优先排序
        agents = sorted(agents, key=lambda a: (not a.is_default, a.name))
    else:
        # 无切换权限：返回空列表，前端直接用默认Agent
        agents = []

    data = [
        {
            'id': a.id,
            'name': a.name,
            'description': a.description or '',
            'agent_role': a.agent_role or 'general',
            'can_confirm_execution': bool(a.can_confirm_execution),
            'can_retry_processing': bool(a.can_retry_processing),
            'can_close_ticket': bool(a.can_close_ticket),
            'max_supervisor_rounds': a.max_supervisor_rounds if a.max_supervisor_rounds else 3,
            'is_default': a.is_default,
        }
        for a in agents
    ]
    return jsonify({'success': True, 'data': data, 'can_switch_agent': can_switch})


@ticket_bp.route('/upload', methods=['POST'])
@login_required
def upload_attachment():
    """上传工单附件（图片/视频）

    返回 { url, filename, size, type }
    """
    if 'file' not in request.files:
        return jsonify({'success': False, 'message': '未上传文件'}), 400

    file = request.files['file']
    if not file.filename:
        return jsonify({'success': False, 'message': '文件名为空'}), 400

    # 允许的扩展名
    allowed_img = {'.png', '.jpg', '.jpeg', '.gif', '.webp', '.bmp'}
    allowed_video = {'.mp4', '.webm', '.mov', '.avi', '.mkv'}
    ext = os.path.splitext(file.filename)[1].lower()

    if ext not in allowed_img and ext not in allowed_video:
        return jsonify({'success': False, 'message': f'不支持的文件类型: {ext}'}), 400

    # MIME type validation (prevent extension spoofing)
    import magic
    file_content = file.read(2048)
    file.seek(0)
    try:
        mime_type = magic.from_buffer(file_content, mime=True)
        if ext in allowed_img and not mime_type.startswith('image/'):
            return jsonify({'success': False, 'message': '文件内容与扩展名不匹配（非图片文件）'}), 400
        if ext in allowed_video and not mime_type.startswith('video/'):
            return jsonify({'success': False, 'message': '文件内容与扩展名不匹配（非视频文件）'}), 400
    except Exception:
        # If magic library is not available, skip MIME validation
        pass

    # 保存到 uploads/tickets/
    upload_dir = os.path.join(current_app.config['UPLOAD_FOLDER'], 'tickets')
    os.makedirs(upload_dir, exist_ok=True)

    filename = f"ticket_{uuid.uuid4().hex[:12]}{ext}"
    file_path = os.path.join(upload_dir, filename)
    file.save(file_path)

    file_type = 'image' if ext in allowed_img else 'video'
    size = os.path.getsize(file_path)

    # 返回相对 URL，由前端拼接
    url = f"/api/tickets/files/{filename}"

    return jsonify({
        'success': True,
        'data': {
            'url': url,
            'filename': file.filename,
            'saved_name': filename,
            'size': size,
            'type': file_type,
        }
    })


@ticket_bp.route('/files/<filename>', methods=['GET'])
@login_required
def serve_file(filename):
    """访问工单附件文件"""
    from flask import send_from_directory
    upload_dir = os.path.join(current_app.config['UPLOAD_FOLDER'], 'tickets')
    return send_from_directory(upload_dir, filename)


# 工单附件允许的文件类型由系统配置维护（默认：数据文件 + 压缩包 + 文档 + 图片）
# 附件大小上限：50MB
TICKET_ATTACHMENT_MAX_SIZE = 50 * 1024 * 1024


@ticket_bp.route('/attachments/upload', methods=['POST'])
@login_required
def upload_ticket_attachment():
    """上传工单附件（提交工单时携带的数据文件，暂存待工单创建后关联）

    返回 { id, file_name, file_size }
    """
    if 'file' not in request.files:
        return jsonify({'success': False, 'message': '未上传文件'}), 400

    file = request.files['file']
    if not file.filename:
        return jsonify({'success': False, 'message': '文件名为空'}), 400

    ext = os.path.splitext(file.filename)[1].lower()
    from app.utils.upload_config import get_ticket_attachment_extensions
    allowed_exts = get_ticket_attachment_extensions()
    if ext.lstrip('.') not in allowed_exts:
        allowed_text = '、'.join(f'.{e}' for e in allowed_exts)
        return jsonify({'success': False, 'message': f'不支持的文件类型: {ext or "无扩展名"}，支持: {allowed_text}'}), 400

    upload_dir = os.path.join(current_app.config['UPLOAD_FOLDER'], 'tickets', 'attachments')
    os.makedirs(upload_dir, exist_ok=True)

    saved_name = f"att_{uuid.uuid4().hex[:12]}{ext}"
    file_path = os.path.join(upload_dir, saved_name)
    file.save(file_path)

    size = os.path.getsize(file_path)
    if size > TICKET_ATTACHMENT_MAX_SIZE:
        os.remove(file_path)
        return jsonify({'success': False, 'message': f'文件过大（{size // 1024 // 1024}MB），最大支持50MB'}), 400

    current_user = get_current_user()
    att = TicketAttachment(
        ticket_id=None,
        file_path=file_path,
        file_name=file.filename,
        file_size=size,
        uploaded_by=current_user.id,
    )
    db.session.add(att)
    db.session.commit()

    return jsonify({'success': True, 'data': att.to_dict()})


@ticket_bp.route('/attachments/<int:att_id>', methods=['DELETE'])
@login_required
def delete_ticket_attachment(att_id):
    """删除暂存附件（仅上传者本人，且未关联到工单）"""
    att = TicketAttachment.query.get(att_id)
    if not att:
        return jsonify({'success': False, 'message': '附件不存在'}), 404
    current_user = get_current_user()
    if att.uploaded_by != current_user.id and not current_user.is_admin():
        return jsonify({'success': False, 'message': '只能删除自己上传的附件'}), 403
    if att.ticket_id:
        return jsonify({'success': False, 'message': '附件已关联到工单，无法删除'}), 400

    try:
        if os.path.exists(att.file_path):
            os.remove(att.file_path)
    except OSError:
        pass
    db.session.delete(att)
    db.session.commit()
    return jsonify({'success': True, 'message': '附件已删除'})


@ticket_bp.route('/<int:ticket_id>/attachments/<int:att_id>/download', methods=['GET'])
@login_required
def download_ticket_attachment(ticket_id, att_id):
    """下载工单附件（工单创建人/指派人/管理员可见）"""
    from flask import send_file
    ticket = Ticket.query.get(ticket_id)
    if not ticket:
        return jsonify({'success': False, 'message': '工单不存在'}), 404
    current_user = get_current_user()
    if not _can_access(ticket, current_user):
        return jsonify({'success': False, 'message': '无权访问'}), 403

    att = TicketAttachment.query.filter_by(id=att_id, ticket_id=ticket_id).first()
    if not att:
        return jsonify({'success': False, 'message': '附件不存在'}), 404
    if not os.path.exists(att.file_path):
        return jsonify({'success': False, 'message': '文件已被删除或移动'}), 404

    return send_file(att.file_path, as_attachment=True, download_name=att.file_name)


@ticket_bp.route('/<int:ticket_id>/comments/<int:comment_id>/attachment', methods=['GET'])
@login_required
def download_comment_attachment(ticket_id, comment_id):
    """下载工单评论中的附件（导出结果文件等）"""
    from flask import send_file
    ticket = Ticket.query.get(ticket_id)
    if not ticket:
        return jsonify({'success': False, 'message': '工单不存在'}), 404
    current_user = get_current_user()
    if not _can_access(ticket, current_user):
        return jsonify({'success': False, 'message': '无权访问'}), 403

    comment = TicketComment.query.filter_by(id=comment_id, ticket_id=ticket_id).first()
    if not comment or not comment.attachment_path:
        return jsonify({'success': False, 'message': '附件不存在'}), 404

    file_path = comment.attachment_path
    if not os.path.exists(file_path):
        return jsonify({'success': False, 'message': '文件已被删除或移动'}), 404

    download_name = comment.attachment_name or os.path.basename(file_path)
    return send_file(file_path, as_attachment=True, download_name=download_name)


@ticket_bp.route('/stats', methods=['GET'])
@login_required
def get_stats():
    """工单统计（用于 Dashboard）"""
    current_user = get_current_user()
    is_admin = bool(current_user and current_user.is_admin())

    query = Ticket.query
    if not is_admin and current_user:
        query = query.filter(
            db.or_(Ticket.created_by == current_user.id, Ticket.assignee_id == current_user.id)
        )

    total = query.count()
    by_status = {}
    for status, label in STATUS_LABELS.items():
        by_status[status] = query.filter_by(status=status).count()

    active_count = sum(by_status.get(s, 0) for s in
                       [STATUS_SUBMITTED, STATUS_RECEIVED, STATUS_PROCESSING, STATUS_PROCESSED, STATUS_PENDING_ASSIGNMENT])

    return jsonify({
        'success': True,
        'data': {
            'total': total,
            'active': active_count,
            'by_status': by_status,
            'status_labels': STATUS_LABELS,
        }
    })


@ticket_bp.route('/analytics', methods=['GET'])
@login_required
def get_analytics():
    """工单统计分析

    支持按天/月/年维度统计每个用户的工单提交数、处理数、完成数、完成占比、平均处理时长。

    查询参数：
      dimension  维度：day/month/year，默认 month
      start_date 起始日期 YYYY-MM-DD（含）
      end_date   结束日期 YYYY-MM-DD（含）
      date_field 时间字段：submitted(按提交时间，默认)/processed(按处理完成时间)
    """
    from sqlalchemy import func

    current_user = get_current_user()
    is_admin = bool(current_user and current_user.is_admin())

    dimension = (request.args.get('dimension') or 'month').strip().lower()
    if dimension not in ('day', 'month', 'year'):
        dimension = 'month'
    date_field = (request.args.get('date_field') or 'submitted').strip().lower()
    if date_field not in ('submitted', 'processed'):
        date_field = 'submitted'

    # 时间范围解析
    def _parse_date(s, end_of_day=False):
        if not s:
            return None
        try:
            d = datetime.strptime(s, '%Y-%m-%d')
            if end_of_day:
                d = d.replace(hour=23, minute=59, second=59)
            return d
        except ValueError:
            return None

    start_date = _parse_date(request.args.get('start_date'))
    end_date = _parse_date(request.args.get('end_date'), end_of_day=True)

    # 时间字段选择
    # submitted: 趋势图按提交时间分组；processed: 趋势图按处理完成时间分组
    time_col = Ticket.submitted_at if date_field == 'submitted' else Ticket.processed_at

    def _apply_time_filter(query, col):
        """对查询应用时间范围过滤"""
        q = query.filter(col.isnot(None))
        if start_date:
            q = q.filter(col >= start_date)
        if end_date:
            q = q.filter(col <= end_date)
        return q

    # 趋势图基础查询：按选定时间字段过滤
    period_base = _apply_time_filter(Ticket.query, time_col)

    # 用户统计基础查询：
    # - 提交数：始终按 submitted_at 过滤时间范围
    # - 处理相关统计：按选定时间字段过滤（与趋势图一致）
    submitted_base = _apply_time_filter(Ticket.query, Ticket.submitted_at)
    processed_base = _apply_time_filter(Ticket.query, time_col)

    # 按维度分组的时间表达式（北京时间 = UTC + 8h）
    if dimension == 'day':
        time_expr = func.date(func.convert_tz(time_col, '+00:00', '+08:00'))
        date_label = '日期'
    elif dimension == 'year':
        time_expr = func.year(func.convert_tz(time_col, '+00:00', '+08:00'))
        date_label = '年份'
    else:
        time_expr = func.date_format(func.convert_tz(time_col, '+00:00', '+08:00'), '%Y-%m')
        date_label = '月份'

    # 时段维度汇总（总览）
    period_query = period_base.with_entities(
        time_expr.label('period'),
        func.count(Ticket.id).label('count'),
    ).group_by(time_expr).order_by(time_expr)

    period_rows = period_query.all()
    periods = []
    for row in period_rows:
        periods.append({'period': str(row.period), 'count': row.count})

    # 各用户统计
    # 1) 提交数（按 created_by）
    # 2) 被指派处理数（按 assignee_id，仅指派给具体人的工单）
    # 3) 处理完成数（被指派且状态为 processed/closed）
    # 4) 平均处理时长（processed_at - received_at，按 assignee_id 聚合）

    def _aggregate_by_user(base_q, group_col, extra_filters=None):
        """按指定列聚合统计"""
        q = base_q.filter(group_col.isnot(None))
        if extra_filters is not None:
            q = q.filter(extra_filters)
        return q.with_entities(
            group_col.label('user_id'),
            func.count(Ticket.id).label('count'),
        ).group_by(group_col)

    user_assignee_filter = Ticket.assignee_type == 'user'

    # 提交数统计（按 created_by，用 submitted_base）
    submitted_rows = _aggregate_by_user(submitted_base, Ticket.created_by).all()
    # 处理数统计（被指派给具体人，用 processed_base）
    assigned_rows = _aggregate_by_user(processed_base, Ticket.assignee_id, user_assignee_filter).all()
    # 完成数统计（被指派且状态为已处理/已结束）
    completed_rows = _aggregate_by_user(
        processed_base, Ticket.assignee_id,
        db.and_(user_assignee_filter, Ticket.status.in_([STATUS_PROCESSED, STATUS_CLOSED]))
    ).all()
    # 平均处理时长统计：查询每个用户处理完成的工单明细，Python端计算平均时长
    # 优先用 received_at → processed_at（实际处理耗时），无法获取时用 submitted_at → processed_at
    duration_query = processed_base.filter(
        user_assignee_filter,
        Ticket.assignee_id.isnot(None),
        Ticket.processed_at.isnot(None),
    ).with_entities(
        Ticket.assignee_id.label('user_id'),
        Ticket.received_at,
        Ticket.submitted_at,
        Ticket.processed_at,
    )
    duration_rows = duration_query.all()

    # AI Agent 统计：按 assignee_agent_id 聚合（指派给AI的工单）
    ai_assignee_filter = Ticket.assignee_type == 'ai'
    ai_assigned_rows = _aggregate_by_user(processed_base, Ticket.assignee_agent_id, ai_assignee_filter).all()
    ai_completed_rows = _aggregate_by_user(
        processed_base, Ticket.assignee_agent_id,
        db.and_(ai_assignee_filter, Ticket.status.in_([STATUS_PROCESSED, STATUS_CLOSED]))
    ).all()
    # AI 待确认工单数
    ai_pending_rows = _aggregate_by_user(
        processed_base, Ticket.assignee_agent_id,
        db.and_(ai_assignee_filter, Ticket.status == STATUS_PENDING_CONFIRMATION)
    ).all()
    # AI 失败转待指派工单数
    ai_failed_rows = _aggregate_by_user(
        processed_base, Ticket.assignee_agent_id,
        db.and_(ai_assignee_filter, Ticket.status == STATUS_PENDING_ASSIGNMENT)
    ).all()
    # AI 处理时长明细
    ai_duration_query = processed_base.filter(
        ai_assignee_filter,
        Ticket.assignee_agent_id.isnot(None),
        Ticket.processed_at.isnot(None),
    ).with_entities(
        Ticket.assignee_agent_id.label('agent_id'),
        Ticket.received_at,
        Ticket.submitted_at,
        Ticket.processed_at,
    )
    ai_duration_rows = ai_duration_query.all()

    # AI Token 消耗明细（按 agent 聚合）
    ai_token_query = processed_base.filter(
        ai_assignee_filter,
        Ticket.assignee_agent_id.isnot(None),
        Ticket.ai_total_tokens > 0,
    ).with_entities(
        Ticket.assignee_agent_id.label('agent_id'),
        func.sum(Ticket.ai_total_tokens).label('total_tokens'),
        func.sum(Ticket.ai_prompt_tokens).label('prompt_tokens'),
        func.sum(Ticket.ai_completion_tokens).label('completion_tokens'),
        func.sum(Ticket.ai_cache_creation_tokens).label('cache_creation_tokens'),
        func.sum(Ticket.ai_cache_read_tokens).label('cache_read_tokens'),
        func.sum(Ticket.ai_headroom_original_tokens).label('headroom_original_tokens'),
        func.sum(Ticket.ai_headroom_saved_tokens).label('headroom_saved_tokens'),
    ).group_by(Ticket.assignee_agent_id)
    ai_token_rows = ai_token_query.all()

    # AI 评分统计（按 agent 聚合，只统计有评分的工单）
    ai_score_query = processed_base.filter(
        ai_assignee_filter,
        Ticket.assignee_agent_id.isnot(None),
        Ticket.final_score.isnot(None),
        Ticket.final_score > 0,
    ).with_entities(
        Ticket.assignee_agent_id.label('agent_id'),
        func.avg(Ticket.final_score).label('avg_score'),
        func.count(Ticket.id).label('scored_count'),
    ).group_by(Ticket.assignee_agent_id)
    ai_score_rows = ai_score_query.all()

    # 汇总到用户维度
    user_map = {}  # user_id -> {submitted, assigned, completed, avg_duration, durations}

    for row in submitted_rows:
        user_map.setdefault(row.user_id, {})['submitted'] = row.count
    for row in assigned_rows:
        user_map.setdefault(row.user_id, {})['assigned'] = row.count
    for row in completed_rows:
        user_map.setdefault(row.user_id, {})['completed'] = row.count
    # 平均处理时长：收集每个用户的处理耗时（秒），后续统一计算平均值
    for row in duration_rows:
        uid = row.user_id
        # 优先用 received_at → processed_at，无法获取时用 submitted_at → processed_at
        start_time = row.received_at or row.submitted_at
        if start_time and row.processed_at:
            delta_sec = (row.processed_at - start_time).total_seconds()
            if delta_sec > 0:
                user_map.setdefault(uid, {}).setdefault('durations', []).append(delta_sec)

    # AI Agent 维度汇总
    agent_map = {}  # agent_id -> {assigned, completed, pending, failed, durations}
    for row in ai_assigned_rows:
        agent_map.setdefault(row.user_id, {})['assigned'] = row.count
    for row in ai_completed_rows:
        agent_map.setdefault(row.user_id, {})['completed'] = row.count
    for row in ai_pending_rows:
        agent_map.setdefault(row.user_id, {})['pending'] = row.count
    for row in ai_failed_rows:
        agent_map.setdefault(row.user_id, {})['failed'] = row.count
    for row in ai_duration_rows:
        aid = row.agent_id
        start_time = row.received_at or row.submitted_at
        if start_time and row.processed_at:
            delta_sec = (row.processed_at - start_time).total_seconds()
            if delta_sec > 0:
                agent_map.setdefault(aid, {}).setdefault('durations', []).append(delta_sec)

    # AI Token 消耗汇总到 agent_map
    for row in ai_token_rows:
        aid = row.agent_id
        agent_map.setdefault(aid, {})['total_tokens'] = row.total_tokens or 0
        agent_map.setdefault(aid, {})['prompt_tokens'] = row.prompt_tokens or 0
        agent_map.setdefault(aid, {})['completion_tokens'] = row.completion_tokens or 0
        agent_map.setdefault(aid, {})['cache_creation_tokens'] = row.cache_creation_tokens or 0
        agent_map.setdefault(aid, {})['cache_read_tokens'] = row.cache_read_tokens or 0
        agent_map.setdefault(aid, {})['headroom_original_tokens'] = row.headroom_original_tokens or 0
        agent_map.setdefault(aid, {})['headroom_saved_tokens'] = row.headroom_saved_tokens or 0

    # AI 评分汇总到 agent_map
    for row in ai_score_rows:
        aid = row.agent_id
        agent_map.setdefault(aid, {})['avg_score'] = round(float(row.avg_score or 0), 1)
        agent_map.setdefault(aid, {})['scored_count'] = row.scored_count or 0

    # 获取用户信息
    user_ids = list(user_map.keys())
    users_info = {}
    if user_ids:
        users = User.query.filter(User.id.in_(user_ids)).all()
        for u in users:
            users_info[u.id] = {
                'username': u.username,
                'display_name': u.display_name or u.username,
            }

    # 非管理员只看自己的统计
    if not is_admin and current_user:
        user_map = {k: v for k, v in user_map.items() if k == current_user.id}

    # 组装返回数据
    user_stats = []
    for uid, stats in user_map.items():
        submitted = stats.get('submitted', 0)
        assigned = stats.get('assigned', 0)
        completed = stats.get('completed', 0)
        durations = stats.get('durations', [])
        info = users_info.get(uid, {})
        # 完成占比 = 完成数 / 被指派数
        completion_rate = round(completed / assigned * 100, 2) if assigned > 0 else 0
        # 平均处理时长（秒）：用收集到的耗时列表计算平均值
        avg_sec = round(sum(durations) / len(durations), 1) if durations else 0
        user_stats.append({
            'user_id': uid,
            'username': info.get('username', f'用户{uid}'),
            'display_name': info.get('display_name', f'用户{uid}'),
            'submitted_count': submitted,
            'assigned_count': assigned,
            'completed_count': completed,
            'completion_rate': completion_rate,
            'avg_duration_seconds': avg_sec,
            'processed_count': len(durations),
        })

    # 按提交数降序
    user_stats.sort(key=lambda x: x['submitted_count'], reverse=True)

    # 组装 AI Agent 统计数据
    agent_ids = list(agent_map.keys())
    agents_info = {}
    if agent_ids:
        agents = AiAgent.query.filter(AiAgent.id.in_(agent_ids)).all()
        for a in agents:
            agents_info[a.id] = {
                'name': a.name,
                'is_default': a.is_default,
            }

    ai_stats = []
    for aid, stats in agent_map.items():
        assigned = stats.get('assigned', 0)
        completed = stats.get('completed', 0)
        pending = stats.get('pending', 0)
        failed = stats.get('failed', 0)
        durations = stats.get('durations', [])
        info = agents_info.get(aid, {})
        # AI完成占比 = 完成数 / 指派数
        completion_rate = round(completed / assigned * 100, 2) if assigned > 0 else 0
        # AI平均处理时长（秒）
        avg_sec = round(sum(durations) / len(durations), 1) if durations else 0
        ai_stats.append({
            'agent_id': aid,
            'agent_name': info.get('name', f'Agent#{aid}'),
            'is_default': info.get('is_default', False),
            'assigned_count': assigned,
            'completed_count': completed,
            'pending_count': pending,
            'failed_count': failed,
            'completion_rate': completion_rate,
            'avg_duration_seconds': avg_sec,
            'processed_count': len(durations),
            'total_tokens': stats.get('total_tokens', 0),
            'prompt_tokens': stats.get('prompt_tokens', 0),
            'completion_tokens': stats.get('completion_tokens', 0),
            'cache_creation_tokens': stats.get('cache_creation_tokens', 0),
            'cache_read_tokens': stats.get('cache_read_tokens', 0),
            'headroom_original_tokens': stats.get('headroom_original_tokens', 0),
            'headroom_saved_tokens': stats.get('headroom_saved_tokens', 0),
            'avg_score': stats.get('avg_score', 0),
            'scored_count': stats.get('scored_count', 0),
        })

    # AI 按指派数降序
    ai_stats.sort(key=lambda x: x['assigned_count'], reverse=True)

    # 总览（含AI）
    total_submitted = sum(u['submitted_count'] for u in user_stats)
    total_assigned = sum(u['assigned_count'] for u in user_stats) + sum(a['assigned_count'] for a in ai_stats)
    total_completed = sum(u['completed_count'] for u in user_stats) + sum(a['completed_count'] for a in ai_stats)
    overall_completion_rate = round(total_completed / total_assigned * 100, 2) if total_assigned > 0 else 0
    # 全局平均处理时长（秒，含AI）
    all_durations = [u['avg_duration_seconds'] for u in user_stats if u['avg_duration_seconds'] > 0]
    all_durations.extend([a['avg_duration_seconds'] for a in ai_stats if a['avg_duration_seconds'] > 0])
    overall_avg_sec = round(sum(all_durations) / len(all_durations), 1) if all_durations else 0
    # AI 总览
    ai_total_assigned = sum(a['assigned_count'] for a in ai_stats)
    ai_total_completed = sum(a['completed_count'] for a in ai_stats)
    ai_total_pending = sum(a['pending_count'] for a in ai_stats)
    ai_total_failed = sum(a['failed_count'] for a in ai_stats)
    ai_completion_rate = round(ai_total_completed / ai_total_assigned * 100, 2) if ai_total_assigned > 0 else 0
    ai_durations = [a['avg_duration_seconds'] for a in ai_stats if a['avg_duration_seconds'] > 0]
    ai_avg_sec = round(sum(ai_durations) / len(ai_durations), 1) if ai_durations else 0
    # AI Token 总览
    ai_total_tokens = sum(a['total_tokens'] for a in ai_stats)
    ai_total_prompt_tokens = sum(a['prompt_tokens'] for a in ai_stats)
    ai_total_completion_tokens = sum(a['completion_tokens'] for a in ai_stats)
    ai_total_cache_creation_tokens = sum(a['cache_creation_tokens'] for a in ai_stats)
    ai_total_cache_read_tokens = sum(a['cache_read_tokens'] for a in ai_stats)
    ai_total_headroom_original_tokens = sum(a['headroom_original_tokens'] for a in ai_stats)
    ai_total_headroom_saved_tokens = sum(a['headroom_saved_tokens'] for a in ai_stats)

    # AI 综合平均分（所有有评分的工单的平均分）
    all_scored = [(a['avg_score'], a['scored_count']) for a in ai_stats if a['scored_count'] > 0]
    if all_scored:
        total_scored = sum(sc for _, sc in all_scored)
        ai_overall_avg_score = round(sum(s * sc for s, sc in all_scored) / total_scored, 1) if total_scored > 0 else 0
    else:
        ai_overall_avg_score = 0

    return jsonify({
        'success': True,
        'data': {
            'dimension': dimension,
            'date_field': date_field,
            'date_label': date_label,
            'start_date': request.args.get('start_date'),
            'end_date': request.args.get('end_date'),
            'periods': periods,
            'user_stats': user_stats,
            'ai_stats': ai_stats,
            'summary': {
                'total_submitted': total_submitted,
                'total_assigned': total_assigned,
                'total_completed': total_completed,
                'overall_completion_rate': overall_completion_rate,
                'overall_avg_duration_seconds': overall_avg_sec,
                'user_count': len(user_stats),
                'ai_total_assigned': ai_total_assigned,
                'ai_total_completed': ai_total_completed,
                'ai_total_pending': ai_total_pending,
                'ai_total_failed': ai_total_failed,
                'ai_completion_rate': ai_completion_rate,
                'ai_avg_duration_seconds': ai_avg_sec,
                'ai_agent_count': len(ai_stats),
                'ai_total_tokens': ai_total_tokens,
                'ai_total_prompt_tokens': ai_total_prompt_tokens,
                'ai_total_completion_tokens': ai_total_completion_tokens,
                'ai_total_cache_creation_tokens': ai_total_cache_creation_tokens,
                'ai_total_cache_read_tokens': ai_total_cache_read_tokens,
                'ai_total_headroom_original_tokens': ai_total_headroom_original_tokens,
                'ai_total_headroom_saved_tokens': ai_total_headroom_saved_tokens,
                'ai_overall_avg_score': ai_overall_avg_score,
            },
            'status_labels': STATUS_LABELS,
        }
    })


# ── 供AI工具调用的工单创建服务方法 ──────────────────────────

def create_ticket_from_ai(title, content, assignee_type='user', assignee_id=None,
                           assignee_agent_id=None, business_system_id=None,
                           created_by=None):
    """AI工具调用的工单创建方法（非路由，供ai_service调用）

    返回 ticket 对象或 None
    """
    if not title or not content:
        return None

    if business_system_id:
        try:
            business_system_id = int(business_system_id)
        except (TypeError, ValueError):
            business_system_id = None

    assignee_id_val = None
    assignee_agent_id_val = None

    if assignee_type == 'ai':
        if assignee_agent_id:
            try:
                assignee_agent_id_val = int(assignee_agent_id)
            except (TypeError, ValueError):
                assignee_agent_id_val = None

        # 权限校验：普通用户无切换Agent权限时，忽略指定的Agent，直接用默认
        # 普通用户有切换权限时，校验指定的Agent是否在授权范围内（不在则降级用默认）
        creator = User.query.get(created_by) if created_by else None
        if assignee_agent_id_val and creator and not creator.is_admin():
            if not creator.can_switch_agent():
                # 无切换权限：忽略指定，用默认Agent
                assignee_agent_id_val = None
            elif not creator.can_use_agent(assignee_agent_id_val):
                # 无权使用该Agent：降级用默认Agent
                assignee_agent_id_val = None

        if not assignee_agent_id_val:
            agent = AiAgent.query.filter_by(is_active=True, is_default=True).first()
            if not agent:
                agent = AiAgent.query.filter_by(is_active=True).first()
            if agent:
                assignee_agent_id_val = agent.id
    else:
        if assignee_id:
            try:
                assignee_id_val = int(assignee_id)
            except (TypeError, ValueError):
                assignee_id_val = None

    ticket = Ticket(
        ticket_no=_generate_ticket_no(),
        title=title.strip(),
        content=content.strip(),
        business_system_id=business_system_id,
        assignee_type=assignee_type,
        assignee_id=assignee_id_val,
        assignee_agent_id=assignee_agent_id_val,
        created_by=created_by,
        status=STATUS_SUBMITTED,
        submitted_at=datetime.utcnow(),
    )
    db.session.add(ticket)
    db.session.commit()

    # 如果指派给AI，自动触发AI处理
    if assignee_type == 'ai':
        _trigger_ai_processing(ticket)

    return ticket
