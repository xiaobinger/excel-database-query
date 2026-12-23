import json
import logging
import re
import requests
from datetime import datetime
from typing import Tuple, Optional

logger = logging.getLogger(__name__)


def _is_anthropic_api(api_base: str) -> bool:
    """判断是否为Anthropic API（原生或兼容代理）"""
    if not api_base:
        return False
    return 'anthropic' in api_base.lower()


def _apply_cache_control(messages: list, provider: str, api_base: str) -> list:
    """为消息添加缓存控制标记，使API端启用prompt caching

    - Anthropic: 在system消息和最后一条用户消息上添加 cache_control: {"type": "ephemeral"}
    - OpenAI/DeepSeek等: 自动缓存，无需额外标记
    """
    if not _is_anthropic_api(api_base) and provider not in ('anthropic', 'claude'):
        return messages

    result = []
    for i, msg in enumerate(messages):
        new_msg = dict(msg)
        # 为system消息添加缓存标记
        if msg.get('role') == 'system' and 'cache_control' not in new_msg:
            new_msg['cache_control'] = [{'type': 'ephemeral'}]
        result.append(new_msg)

    # 为最后一条用户消息添加缓存标记
    for i in range(len(result) - 1, -1, -1):
        if result[i].get('role') == 'user' and 'cache_control' not in result[i]:
            result[i]['cache_control'] = [{'type': 'ephemeral'}]
            break

    return result


def filter_tools(enabled_tools: list) -> list:
    """根据启用的工具名称列表过滤AI_TOOLS，返回过滤后的工具列表。
    enabled_tools为None时返回全部工具。"""
    if not enabled_tools:
        return AI_TOOLS
    enabled_set = set(enabled_tools)
    return [t for t in AI_TOOLS if t.get('function', {}).get('name') in enabled_set]


def get_effective_tools(agent) -> list:
    """获取 agent 的完整可用工具列表：内置工具（按 enabled_tools 过滤）+ 被授予的 MCP 工具。

    统一封装，供聊天（非流式/流式）与工单 AI 处理等链路使用。
    """
    from app.services.mcp_service import McpService
    return filter_tools(agent.get_enabled_tools() if agent else None) \
        + McpService.get_agent_mcp_tools(agent)


def post_chat_completions(url: str, headers: dict, payload: dict, timeout: int = 120, stream: bool = False):
    """发送chat/completions请求（统一入口）。

    自动处理部分推理模型不接受自定义temperature的400错误
    （如月之暗面kimi-k2.6仅允许temperature=1）：
    遇到"invalid temperature"类错误时去掉temperature参数重试一次。
    """
    resp = requests.post(url, headers=headers, json=payload, timeout=timeout, stream=stream)
    if resp.status_code == 400 and 'temperature' in (resp.text or ''):
        err_body = resp.text[:300]
        logger.warning(f'AI接口拒绝temperature参数({err_body})，移除后自动重试')
        retry_payload = {k: v for k, v in payload.items() if k != 'temperature'}
        resp.close()
        resp = requests.post(url, headers=headers, json=retry_payload, timeout=timeout, stream=stream)
    if resp.status_code >= 400:
        logger.error(f'AI请求失败: HTTP {resp.status_code}, model={payload.get("model")}, url={url}, 响应: {resp.text[:500]}')
    return resp


# ============ Tool Definitions ============
AI_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "list_export_options",
            "description": "列出所有可用的导出选项。导出选项是指从数据库导出数据到Excel的脚本，与查询任务和系统任务不同。仅在无法从用户表述确定具体导出选项时调用；如果已经能确定唯一导出选项，直接调用 request_export，不要先调用本工具让用户重复选择。",
            "parameters": {
                "type": "object",
                "properties": {
                    "keyword": {
                        "type": "string",
                        "description": "可选，按名称或描述筛选的关键词"
                    }
                },
                "required": []
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "parse_uploaded_file",
            "description": "解析/读取已上传的文件：表格类（xlsx/xlsm/xls/csv）返回工作表、列名、行数与数据预览；文本类（txt/md/json/xml/log/yaml/ini/sql/代码等）返回正文；PDF（需 pypdf）与 Word(docx) 提取文本；压缩包返回文件清单；图片返回基本信息。当用户上传了文件、提到附件，或需要查看文件内容时调用此工具。可传 file_path（推荐，来自上传接口返回值）或 filename（按上传文件名自动查找最新文件）；表格类可通过 sheet_name 指定工作表、columns 指定预览列、preview_rows 指定预览行数；如需某列的全部非空值（例如用于 IN 查询、核对清单），传 values_column 指定列名。",
            "parameters": {
                "type": "object",
                "properties": {
                    "file_path": {
                        "type": "string",
                        "description": "文件的服务器路径（优先使用，通常来自上传接口返回的 file_path）"
                    },
                    "filename": {
                        "type": "string",
                        "description": "已上传的文件名（用户原始文件名即可），未提供 file_path 时按此查找最新上传的文件"
                    },
                    "sheet_name": {
                        "type": "string",
                        "description": "可选，表格类文件要解析的工作表名称，默认第一个工作表"
                    },
                    "columns": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "可选，表格类文件只预览这些列（按列名），不传则预览前若干列"
                    },
                    "preview_rows": {
                        "type": "integer",
                        "description": "可选，表格类文件数据预览行数，默认5，最多20"
                    },
                    "values_column": {
                        "type": "string",
                        "description": "可选，表格类文件要提取「所有非空值」的列名（表头名，大小写不敏感，也支持列字母如 A）。需要拿到某列完整数据（如用于 IN 查询、去重核对）时传入"
                    },
                    "max_values": {
                        "type": "integer",
                        "description": "可选，values_column 最多返回多少个非空值，默认不限制（返回该列全部非空值）；传 0 也表示不限制"
                    },
                    "max_chars": {
                        "type": "integer",
                        "description": "可选，文本/PDF/Word 类文件最多返回的字符数，默认20000，最多100000"
                    },
                    "max_pages": {
                        "type": "integer",
                        "description": "可选，PDF 最多解析的页数，默认50，最多200"
                    }
                },
                "required": []
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "list_query_options",
            "description": "列出所有可用的查询选项。查询选项是指根据Excel文件中的数据（如主键列）去数据库查询匹配数据的脚本，需要上传Excel文件。与导出任务和系统任务不同。仅在无法从用户表述确定具体查询选项时调用；如果已经能确定唯一查询选项，直接调用 request_query，不要先调用本工具让用户重复选择。",
            "parameters": {
                "type": "object",
                "properties": {
                    "keyword": {
                        "type": "string",
                        "description": "可选，按名称或描述筛选的关键词"
                    }
                },
                "required": []
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "request_export",
            "description": "当用户明确要执行导出任务时调用此工具。需要指定导出选项名称和参数值。注意：1、必须从用户的自然语言描述中提取所有可能的参数值填入params对象；2、多参数处理：如果用户通过换行给出了多个值（如多个商户号、多个SN号），且参数支持列表(IN查询)，则将多个值用逗号分隔填入同一个参数；如果参数不支持列表，则需要多次调用本工具分别执行；3、未能提取的参数不要填入（系统会自动将其标记为'全部'不筛选）",
            "parameters": {
                "type": "object",
                "properties": {
                    "export_option_name": {
                        "type": "string",
                        "description": "要使用的导出选项名称"
                    },
                    "params": {
                        "type": "object",
                        "description": "参数键值对，键为参数名，值为用户提供的参数值。多值用逗号分隔，如 {\"merchant_no\": \"M001,M002,M003\"}",
                        "additionalProperties": {"type": "string"}
                    },
                    "output_format": {
                        "type": "string",
                        "enum": ["sheets", "zip"],
                        "description": "输出格式：sheets=多工作表，zip=多文件压缩"
                    },
                    "description": {
                        "type": "string",
                        "description": "用户原始需求的简要描述"
                    }
                },
                "required": ["export_option_name", "description"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "request_query",
            "description": "当用户明确要执行查询任务时调用此工具。需要指定查询选项名称；如果用户已上传Excel文件，请把上传接口返回的 file_path 一并传入，任务确定且文件可读时系统会直接执行，不再弹出确认卡片。",
            "parameters": {
                "type": "object",
                "properties": {
                    "query_option_name": {
                        "type": "string",
                        "description": "要使用的查询选项名称"
                    },
                    "description": {
                        "type": "string",
                        "description": "用户原始需求的简要描述"
                    },
                    "file_path": {
                        "type": "string",
                        "description": "可选，用户已上传Excel文件的服务器路径（来自上传接口/文件信息中的 file_path），用于直接执行查询"
                    }
                },
                "required": ["query_option_name", "description"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "list_system_tasks",
            "description": "列出所有可用的系统任务。系统任务是指后台运维类任务（如数据清理、缓存刷新、终端解绑等），与导出任务和查询任务完全不同。仅在无法从用户表述确定具体系统任务时调用；如果已经能确定唯一系统任务，直接调用 request_system_task，绝对不要先调用本工具让用户重复选择。返回结果中API类型任务可能包含response_mapping字段，表示响应字段的意义枚举映射。任务参数齐全时会自动执行并返回结果，只有缺少必填参数或需要在多个数据库中选择时才会请用户补充。",
            "parameters": {
                "type": "object",
                "properties": {
                    "keyword": {
                        "type": "string",
                        "description": "可选，按名称或描述筛选的关键词"
                    }
                },
                "required": []
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "request_system_task",
            "description": "当用户明确要执行系统任务（运维类任务）时调用此工具。系统任务与导出任务、查询任务完全不同，只有运维类操作才属于系统任务。需要指定系统任务名称和参数值。注意：1、必须从用户的自然语言描述中提取所有可能的参数值填入params对象；2、params的键名必须使用list_system_tasks返回的参数配置中的name字段值，不要自己编造参数名；3、只有当任务名称不确定或不知道参数名时才调用list_system_tasks；用户已明确任务名称时直接调用本工具，不要先列出任务让用户重复选择；4、如果任务关联了多个数据库连接，请从用户描述中提取数据库名称填入database_name；5、任务参数齐全时会直接执行，结果中包含完整的请求信息（request字段：方法/URL/请求头/请求参数/请求体）、完整响应body（response/response_raw字段）和mapping_summary（映射摘要）字段，请基于这些完整信息用自然语言告诉用户执行结果；6、多参数处理：如果用户通过换行给出了多个值（如多个SN号），且参数支持列表(IN查询)，则将多个值用逗号分隔填入同一个参数；如果参数不支持列表或用户要求分别执行，则需要多次调用本工具分别执行，系统会自动并行执行；7、对于type=enum的枚举参数（常用于环境切换），params中传入options里的label或value均可，若用户未明确指定环境，必须主动询问用户选择哪个环境后再调用。",
            "parameters": {
                "type": "object",
                "properties": {
                    "system_task_name": {
                        "type": "string",
                        "description": "要执行的系统任务名称"
                    },
                    "params": {
                        "type": "object",
                        "description": "参数键值对。键必须是系统任务参数配置中的name字段值（如device_sn、user_id等），值为用户提供的参数值。对于enum枚举类型参数（如环境），传入options中的label或value均可；若用户未指定枚举值，必须先询问用户。如果不知道参数名，请先调用list_system_tasks查看参数配置。",
                        "additionalProperties": {"type": "string"}
                    },
                    "database_name": {
                        "type": "string",
                        "description": "用户指定的数据库连接名称。如果任务关联了多个数据库且用户提到了数据库名称，填入此字段。"
                    },
                    "description": {
                        "type": "string",
                        "description": "用户原始需求的简要描述"
                    }
                },
                "required": ["system_task_name", "description"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "list_lookup_options",
            "description": "列出所有可用的信息查询选项。信息查询是指根据用户提供的参数值（如SN号、商户号、订单号等）快速查询数据库返回结果，结果直接在对话中展示，不需要上传Excel文件也不需要下载。与导出任务、查询任务和系统任务完全不同。仅在无法从用户表述确定具体信息查询时调用；如果已经能确定唯一信息查询，直接调用 request_lookup。重要：如果用户提供了具体的参数值，务必同时传入params参数，这样当匹配到唯一查询时系统可以自动执行查询，大幅加快响应速度。",
            "parameters": {
                "type": "object",
                "properties": {
                    "keyword": {
                        "type": "string",
                        "description": "可选，按名称或描述筛选的关键词"
                    },
                    "params": {
                        "type": "object",
                        "description": "参数键值对。如果用户提供了具体的参数值（如SN号、商户号等），务必在此传入，这样当匹配到唯一查询时系统可以自动执行查询。键名应使用可能的查询参数名（如device_sn、merchant_no等）。",
                        "additionalProperties": {"type": "string"}
                    },
                    "description": {
                        "type": "string",
                        "description": "用户原始需求的简要描述"
                    }
                },
                "required": []
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "request_lookup",
            "description": "当用户要执行信息查询时调用此工具。信息查询是根据参数值快速查询数据库返回结果。注意：1、必须从用户的自然语言描述中提取所有参数值填入params对象；2、params的键名必须使用list_lookup_options返回的参数配置中的name字段值；3、如果之前没有调用list_lookup_options，请先调用以获取正确的参数名；4、默认情况下直接用自然语言回答用户的问题即可，只有当用户明确要求查看所有字段、详细信息、完整结果或卡片展示时，才将show_all_fields设为true；5、当用户的查询涉及多个不同维度的信息时，应在同一次回复中同时调用多个request_lookup工具分别查询，系统会归总所有结果后统一回答用户。",
            "parameters": {
                "type": "object",
                "properties": {
                    "lookup_name": {
                        "type": "string",
                        "description": "要使用的信息查询选项名称"
                    },
                    "params": {
                        "type": "object",
                        "description": "参数键值对。键必须是查询选项参数配置中的name字段值（如device_sn、merchant_no等），值为用户提供的参数值。",
                        "additionalProperties": {"type": "string"}
                    },
                    "description": {
                        "type": "string",
                        "description": "用户原始需求的简要描述"
                    },
                    "show_all_fields": {
                        "type": "boolean",
                        "description": "是否以卡片形式展示所有字段的查询结果。只有当用户明确要求查看所有字段、详细信息、完整结果或卡片展示时才设为true，默认为false。"
                    }
                },
                "required": ["lookup_name", "description"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "fetch_url",
            "description": "调用外部URL获取数据。支持GET和POST请求，可自定义请求头和请求体。适用于调用第三方API获取实时数据（如天气、新闻、彩票开奖、汇率等）。返回HTTP状态码和响应内容（JSON格式或纯文本）。",
            "parameters": {
                "type": "object",
                "properties": {
                    "url": {
                        "type": "string",
                        "description": "要请求的完整URL地址"
                    },
                    "method": {
                        "type": "string",
                        "enum": ["GET", "POST"],
                        "description": "HTTP请求方法，默认GET"
                    },
                    "headers": {
                        "type": "object",
                        "description": "自定义请求头，键值对形式",
                        "additionalProperties": {"type": "string"}
                    },
                    "body": {
                        "type": "object",
                        "description": "POST请求的请求体（JSON格式）",
                        "additionalProperties": {}
                    },
                    "timeout": {
                        "type": "integer",
                        "description": "请求超时时间（秒），默认15秒"
                    }
                },
                "required": ["url"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "request_profit_share",
            "description": "当用户明确要计算代理商分润、导出分润明细、生成分润报表时调用此工具。需要一级代理商编号和交易时间范围。系统会逐笔订单计算各级代理分润并导出 Excel（含代理分润明细和订单明细）。",
            "parameters": {
                "type": "object",
                "properties": {
                    "org_no": {
                        "type": "string",
                        "description": "一级代理商编号，如 AG10000557"
                    },
                    "start_time": {
                        "type": "string",
                        "description": "交易开始时间，格式 YYYY-MM-DD HH:MM:SS。如用户说'2025年7月'则填 '2025-07-01 00:00:00'"
                    },
                    "end_time": {
                        "type": "string",
                        "description": "交易结束时间，格式 YYYY-MM-DD HH:MM:SS。如用户说'2025年7月'则填 '2025-07-31 23:59:59'"
                    },
                    "database_name": {
                        "type": "string",
                        "description": "可选，数据库连接名称关键词，默认使用'融聚商户通(海科)'"
                    },
                    "description": {
                        "type": "string",
                        "description": "用户原始需求简要描述，用于确认卡片展示"
                    }
                },
                "required": ["org_no", "start_time", "end_time", "description"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "create_ticket",
            "description": "当用户希望创建工单、提交工单、报修、反馈问题时调用此工具。也可在AI无法完成用户任务时，征得用户同意后将任务转化为工单。需要提取工单标题、内容和指派信息。重要：指派对象必须由用户明确指定，绝不能默认指派给AI。只有当用户明确说出'指派给AI'、'让AI处理'等表述时才填assignee_type=ai；当用户给出具体人名时填assignee_type=user并填assignee_name。如果用户没有明确说明指派给谁，请不要填写assignee_type字段，系统会返回询问提示，你再向用户询问。同样，涉及的业务系统也必须由用户明确指出，如果用户未说明涉及的系统，请不要填写business_system_name字段，系统会返回询问提示，你再向用户询问。",
            "parameters": {
                "type": "object",
                "properties": {
                    "title": {
                        "type": "string",
                        "description": "工单标题，简明扼要概括问题（不超过50字）"
                    },
                    "content": {
                        "type": "string",
                        "description": "工单内容，详细描述问题或需求，支持Markdown格式"
                    },
                    "assignee_type": {
                        "type": "string",
                        "enum": ["user", "ai"],
                        "description": "指派类型，必须由用户明确指示：user=指派给具体用户，ai=指派给AI自动处理。用户未明确指派对象时不要填写此字段"
                    },
                    "assignee_name": {
                        "type": "string",
                        "description": "指派人的用户名或显示名（assignee_type=user时必填），如'admin'或'张三'。不确定时可留空并在回复中询问用户"
                    },
                    "business_system_name": {
                        "type": "string",
                        "description": "涉及的业务系统名称关键词，必须由用户明确指出。如用户说'海科系统'则填'海科'。用户未说明涉及的系统时不要填写此字段"
                    },
                    "description": {
                        "type": "string",
                        "description": "用户原始需求简要描述，用于工单记录"
                    }
                },
                "required": ["title", "content", "description"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "list_pay_channels",
            "description": "列出所有可用的代付提现渠道及其配置信息（渠道名称、支持的接口类型、环境等）。当用户提到代付、提现、代付提现、批量打款等需求时，先调用此工具了解可用渠道，再引导用户选择具体参数。",
            "parameters": {
                "type": "object",
                "properties": {},
                "required": []
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "request_pay_withdraw",
            "description": "当用户明确要执行代付提现时调用此工具。需要指定渠道、接口类型、环境、Excel文件路径和工作表索引。重要：执行前必须与用户确认所有参数（渠道、接口类型、环境、文件、工作表），用户未提供的参数必须主动询问，绝不能自行假设。Excel文件路径通常来自用户之前上传的文件（parse_uploaded_file工具返回的file_path）。",
            "parameters": {
                "type": "object",
                "properties": {
                    "channel": {
                        "type": "string",
                        "description": "代付渠道标识，如 helipay(合利宝)、dianyin(电银)、lepass(乐商通PLUS)、kls(快乐刷)"
                    },
                    "interface_type": {
                        "type": "string",
                        "description": "接口类型，如 代付、查询。必须从 list_pay_channels 返回的该渠道 interface_types 中选择"
                    },
                    "environment": {
                        "type": "string",
                        "enum": ["test", "pro"],
                        "description": "执行环境：test=测试环境，pro=生产环境。生产环境需用户明确确认"
                    },
                    "file_path": {
                        "type": "string",
                        "description": "Excel文件的服务器路径（来自 parse_uploaded_file 返回的 file_path 字段）"
                    },
                    "sheet_index": {
                        "type": "integer",
                        "description": "要执行的工作表索引（从0开始），默认0。必须从 parse_uploaded_file 返回的 sheets 列表中让用户选择"
                    },
                    "real_time": {
                        "type": "string",
                        "description": "实时代付（仅快乐刷渠道需要），是/否"
                    },
                    "execute_type": {
                        "type": "string",
                        "description": "跑批步骤（仅快乐刷渠道且非实时代付时需要），如 创建代付、查询代付"
                    },
                    "description": {
                        "type": "string",
                        "description": "用户原始需求简要描述"
                    }
                },
                "required": ["channel", "interface_type", "environment", "file_path", "description"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "save_skill",
            "description": "当用户要求提炼SKILLS、记住某规则、保存某知识、记住某偏好时调用此工具。将用户的要求保存为可复用的技能/规则，下次对话时会自动注入上下文。重要：1、必须从用户描述中提取技能名称、分类、内容；2、如果用户说的是规则/偏好，category填'规则'；3、content应包含完整的规则/知识内容，不要遗漏关键信息；4、技能保存到当前Agent作用域（无Agent时为通用技能），同一作用域内同名技能会自动更新而非重复创建",
            "parameters": {
                "type": "object",
                "properties": {
                    "name": {
                        "type": "string",
                        "description": "技能/规则名称，简明扼要，如'导出日期格式规范'、'商户查询注意事项'"
                    },
                    "category": {
                        "type": "string",
                        "description": "分类，如'规则'、'偏好'、'知识'、'查询'、'导出'"
                    },
                    "description": {
                        "type": "string",
                        "description": "技能/规则的简要描述，一句话概括"
                    },
                    "content": {
                        "type": "string",
                        "description": "完整的技能/规则内容，保留所有关键细节"
                    }
                },
                "required": ["name", "description", "content"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "send_email",
            "description": "发送邮件通知。当用户要求发送邮件、邮件通知、发送报告、发送结果时调用此工具。支持纯文本邮件和HTML格式邮件，可附加文件附件。重要：1、必须提供收件人邮箱；2、主题和正文至少填一项；3、如需附件，附件路径必须来自之前导出/查询任务的输出文件（仅支持输出目录内的文件）",
            "parameters": {
                "type": "object",
                "properties": {
                    "to_emails": {
                        "type": "string",
                        "description": "收件人邮箱，多个用逗号分隔，如 'a@test.com,b@test.com'"
                    },
                    "subject": {
                        "type": "string",
                        "description": "邮件主题"
                    },
                    "body": {
                        "type": "string",
                        "description": "邮件正文，支持HTML格式"
                    },
                    "content_type": {
                        "type": "string",
                        "enum": ["text", "html"],
                        "description": "正文类型：text=纯文本，html=HTML格式，默认text"
                    },
                    "attachment_path": {
                        "type": "string",
                        "description": "附件文件路径（来自导出任务的输出文件）"
                    },
                    "attachment_name": {
                        "type": "string",
                        "description": "附件显示名称，不填则使用文件名"
                    }
                },
                "required": ["to_emails", "subject", "body"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "create_file",
            "description": "把内容生成为真实文件并返回下载链接。当用户要求生成、创建、导出、保存、下载文件，或要求把结果整理成文档/表格时调用。支持 xlsx、csv、docx、pdf、md、txt、json、html、xml、yaml、sql 以及常见代码文件。内容较多时也必须调用本工具生成文件，不要只在回复里贴出内容，更不要声称无法生成文件。",
            "parameters": {
                "type": "object",
                "properties": {
                    "filename": {
                        "type": "string",
                        "description": "目标文件名（含扩展名），如 '商户对账明细.xlsx'、'月度报告.docx'，扩展名决定文件格式"
                    },
                    "content": {
                        "type": "string",
                        "description": "文件正文。文本类格式直接写入；csv 第一行为表头；json 必须是合法 JSON；docx/pdf 支持 Markdown 风格的 #/##/### 标题、- 列表和普通段落；xlsx 未提供 sheets 时按 CSV/TSV 解析本字段"
                    },
                    "format": {
                        "type": "string",
                        "description": "可选，显式指定格式（filename 缺少扩展名时使用），如 xlsx、csv、docx、pdf、md、txt、json、html"
                    },
                    "title": {
                        "type": "string",
                        "description": "可选，docx/pdf 文档标题"
                    },
                    "sheets": {
                        "type": "array",
                        "description": "可选，仅 xlsx 使用：工作表列表。每项包含 name（工作表名）、headers（表头数组）、rows（二维数据数组）",
                        "items": {
                            "type": "object",
                            "properties": {
                                "name": {"type": "string", "description": "工作表名称"},
                                "headers": {"type": "array", "description": "表头数组"},
                                "rows": {
                                    "type": "array",
                                    "description": "数据行，每行是一个与表头对应的数组",
                                    "items": {"type": "array"}
                                }
                            },
                            "required": ["headers", "rows"]
                        }
                    }
                },
                "required": ["filename"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "generate_image",
            "description": "调用系统已配置的图片生成模型生成图片并保存为可下载文件。当用户要求画图、生成图片、制作插画/海报/配图时调用。若系统未配置可用的图片生成模型，工具会返回错误，此时应如实告知用户，不要伪造图片或声称已生成。",
            "parameters": {
                "type": "object",
                "properties": {
                    "prompt": {
                        "type": "string",
                        "description": "图片描述提示词，尽量具体：主体、场景、风格、构图、色彩、画面文字等"
                    },
                    "size": {
                        "type": "string",
                        "description": "可选，图片尺寸，如 1024x1024、1792x1024、1024x1792；不填由模型决定"
                    },
                    "model": {
                        "type": "string",
                        "description": "可选，指定图片模型名称（需已在 AI 配置中存在该模型）"
                    },
                    "filename": {
                        "type": "string",
                        "description": "可选，保存的文件名（含扩展名），如 '产品海报.png'"
                    }
                },
                "required": ["prompt"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "list_workflow_resources",
            "description": "列出混合工作流可用的节点类型、配置字段说明，以及可引用的查询脚本、导出脚本、信息查询脚本、数据库连接、系统任务、审批人清单。在创建/修改工作流之前调用，用于拿到真实的 script_ids、system_task_id、database_id、审批人 user_id。",
            "parameters": {
                "type": "object",
                "properties": {
                    "keyword": {
                        "type": "string",
                        "description": "可选，按名称筛选脚本/系统任务的关键词"
                    }
                },
                "required": []
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "create_workflow",
            "description": "根据用户描述直接生成并保存一个混合工作流（画布可编辑、可一键运行）。需要提供节点与连线：节点类型见 list_workflow_resources 返回的 node_types。规则：1、必须有且只有一个 start 节点；2、查询节点 query 需要 script_ids + input_file；3、审批节点 approval 用 mode=manual 配 approvers（用户ID）或 mode=ai 配 ai_instruction；4、条件节点 condition 的出边 branch 用 true/false，审批节点出边 branch 用 approved/rejected；5、节点之间用 {{节点ID.字段}} 或 {{inputs.参数名}} 传递数据；6、业务任务节点可用 config.loop 配置自循环（enabled/max_times/exit_condition/interval）。未提供 id/坐标时会自动生成并排版。",
            "parameters": {
                "type": "object",
                "properties": {
                    "name": {
                        "type": "string",
                        "description": "工作流名称"
                    },
                    "description": {
                        "type": "string",
                        "description": "工作流用途说明"
                    },
                    "variables": {
                        "type": "array",
                        "description": "可选，运行时可填写的变量定义",
                        "items": {
                            "type": "object",
                            "properties": {
                                "name": {"type": "string", "description": "变量名"},
                                "label": {"type": "string", "description": "中文显示名称，用于AI向用户询问参数"},
                                "default": {"description": "默认值"},
                                "required": {"type": "boolean", "description": "是否必填：必填变量在 AI 触发执行时会先向用户确认"}
                            },
                            "required": ["name"]
                        }
                    },
                    "nodes": {
                        "type": "array",
                        "description": "节点列表",
                        "items": {
                            "type": "object",
                            "properties": {
                                "id": {"type": "string", "description": "节点ID（唯一，可省略，自动生成），后续用 {{id.字段}} 引用其输出"},
                                "type": {"type": "string", "description": "节点类型：start/query/export/system_task/script/lookup/ai/approval/condition/delay/end（邮件通知、查询日志、生成文件统一用 ai 节点，通过 capability 指定）"},
                                "name": {"type": "string", "description": "节点显示名称"},
                                "x": {"type": "number", "description": "可选，画布横坐标"},
                                "y": {"type": "number", "description": "可选，画布纵坐标"},
                                "config": {"type": "object", "description": "节点配置，字段见 list_workflow_resources 返回的 node_config_help"},
                                "output_key": {"type": "string", "description": "可选，输出写入上下文的键名，默认用节点ID"}
                            },
                            "required": ["type"]
                        }
                    },
                    "edges": {
                        "type": "array",
                        "description": "连线列表，方向从 source 指向 target",
                        "items": {
                            "type": "object",
                            "properties": {
                                "source": {"type": "string", "description": "起点节点ID"},
                                "target": {"type": "string", "description": "终点节点ID"},
                                "branch": {"type": "string", "description": "可选，分支标记：true/false/approved/rejected/success/fail/default"}
                            },
                            "required": ["source", "target"]
                        }
                    }
                },
                "required": ["name", "nodes"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "list_workflows",
            "description": "列出可执行的混合工作流，包含名称、用途以及运行变量（变量名、中文标签、是否必填、是否有默认值）。当用户提到「执行/跑一下某个流程、工作流」时，先调用本工具确认流程与需要用户提供的参数。",
            "parameters": {
                "type": "object",
                "properties": {
                    "keyword": {
                        "type": "string",
                        "description": "可选，按工作流名称或用途关键词筛选"
                    }
                },
                "required": []
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "run_workflow",
            "description": "触发执行一个混合工作流。调用前先从用户指令中解析运行参数：params 的键可用变量名或中文标签。若缺少必填变量，本工具会返回 missing_params 和提示，此时必须向用户询问这些参数（说明用途），用户回复后再调用一次；不要编造参数，也不要用空白值占位。",
            "parameters": {
                "type": "object",
                "properties": {
                    "workflow_name": {
                        "type": "string",
                        "description": "要执行的工作流名称，支持模糊匹配"
                    },
                    "params": {
                        "type": "object",
                        "description": "运行变量键值对，如 {\"deviceSn\": \"0000730222525C001599\"}；键可用变量名或中文标签"
                    },
                    "description": {
                        "type": "string",
                        "description": "可选，本次执行说明"
                    }
                },
                "required": ["workflow_name"]
            }
        }
    }
]


def _workflow_var_required(var: dict) -> bool:
    """流程变量是否必填：显式 required 优先，未声明时无默认值即视为必填"""
    if isinstance(var.get('required'), bool):
        return var['required']
    return var.get('default') in (None, '')


def _norm_key(value) -> str:
    return str(value or '').strip().lower().replace('_', '').replace('-', '').replace(' ', '')


def _match_workflow_var(key, variables):
    """把 AI 传入的参数键（变量名/中文标签）匹配到流程变量名"""
    raw = str(key or '').strip()
    if not raw:
        return None
    k = _norm_key(raw)
    for v in variables:
        if raw == v['name']:
            return v['name']
    for v in variables:
        if k == _norm_key(v['name']) or k == _norm_key(v.get('label')):
            return v['name']
    for v in variables:
        name, label = _norm_key(v['name']), _norm_key(v.get('label'))
        if (name and (k in name or name in k)) or (label and (k in label or label in k)):
            return v['name']
    return None


class AiService:

    # CJK字符（含中文、全角符号等）正则，用于粗略token估算
    _CJK_RE = re.compile(r'[\u3000-\u9fff\uf900-\ufaff\uff00-\uffef]')

    @staticmethod
    def estimate_tokens(text: str) -> int:
        """粗略估算文本token数：CJK字符约1字符=1 token，其他约4字符=1 token"""
        if not text:
            return 0
        cjk = len(AiService._CJK_RE.findall(text))
        other = len(text) - cjk
        return cjk + other // 4

    @staticmethod
    def truncate_history_by_tokens(history: list, system_prompt: str, context_window: int,
                                   reserve_tokens: int) -> tuple:
        """按上下文窗口大小截断历史消息，从最新往前保留，直到token预算耗尽

        history: 正序消息对象列表（需有 content 属性）
        system_prompt: 系统提示词（其token从窗口预算中扣除）
        context_window: 模型上下文窗口大小(tokens)
        reserve_tokens: 为模型输出预留的token数（max_tokens）
        返回: (截断后的消息列表, 实际使用的token数)
        """
        if not history:
            return [], 0
        window = int(context_window or 128000)
        reserve = int(reserve_tokens or 4096)
        # 预留10%余量（工具定义、消息格式开销等）
        budget = max(int((window - reserve) * 0.9), 2000) - AiService.estimate_tokens(system_prompt or '')

        kept = []
        used = 0
        for msg in reversed(history):
            content = getattr(msg, 'content', '') or ''
            t = AiService.estimate_tokens(content)
            if used + t > budget and kept:
                break
            kept.append(msg)
            used += t
        kept.reverse()
        return kept, used

    @staticmethod
    def test_connection(config) -> dict:
        """测试AI配置连接"""
        api_key = config.get_api_key()
        if not api_key:
            raise ValueError('API密钥未配置')

        api_base = config.api_base or 'https://api.openai.com/v1'
        url = f"{api_base.rstrip('/')}/chat/completions"

        headers = {
            'Authorization': f'Bearer {api_key}',
            'Content-Type': 'application/json',
        }

        payload = {
            'model': config.model_name or 'gpt-3.5-turbo',
            'messages': [{'role': 'user', 'content': 'Hello, test connection.'}],
            'max_tokens': 10,
        }

        response = post_chat_completions(url, headers, payload, timeout=30)
        response.raise_for_status()
        result = response.json()

        return {
            'model': result.get('model', ''),
            'usage': result.get('usage', {}),
        }

    @staticmethod
    def get_balance(config) -> dict:
        """查询AI配置余额/余量
        
        支持的余额查询:
        - DeepSeek: GET {base}/user/balance
        - OpenRouter: GET https://openrouter.ai/api/v1/credits
        - 其他提供商: 返回 unsupported 标记
        
        参数:
            config: AiConfig 实例
            
        返回:
            dict: {
                'supported': bool,
                'data': dict | None,  # 余额数据
                'message': str        # 错误/状态信息
            }
        """
        api_key = config.get_api_key()
        if not api_key:
            return {'supported': True, 'data': None, 'message': 'API密钥未配置'}

        api_base = (config.api_base or '').rstrip('/')
        headers = {'Authorization': f'Bearer {api_key}', 'Accept': 'application/json'}

        try:
            # DeepSeek
            if 'deepseek.com' in api_base:
                balance_url = f"{api_base}/user/balance"
                resp = requests.get(balance_url, headers=headers, timeout=15)
                resp.raise_for_status()
                result = resp.json()
                # 格式化显示余额
                balance_infos = result.get('balance_infos', [])
                formatted = []
                for info in balance_infos:
                    currency = info.get('currency', 'USD')
                    total = info.get('total_balance', '0')
                    granted = info.get('granted_balance', '0')
                    topped = info.get('topped_up_balance', '0')
                    formatted.append(f"{currency}: 总额 {total} (充值 {topped} + 赠送 {granted})")
                return {
                    'supported': True,
                    'data': result,
                    'message': ' | '.join(formatted) if formatted else '余额数据为空',
                    'is_available': result.get('is_available', False),
                }

            # OpenRouter
            elif 'openrouter.ai' in api_base:
                credits_url = 'https://openrouter.ai/api/v1/credits'
                resp = requests.get(credits_url, headers=headers, timeout=15)
                resp.raise_for_status()
                result = resp.json()
                credits = result.get('data', [])
                if isinstance(credits, list) and len(credits) > 0:
                    total = sum(c.get('total', 0) for c in credits)
                    return {
                        'supported': True,
                        'data': result,
                        'message': f'OpenRouter 余额: ${total:.4f}',
                        'is_available': True,
                    }
                return {'supported': True, 'data': result, 'message': '暂无可用积分', 'is_available': False}

            # 其他：尝试通用 OpenAI 兼容的余额端点
            else:
                # OpenAI 官方余额端点 (v1)
                openai_url = f"{api_base}/dashboard/billing/credit_grants"
                try:
                    resp = requests.get(openai_url, headers=headers, timeout=10)
                    if resp.status_code == 200:
                        result = resp.json()
                        # 计算总可用余额
                        grants = result.get('data', [])
                        total_available = sum(
                            (g.get('amount', 0) - g.get('used', 0))
                            for g in grants if isinstance(g, dict)
                        )
                        return {
                            'supported': True,
                            'data': result,
                            'message': f'OpenAI 余额: 总额 ${total_available:.4f}' if total_available != 0 else '余额数据已加载',
                            'is_available': total_available > 0,
                        }
                except Exception:
                    pass
                # fallback: 不支持
                return {'supported': False, 'data': None, 'message': '该提供商暂不支持余额查询'}

        except requests.exceptions.Timeout:
            return {'supported': True, 'data': None, 'message': '请求超时，请重试', 'is_available': None}
        except requests.exceptions.RequestException as e:
            return {'supported': True, 'data': None, 'message': f'请求失败: {str(e)}', 'is_available': None}
        except Exception as e:
            return {'supported': True, 'data': None, 'message': f'查询异常: {str(e)}', 'is_available': None}

    # ── 大小模型协作模式 ──────────────────────────────────────

    # 小模型名称关键词（模型名命中即视为小模型，用于留空时的自动分类）
    SMALL_MODEL_PATTERN = re.compile(r'mini|flash|lite|small|turbo|haiku|nano|instant|air', re.IGNORECASE)

    # 明确的任务/工具意图关键词（命中即视为复杂请求，跳过分类调用）
    COMPLEX_INTENT_PATTERN = re.compile(
        r'导出|查询|查一下|工单|任务|分润|解绑|绑定|激活|订单|商户|代理|报表|统计|分析|计算|对比|批量|出款|退款|上传|excel|lookup|export|task|脚本|清理|缓存')

    @staticmethod
    def get_collaboration_configs(strategy, candidate_configs=None):
        """解析策略的大小模型协作配置，返回 (large_configs, small_configs)。

        - 自定义列表优先（large_model_ids / small_model_ids）
        - 均留空时自动分类：模型名匹配小模型关键词 → 小模型；其余 → 大模型。
          若无任何小模型，取 context_window 最小的大模型作为小模型兜底。
        """
        from app.models.ai_config import AiConfig

        if not strategy or not strategy.collaboration_enabled:
            return [], []

        def _load(ids):
            configs = []
            for mid in ids:
                cfg = AiConfig.query.get(mid)
                if cfg and cfg.is_active:
                    configs.append(cfg)
            return configs

        large_custom = strategy.get_large_model_ids()
        small_custom = strategy.get_small_model_ids()
        if large_custom or small_custom:
            return _load(large_custom), _load(small_custom)

        # 自动分类：基于候选模型（优先用策略模型列表，否则全部启用模型）
        if candidate_configs is None:
            candidate_configs = AiService._configs_from_strategy(strategy)
        if not candidate_configs:
            return [], []

        small, large = [], []
        for cfg in candidate_configs:
            if AiService.SMALL_MODEL_PATTERN.search(cfg.model_name or ''):
                small.append(cfg)
            else:
                large.append(cfg)
        # 未匹配到小模型：从大模型中取 context_window 最小的兜底为小模型
        if small or len(large) <= 1:
            return large, small
        fallback_small = min(large, key=lambda c: (c.context_window or 128000))
        large = [c for c in large if c.id != fallback_small.id]
        small = [fallback_small]
        return large, small

    @staticmethod
    def _as_config_like(cfg):
        """将 AiConfig 对象或快照 dict 统一为 chat() 可用的 config-like 对象（供流式生成器内使用）"""
        if isinstance(cfg, dict):
            from types import SimpleNamespace
            snap = dict(cfg)
            snap.setdefault('enable_headroom', False)
            return SimpleNamespace(
                get_api_key=lambda: cfg.get('api_key'),
                api_base=cfg.get('api_base'),
                provider=cfg.get('provider'),
                model_name=cfg.get('model_name'),
                max_tokens=cfg.get('max_tokens'),
                temperature=cfg.get('temperature'),
                enable_headroom=cfg.get('enable_headroom'),
                name=cfg.get('name'),
            )
        return cfg

    @staticmethod
    def classify_request_complexity(user_content: str, small_configs: list, has_file: bool = False) -> str:
        """判断请求复杂程度: 'simple' | 'complex'。
        simple → 小模型一步搞定；complex → 大模型推理 + 小模型整理输出。
        规则短路（长消息/任务关键词→复杂，短问候→简单），中间地带由小模型轻量分类。
        """
        content = (user_content or '').strip()
        if not content:
            return 'simple'
        if has_file:
            return 'complex'
        # 明确复杂：长消息或命中任务意图关键词
        if len(content) > 150 or AiService.COMPLEX_INTENT_PATTERN.search(content):
            return 'complex'
        # 明确简单：很短且不含长数字编号（SN/单号等通常需要查询）
        if len(content) <= 20 and not re.search(r'\d{3,}', content):
            return 'simple'
        # 中间地带：小模型轻量分类（一次快速调用），失败默认复杂
        if not small_configs:
            return 'complex'
        prompt = ('判断用户消息属于"simple"还是"complex"。simple=日常问候、闲聊、简单事实问答，无需查询数据或执行任务；'
                  'complex=需要查询数据、执行操作、多步推理或分析计算。只输出 simple 或 complex，不要输出其他内容。')
        for cfg in small_configs:
            try:
                cfg_like = AiService._as_config_like(cfg)
                result = AiService.chat(cfg_like, [
                    {'role': 'system', 'content': prompt},
                    {'role': 'user', 'content': content[:500]},
                ])
                answer = (result[0] or '').strip().lower()
                if 'simple' in answer:
                    return 'simple'
                if 'complex' in answer:
                    return 'complex'
            except Exception as e:
                logger.warning(f'小模型复杂度分类调用失败失败: {e}')
                continue
        return 'complex'

    @staticmethod
    def organize_output(small_configs: list, user_content: str, large_content: str, tool_summary: str = '') -> Optional[dict]:
        """小模型整理大模型的分析结果，生成最终用户回复。
        small_configs 支持 AiConfig 对象或流式快照 dict。
        返回 {'content', 'tokens', 'model'}，全部失败返回 None（调用方回退大模型原文）。
        """
        if not small_configs or not (large_content or '').strip():
            return None
        system_prompt = (
            '你是一名回复整理助手。一个强大的分析模型已经完成了对用户问题的推理分析，'
            '你需要把它的分析结果整理成清晰、简洁、结构良好的最终回复，直接面向用户呈现。要求：\n'
            '1. 完整保留所有关键信息、数据和结论，不得编造或遗漏；\n'
            '2. 语气自然友好，适当使用Markdown格式（列表/加粗等）提升可读性；\n'
            '3. 去掉冗余的铺垫和重复内容，让重点突出；\n'
            '4. 不要提及"大模型""分析模型""整理"等内部处理过程，就像你直接回答用户一样。'
        )
        user_prompt = f'【用户问题】\n{user_content[:2000]}\n\n【分析结果】\n{large_content}'
        if tool_summary:
            user_prompt += f'\n\n【工具执行摘要】\n{tool_summary[:2000]}'
        for cfg in small_configs:
            try:
                cfg_like = AiService._as_config_like(cfg)
                result = AiService.chat(cfg_like, [
                    {'role': 'system', 'content': system_prompt},
                    {'role': 'user', 'content': user_prompt},
                ])
                content = (result[0] or '').strip()
                if content:
                    return {'content': content, 'tokens': result[1],
                            'model': cfg_like.model_name or cfg_like.name or ''}
            except Exception as e:
                logger.warning(f'小模型整理输出失败: {e}')
                continue
        return None

    @staticmethod
    def _find_strategy_for_scope(scope: str = None):
        """根据 scope 匹配最优策略。
        优先匹配 scope 明确包含当前场景的策略；无匹配时回退到 scope 为空的通用策略。
        多条匹配时取 sort_order 最大的。
        """
        from app.models.ai_strategy import AiStrategy

        all_active = AiStrategy.query.filter_by(is_active=True).order_by(
            AiStrategy.sort_order.desc()
        ).all()

        if not all_active:
            return None

        if not scope:
            return all_active[0]

        scope_match = None
        fallback = None
        for s in all_active:
            s_scope = s.get_scope()
            if not s_scope:
                if fallback is None:
                    fallback = s
            elif scope in s_scope:
                if scope_match is None:
                    scope_match = s

        return scope_match or fallback or all_active[0]

    @staticmethod
    def _configs_from_strategy(strategy) -> list:
        """根据单个策略返回有序模型列表。model_ids 为空时使用所有启用模型。"""
        from app.models.ai_config import AiConfig
        from app import db

        model_ids = strategy.get_model_ids()
        free_only = strategy.route_to_free_only

        if not model_ids:
            query = AiConfig.query.filter_by(is_active=True)
            if free_only:
                query = query.filter_by(is_free=True)
            return query.all()

        configs = []
        for mid in model_ids:
            cfg = AiConfig.query.get(mid)
            if cfg and cfg.is_active:
                if free_only and not cfg.is_free:
                    continue
                configs.append(cfg)

        if not configs and free_only:
            configs = [c for c in AiConfig.query.filter_by(is_active=True, is_free=True).all()]

        if strategy.strategy_type == 'round_robin':
            idx = strategy.get_next_round_robin_index(len(configs))
            configs = configs[idx:] + configs[:idx]
            db.session.commit()
        elif strategy.strategy_type == 'token_balanced':
            usage = strategy.get_token_usage()
            configs.sort(key=lambda c: usage.get(str(c.id), 0))

        return configs

    @staticmethod
    def get_ordered_configs(scope: str = None) -> list:
        """根据策略返回有序的模型配置列表，支持故障转移。
        scope: 调用场景标识（system_chat/open_api/ticket），用于匹配策略作用域。
        """
        from app.models.ai_config import AiConfig

        def _fallback_configs():
            config = AiConfig.query.filter_by(is_default=True, is_active=True).first()
            if not config:
                config = AiConfig.query.filter_by(is_active=True).first()
            return [config] if config else []

        strategy = AiService._find_strategy_for_scope(scope)
        if not strategy:
            return _fallback_configs()

        configs = AiService._configs_from_strategy(strategy)
        return configs if configs else _fallback_configs()

    @staticmethod
    def chat_with_failover(messages: list, use_tools: bool = False, override_configs: list = None, tools: list = None, scope: str = None) -> Tuple:
        """支持故障转移的AI调用，自动尝试多个模型。如果提供 override_configs 则使用指定模型。
        tools: 可选，指定工具列表（用于Agent工具过滤），为None时使用默认AI_TOOLS。"""
        from app import db

        if override_configs:
            configs = override_configs
        else:
            configs = AiService.get_ordered_configs(scope=scope)
        if not configs:
            raise ValueError('没有可用的AI模型配置')

        strategy = AiService._find_strategy_for_scope(scope)
        failover = strategy.failover_enabled if strategy else True
        max_retries = strategy.failover_max_retries if strategy else 3
        timeout = strategy.failover_timeout if strategy else 120

        last_error = None
        for i, config in enumerate(configs):
            if not failover and i > 0:
                break
            try:
                logger.info(f"尝试使用模型: {config.name} ({config.model_name})")
                if use_tools:
                    result = AiService.chat_with_tools(config, messages, tools=tools)
                    # 记录token消耗
                    if strategy and result.get('tokens'):
                        strategy.record_token_usage(config.id, result['tokens'])
                        db.session.commit()
                    return result
                else:
                    content, tokens, p_tokens, c_tokens, cache_create, cache_read, headroom_stats = AiService.chat(config, messages)
                    if strategy and tokens:
                        strategy.record_token_usage(config.id, tokens)
                        db.session.commit()
                    return content, tokens, p_tokens, c_tokens, cache_create, cache_read, headroom_stats
            except Exception as e:
                last_error = e
                logger.warning(f"模型 {config.name} 调用失败: {str(e)}，尝试下一个")
                if not failover:
                    raise
                continue

        raise ValueError(f'所有模型均调用失败，最后错误: {str(last_error)}')

    @staticmethod
    def chat(config, messages: list) -> Tuple[str, int]:
        """调用AI对话（单模型）"""
        api_key = config.get_api_key()
        if not api_key:
            raise ValueError('API密钥未配置')

        api_base = config.api_base or 'https://api.openai.com/v1'
        url = f"{api_base.rstrip('/')}/chat/completions"

        # 应用缓存控制
        messages = _apply_cache_control(messages, config.provider, api_base)

        # Headroom 上下文压缩（如果启用）
        from app.services.headroom_service import compress_if_enabled
        messages, headroom_stats = compress_if_enabled(config, messages)

        headers = {
            'Authorization': f'Bearer {api_key}',
            'Content-Type': 'application/json',
        }

        payload = {
            'model': config.model_name or 'gpt-3.5-turbo',
            'messages': messages,
            'max_tokens': config.max_tokens or 4096,
            'temperature': config.temperature if config.temperature is not None else 0.7,
        }

        response = post_chat_completions(url, headers, payload, timeout=120)
        response.raise_for_status()
        result = response.json()

        content = ''
        if result.get('choices') and len(result['choices']) > 0:
            content = result['choices'][0].get('message', {}).get('content', '')

        usage = result.get('usage', {})
        tokens = usage.get('total_tokens', 0)
        prompt_tokens = usage.get('prompt_tokens', 0)
        completion_tokens = usage.get('completion_tokens', 0)

        # 提取缓存token信息
        cache_creation_tokens = 0
        cache_read_tokens = 0
        if 'cache_creation_input_tokens' in usage:
            cache_creation_tokens = usage.get('cache_creation_input_tokens', 0)
        if 'cache_read_input_tokens' in usage:
            cache_read_tokens = usage.get('cache_read_input_tokens', 0)
        prompt_details = usage.get('prompt_tokens_details', {})
        if isinstance(prompt_details, dict) and 'cached_tokens' in prompt_details:
            cache_read_tokens = prompt_details.get('cached_tokens', 0)

        return content, tokens, prompt_tokens, completion_tokens, cache_creation_tokens, cache_read_tokens, headroom_stats

    @staticmethod
    def build_chat_context(user_id: int, chat_id: int = None, agent_id: int = None) -> str:
        """构建AI对话上下文，包含用户Skills和行为摘要，按agent_id筛选。
        注意：上下文会消耗token，需控制总量，避免每轮对话成本过高。"""
        from app.models.ai_skill import AiSkill
        from app.models.user_behavior import UserBehavior
        from app.models.user import User

        context_parts = []

        # 注入用户身份信息（让AI感知用户角色，用于区别尊称等）
        user = User.query.get(user_id)
        if user:
            role_name = '管理员' if user.is_admin() else (user.role.name if user.role else '普通用户')
            role_desc = user.role.description if user.role else ''
            context_parts.append(f'## 当前用户信息\n- 用户名: {user.username}\n- 角色: {role_name}' + (f'（{role_desc}）' if role_desc else '') + ('\n- 管理员: 是' if user.is_admin() else ''))

        # Add user skills (当前Agent专属技能 + 无Agent关联的通用技能)
        # 只注入名称和描述，不注入content正文（正文可能很长，应通过RAG按需检索）
        skill_query = AiSkill.query.filter(
            (AiSkill.skill_type == 'system') | (AiSkill.user_id == user_id),
            AiSkill.is_active == True
        )
        if agent_id:
            skill_query = skill_query.filter(
                (AiSkill.agent_id == agent_id) | (AiSkill.agent_id == None)
            )
        skills = skill_query.order_by(AiSkill.category).limit(10).all()

        if skills:
            context_parts.append('\n## 你已掌握的领域知识/技能')
            for skill in skills:
                scope = '[Agent专属]' if skill.agent_id else '[通用]'
                line = f'- {scope} {skill.name}({skill.category}): {skill.description or ""}'
                # 注入content：dict保留所有key但value精简，纯文本保留关键信息
                if skill.content:
                    try:
                        c = json.loads(skill.content) if isinstance(skill.content, str) else skill.content
                    except Exception:
                        c = skill.content
                    if isinstance(c, dict):
                        # dict类型：保留所有key，value截断60字，确保结构不失真
                        detail_lines = []
                        for k, v in c.items():
                            v_str = str(v)
                            if len(v_str) > 60:
                                v_str = v_str[:60] + '...'
                            detail_lines.append(f'    · {k}: {v_str}')
                        detail = '\n'.join(detail_lines)
                        if detail:
                            line += '\n' + detail
                    elif c:
                        # 纯文本：保留前300字，尽量保留关键信息
                        text = str(c)
                        if len(text) > 300:
                            text = text[:300] + '...'
                        line += f'\n    {text}'
                context_parts.append(line)

        # Add recent behavior summary (精简：只取最近10条，按动作类型聚合)
        behavior_query = UserBehavior.query.filter_by(user_id=user_id)
        if agent_id:
            behavior_query = behavior_query.filter(
                (UserBehavior.agent_id == agent_id)
            )
        recent_behaviors = behavior_query.order_by(UserBehavior.created_at.desc()).limit(10).all()

        if recent_behaviors:
            action_counts = {}
            for b in recent_behaviors:
                key = f"{b.action}:{b.target_type or ''}"
                action_counts[key] = action_counts.get(key, 0) + 1

            context_parts.append('\n## 用户近期行为摘要')
            for key, count in sorted(action_counts.items(), key=lambda x: -x[1])[:5]:
                context_parts.append(f'- {key}: {count}次')

        # Add tool call memories (限制5条，精简格式)
        memory_context = AiService.build_memory_context(user_id, agent_id=agent_id)
        if memory_context:
            context_parts.append(memory_context)

        # Add agent memories (用户特别要求和偏好，限制10条)
        if agent_id:
            agent_memory_context = AiService.build_agent_memory_context(user_id, agent_id)
            if agent_memory_context:
                context_parts.append(agent_memory_context)

        return '\n'.join(context_parts)

    @staticmethod
    def generate_sql_from_natural_language(config, description: str, db_type: str = 'mysql') -> dict:
        """从自然语言生成SQL"""
        messages = [
            {'role': 'system', 'content': f'你是一个SQL专家。根据用户的自然语言描述，生成{db_type}兼容的SQL查询语句。'
                                           '只返回SQL语句，不要解释。如果无法生成，返回空字符串。'},
            {'role': 'user', 'content': description},
        ]

        sql, tokens = AiService.chat(config, messages)
        return {'sql': sql.strip(), 'tokens': tokens}

    @staticmethod
    def analyze_and_learn(user_id: int) -> list:
        """分析用户行为，自动生成Skills"""
        from app.models.ai_skill import AiSkill
        from app.models.user_behavior import UserBehavior
        from app import db

        new_skills = []

        # Analyze query patterns
        query_behaviors = UserBehavior.query.filter_by(
            user_id=user_id, action='query', target_type='script'
        ).order_by(UserBehavior.created_at.desc()).limit(50).all()

        if len(query_behaviors) >= 5:
            # Check if we already have a skill for frequent queries
            existing = AiSkill.query.filter_by(
                user_id=user_id, category='query', source='auto_learn'
            ).first()

            if not existing:
                skill = AiSkill(
                    name='频繁查询模式',
                    skill_type='user',
                    category='query',
                    description='基于用户频繁查询行为自动生成的技能',
                    content=json.dumps({'behavior_count': len(query_behaviors)}, ensure_ascii=False),
                    user_id=user_id,
                    source='auto_learn',
                )
                db.session.add(skill)
                new_skills.append(skill)

        if new_skills:
            db.session.commit()

        return new_skills

    @staticmethod
    def chat_with_tools(config, messages: list, tools: list = None) -> dict:
        """调用AI对话，支持 Function Calling。
        tools: 可选，指定工具列表（用于Agent工具过滤），为None时使用默认AI_TOOLS。"""
        api_key = config.get_api_key()
        if not api_key:
            raise ValueError('API密钥未配置')

        api_base = config.api_base or 'https://api.openai.com/v1'
        url = f"{api_base.rstrip('/')}/chat/completions"

        # 应用缓存控制
        messages = _apply_cache_control(messages, config.provider, api_base)

        # Headroom 上下文压缩（如果启用）
        from app.services.headroom_service import compress_if_enabled
        messages, headroom_stats = compress_if_enabled(config, messages)

        headers = {
            'Authorization': f'Bearer {api_key}',
            'Content-Type': 'application/json',
        }

        # 思考型模型的reasoning tokens计入max_tokens预算，预算过小会被思考吃掉导致输出被截断
        max_tokens_limit = config.max_tokens or 4096
        if config.enable_thinking:
            max_tokens_limit = max(max_tokens_limit, 16384)

        payload = {
            'model': config.model_name or 'gpt-3.5-turbo',
            'messages': messages,
            'max_tokens': max_tokens_limit,
            'temperature': config.temperature if config.temperature is not None else 0.7,
            'tools': tools if tools is not None else AI_TOOLS,
            'tool_choice': 'auto',
        }

        response = post_chat_completions(url, headers, payload, timeout=120)
        response.raise_for_status()
        result = response.json()

        choice = result.get('choices', [{}])[0]
        message = choice.get('message', {})
        finish_reason = choice.get('finish_reason')
        if finish_reason == 'length':
            logger.warning(
                f'AI输出因max_tokens({max_tokens_limit})上限被截断: model={config.model_name}, '
                f'content_len={len(message.get("content", "") or "")}, tool_calls={len(message.get("tool_calls", []) or [])}')
        content = message.get('content', '')
        tool_calls = message.get('tool_calls', [])
        usage = result.get('usage', {})
        tokens = usage.get('total_tokens', 0)
        prompt_tokens = usage.get('prompt_tokens', 0)
        completion_tokens = usage.get('completion_tokens', 0)

        # 提取缓存token信息（兼容不同API提供商）
        cache_creation_tokens = 0
        cache_read_tokens = 0
        # Anthropic格式: cache_creation_input_tokens / cache_read_input_tokens
        if 'cache_creation_input_tokens' in usage:
            cache_creation_tokens = usage.get('cache_creation_input_tokens', 0)
        if 'cache_read_input_tokens' in usage:
            cache_read_tokens = usage.get('cache_read_input_tokens', 0)
        # OpenAI格式: prompt_tokens_details.cached_tokens
        prompt_details = usage.get('prompt_tokens_details', {})
        if isinstance(prompt_details, dict) and 'cached_tokens' in prompt_details:
            cache_read_tokens = prompt_details.get('cached_tokens', 0)

        return {
            'content': content,
            'tool_calls': tool_calls,
            'tokens': tokens,
            'prompt_tokens': prompt_tokens,
            'completion_tokens': completion_tokens,
            'cache_creation_tokens': cache_creation_tokens,
            'cache_read_tokens': cache_read_tokens,
            'finish_reason': finish_reason,
            'model': config.model_name or '',
            'headroom_stats': headroom_stats,
        }

    @staticmethod
    def execute_tool_call(tool_name: str, arguments_str: str, user_id: int = None, agent_id: int = None,
                          allowed_mcp_server_ids: list = None) -> dict:
        """执行AI请求的工具调用。agent_id / allowed_mcp_server_ids 用于MCP工具的授权复核。"""
        try:
            args = json.loads(arguments_str) if arguments_str else {}
        except json.JSONDecodeError:
            return {'error': f'参数解析失败: {arguments_str}'}

        # MCP 工具（mcp__{server}__{tool}）转发到对应 MCP server（含授权复核）
        if tool_name.startswith('mcp__'):
            from app.services.mcp_service import McpService
            return McpService.call_tool_by_prefixed_name(
                tool_name, args, agent_id=agent_id, allowed_server_ids=allowed_mcp_server_ids)

        if tool_name == 'list_export_options':
            return AiService._tool_list_export_options(args, user_id)
        elif tool_name == 'list_query_options':
            return AiService._tool_list_query_options(args, user_id)
        elif tool_name == 'parse_uploaded_file':
            return AiService._tool_parse_file(args, user_id)
        elif tool_name == 'request_export':
            return AiService._tool_request_export(args, user_id)
        elif tool_name == 'request_query':
            return AiService._tool_request_query(args, user_id)
        elif tool_name == 'list_system_tasks':
            return AiService._tool_list_system_tasks(args, user_id)
        elif tool_name == 'request_system_task':
            return AiService._tool_request_system_task(args, user_id)
        elif tool_name == 'list_lookup_options':
            return AiService._tool_list_lookup_options(args, user_id)
        elif tool_name == 'request_lookup':
            return AiService._tool_request_lookup(args, user_id)
        elif tool_name == 'fetch_url':
            return AiService._tool_fetch_url(args)
        elif tool_name == 'request_profit_share':
            return AiService._tool_request_profit_share(args, user_id)
        elif tool_name == 'create_ticket':
            return AiService._tool_create_ticket(args, user_id)
        elif tool_name == 'list_pay_channels':
            return AiService._tool_list_pay_channels(args, user_id)
        elif tool_name == 'request_pay_withdraw':
            return AiService._tool_request_pay_withdraw(args, user_id)
        elif tool_name == 'save_skill':
            return AiService._tool_save_skill(args, user_id, agent_id=agent_id)
        elif tool_name == 'send_email':
            return AiService._tool_send_email(args, user_id)
        elif tool_name == 'create_file':
            return AiService._tool_create_file(args, user_id)
        elif tool_name == 'generate_image':
            return AiService._tool_generate_image(args, user_id)
        elif tool_name == 'list_workflow_resources':
            return AiService._tool_list_workflow_resources(args, user_id)
        elif tool_name == 'create_workflow':
            return AiService._tool_create_workflow(args, user_id)
        elif tool_name == 'list_workflows':
            return AiService._tool_list_workflows(args, user_id)
        elif tool_name == 'run_workflow':
            return AiService._tool_run_workflow(args, user_id)
        else:
            return {'error': f'未知工具: {tool_name}'}

    @staticmethod
    def _filter_script_by_user(scripts, user_id: int = None):
        """根据用户权限过滤脚本"""
        if not user_id:
            return scripts
        from app.models.user import User
        user = User.query.get(user_id)
        if not user or user.is_admin():
            return scripts
        allowed_ids = set(user.get_script_ids())
        return [s for s in scripts if s.id in allowed_ids]

    @staticmethod
    def _tool_parse_file(args: dict, user_id: int = None) -> dict:
        """读取上传文件：表格返回结构/预览，其他类型返回正文或文件信息"""
        import os
        from flask import current_app

        file_path = (args.get('file_path') or '').strip()
        filename = (args.get('filename') or '').strip()
        if not file_path and not filename:
            return {'error': '请提供 file_path（文件路径）或 filename（已上传的文件名）'}

        upload_root = os.path.realpath(current_app.config.get('UPLOAD_FOLDER') or './uploads')
        output_root = os.path.realpath(current_app.config.get('OUTPUT_FOLDER') or './outputs')
        allowed_roots = [upload_root, output_root]

        def _within_allowed(path: str) -> bool:
            return any(path == root or path.startswith(root + os.sep) for root in allowed_roots)

        if file_path:
            resolved = os.path.realpath(file_path)
            if not _within_allowed(resolved):
                return {'error': '仅支持解析上传目录或输出目录中的文件'}
            if not os.path.exists(resolved):
                return {'error': f'文件不存在: {file_path}'}
        else:
            # 按原始文件名在uploads目录中查找最新上传的同名文件
            candidates = []
            if os.path.isdir(upload_root):
                for dirpath, _, files in os.walk(upload_root):
                    for name in files:
                        if name == filename or name.endswith('_' + filename):
                            full_path = os.path.realpath(os.path.join(dirpath, name))
                            if os.path.isfile(full_path):
                                candidates.append(full_path)
            if not candidates:
                return {'error': f'未找到已上传的文件 "{filename}"，请先上传文件或提供 file_path'}
            resolved = max(candidates, key=os.path.getmtime)

        ext = os.path.splitext(resolved)[1].lower()
        if not ext:
            return {'error': '无法识别文件格式（缺少扩展名）'}

        try:
            from app.utils.file_reader import read_uploaded_file
            result = read_uploaded_file(resolved, args)
        except Exception as e:
            logger.error(f'读取上传文件失败: {resolved}, 错误: {e}', exc_info=True)
            return {'error': f'读取文件失败: {str(e)}'}

        result.setdefault('file_path', resolved)
        result.setdefault('filename', os.path.basename(resolved))
        return result

    @staticmethod
    def _tool_list_export_options(args: dict, user_id: int = None) -> dict:
        """列出导出选项（按用户权限过滤）"""
        from app.models.script import Script
        keyword = args.get('keyword', '').lower()
        scripts = Script.query.filter_by(type='export').all()
        scripts = AiService._filter_script_by_user(scripts, user_id)
        result = []
        for s in scripts:
            if keyword and keyword not in s.name.lower() and keyword not in (s.description or '').lower():
                continue
            params = s.get_params_config()
            result.append({
                'id': s.id,
                'name': s.name,
                'description': s.description or '',
                'params': params,  # 返回完整参数配置，前端参数设置对话框需要
            })
        resp = {'scripts': result, 'total': len(result)}
        if len(result) == 0:
            resp['_hint'] = '未找到匹配的导出选项。如果用户的请求无法通过现有导出任务完成，请主动询问用户是否要将此需求转化为工单交由人工处理（调用create_ticket工具）。'
        return resp

    @staticmethod
    def _tool_list_query_options(args: dict, user_id: int = None) -> dict:
        """列出查询选项（按用户权限过滤）"""
        from app.models.script import Script
        keyword = args.get('keyword', '').lower()
        scripts = Script.query.filter_by(type='query').all()
        scripts = AiService._filter_script_by_user(scripts, user_id)
        result = []
        for s in scripts:
            if keyword and keyword not in s.name.lower() and keyword not in (s.description or '').lower():
                continue
            params = s.get_params_config()
            # 从SQL中提取查询字段
            query_fields = AiService._extract_select_columns(s.sql_text or '')
            item = {
                'id': s.id,
                'name': s.name,
                'description': s.description or '',
                'params': params,
                'primary_key': s.primary_key or '',
                'param_column': s.param_column or '',
                'new_sheet': s.new_sheet if s.new_sheet is not None else True,
                'query_fields': query_fields,
            }
            result.append(item)
        resp = {'scripts': result, 'total': len(result)}
        if len(result) == 0:
            resp['_hint'] = '未找到匹配的查询选项。如果用户的请求无法通过现有查询任务完成，请主动询问用户是否要将此需求转化为工单交由人工处理（调用create_ticket工具）。'
        return resp

    @staticmethod
    def _extract_select_columns(sql_text: str) -> list:
        """从SQL语句中提取SELECT的列名"""
        if not sql_text:
            return []
        import re
        columns = []
        # 匹配 SELECT ... FROM 模式（支持多行、大小写不敏感）
        # 先移除注释
        clean_sql = re.sub(r'--.*$', '', sql_text, flags=re.MULTILINE)
        clean_sql = re.sub(r'/\*.*?\*/', '', clean_sql, flags=re.DOTALL)

        # 查找所有SELECT...FROM块
        select_pattern = re.compile(
            r'\bSELECT\s+(.*?)\bFROM\b',
            re.IGNORECASE | re.DOTALL
        )
        for match in select_pattern.finditer(clean_sql):
            select_part = match.group(1).strip()
            if select_part == '*':
                columns.append('*')
                continue
            # 拆分列（注意处理嵌套括号和子查询）
            parts = []
            depth = 0
            current = []
            for char in select_part:
                if char == '(':
                    depth += 1
                elif char == ')':
                    depth -= 1
                elif char == ',' and depth == 0:
                    parts.append(''.join(current).strip())
                    current = []
                    continue
                current.append(char)
            if current:
                parts.append(''.join(current).strip())

            for part in parts:
                # 提取别名或列名
                part = part.strip()
                if not part:
                    continue
                # 处理 AS alias 或 空格alias
                alias_match = re.search(r'\b(?:AS|as)\s+["\`]?(\w+)["\`]?\s*$', part)
                if alias_match:
                    columns.append(alias_match.group(1))
                    continue
                # 处理 table.column 或 column
                # 去掉函数调用，取最后的标识符
                dot_match = re.search(r'["\`]?(\w+)["\`]?\s*$', part)
                if dot_match:
                    col = dot_match.group(1)
                    # 过滤掉SQL关键字
                    if col.upper() not in ('SELECT', 'FROM', 'WHERE', 'AND', 'OR', 'NOT',
                                            'GROUP', 'ORDER', 'BY', 'HAVING', 'LIMIT',
                                            'JOIN', 'LEFT', 'RIGHT', 'INNER', 'OUTER',
                                            'ON', 'AS', 'DISTINCT', 'ALL', 'TOP'):
                        columns.append(col)
        return columns

    @staticmethod
    def _tool_list_system_tasks(args: dict, user_id: int = None) -> dict:
        """列出系统任务（按用户权限过滤）"""
        from app.models.system_task import SystemTask
        from app.models.script import Script
        from app.models.database import DatabaseConnection
        from app.models.user import User
        keyword = args.get('keyword', '').lower()
        tasks = SystemTask.query.filter_by(is_enabled=True).all()

        # 用户权限过滤
        if user_id:
            user = User.query.get(user_id)
            if user and not user.is_admin():
                allowed_ids = set(user.get_system_task_ids() or [])
                if allowed_ids:
                    tasks = [t for t in tasks if t.id in allowed_ids]
                else:
                    tasks = []

        result = []
        for t in tasks:
            if keyword and keyword not in t.name.lower() and keyword not in (t.description or '').lower():
                continue
            # For SQL tasks, params come from the linked script; for API tasks, from the task itself
            params = t.get_params_config()
            if (t.task_type or 'sql') == 'sql' and t.script_id:
                script = Script.query.get(t.script_id)
                if script and script.get_params_config():
                    params = script.get_params_config()
            # 获取数据库连接信息
            db_ids = t.get_database_ids()
            databases_info = []
            if db_ids:
                for db_id in db_ids:
                    conn = DatabaseConnection.query.get(db_id)
                    if conn:
                        databases_info.append({'id': conn.id, 'name': conn.name})
            # 获取响应字段映射（仅API类型任务）
            response_mapping_info = []
            if (t.task_type or 'sql') == 'api':
                response_mapping = t.get_response_mapping()
                if response_mapping:
                    response_mapping_info = response_mapping
            # 本地脚本类型信息
            script_info = {}
            if (t.task_type or 'sql') == 'script':
                script_info = {
                    'script_type': t.script_type or 'python',
                    'script_path': t.script_path or '',
                }
            result.append({
                'id': t.id,
                'name': t.name,
                'description': t.description or '',
                'task_type': t.task_type or 'sql',
                'params': params or [],
                'databases': databases_info,
                'response_mapping': response_mapping_info,
                'script_info': script_info,
                'ai_notes': t.ai_notes or '',
            })
        resp = {'tasks': result, 'total': len(result)}
        if len(result) == 0:
            resp['_hint'] = '未找到匹配的系统任务。如果用户的请求无法通过现有任务完成，请主动询问用户是否要将此需求转化为工单交由人工处理（调用create_ticket工具）。'
        return resp

    @staticmethod
    def _tool_request_system_task(args: dict, user_id: int = None) -> dict:
        """处理系统任务执行请求 - API类型任务参数齐全时直接同步执行，其他返回结构化信息供前端确认"""
        from app.models.system_task import SystemTask
        from app.models.database import DatabaseConnection
        from app.models.user import User
        from app.services.system_task_service import SystemTaskService
        task_name = args.get('system_task_name', '')
        desc = args.get('description', '')
        params = args.get('params') or {}
        if isinstance(params, str):
            try:
                params = json.loads(params)
            except (json.JSONDecodeError, TypeError):
                params = {}
        if not isinstance(params, dict):
            params = {}
        database_name = args.get('database_name', '')

        task = SystemTask.query.filter_by(name=task_name, is_enabled=True).first()
        if not task:
            task = SystemTask.query.filter(
                SystemTask.name.like(f'%{task_name}%'),
                SystemTask.is_enabled == True
            ).first()

        if not task:
            return {'error': f'未找到名为"{task_name}"的系统任务', '_hint': '未找到匹配的系统任务。如果用户的请求无法通过现有任务完成，请主动询问用户是否要将此需求转化为工单交由人工处理（调用create_ticket工具）。'}

        # 权限校验
        if user_id:
            user = User.query.get(user_id)
            if user and not user.is_admin():
                allowed_ids = set(user.get_system_task_ids() or [])
                if not allowed_ids or task.id not in allowed_ids:
                    return {'error': f'你没有权限执行系统任务"{task.name}"'}

        # 标准化neq参数 + 智能匹配参数名
        task_params = task.get_params_config() or []
        # For SQL tasks, params come from the linked script
        if (task.task_type or 'sql') == 'sql' and task.script_id:
            from app.models.script import Script
            script = Script.query.get(task.script_id)
            if script and script.get_params_config():
                task_params = script.get_params_config()

        # 智能匹配参数名：AI传入的key可能和配置中的name不完全一致
        if params and task_params:
            mapped_params = {}
            param_names = {p['name'] for p in task_params}
            # 先处理直接匹配的
            for key, val in params.items():
                if key in param_names:
                    mapped_params[key] = val
                else:
                    # 尝试模糊匹配：key包含在name中，或name包含key，或key包含在label中
                    matched = False
                    key_lower = key.lower().replace('_', '').replace('-', '')
                    for p in task_params:
                        p_name = p['name']
                        p_label = (p.get('label') or '').lower()
                        p_name_lower = p_name.lower().replace('_', '').replace('-', '')
                        # 精确匹配label
                        if p_label and key.lower() == p_label:
                            mapped_params[p_name] = val
                            matched = True
                            break
                        # 模糊匹配：key和name去掉下划线后相同
                        if key_lower == p_name_lower:
                            mapped_params[p_name] = val
                            matched = True
                            break
                        # key包含在name中，或name包含key
                        if key_lower in p_name_lower or p_name_lower in key_lower:
                            mapped_params[p_name] = val
                            matched = True
                            break
                        # key包含在label中
                        if p_label and key_lower in p_label.replace('_', '').replace('-', ''):
                            mapped_params[p_name] = val
                            matched = True
                            break
                    if not matched:
                        # 无法匹配，保留原始key
                        mapped_params[key] = val
            params = mapped_params

        # 枚举参数值转换：AI传入的可能是label（如"生产环境"），需转换为对应的value（如base_url）
        if params and task_params:
            # 预加载全局枚举参数（供enum_ref引用）
            global_enums_map = {}
            for p in task_params:
                if p.get('type') == 'enum' and p.get('enum_ref') and p['enum_ref'] not in global_enums_map:
                    ref_enum = AiService._load_global_enum(p['enum_ref'])
                    if ref_enum:
                        global_enums_map[p['enum_ref']] = ref_enum.get('options', [])

            for p in task_params:
                if p.get('type') == 'enum' and p.get('name') in params:
                    raw_val = str(params[p['name']])
                    # 若引用了全局枚举，优先使用全局枚举的options
                    if p.get('enum_ref') and p['enum_ref'] in global_enums_map:
                        options = global_enums_map[p['enum_ref']]
                    else:
                        options = p.get('options') or []
                    # 先精确匹配value
                    matched_opt = next((o for o in options if str(o.get('value', '')) == raw_val), None)
                    if not matched_opt:
                        # 再精确匹配label
                        matched_opt = next((o for o in options if str(o.get('label', '')) == raw_val), None)
                    if not matched_opt:
                        # 模糊匹配label（包含关系，忽略大小写）
                        raw_val_lower = raw_val.lower()
                        matched_opt = next((o for o in options
                                            if raw_val_lower in str(o.get('label', '')).lower()
                                            or str(o.get('label', '')).lower() in raw_val_lower), None)
                    if matched_opt:
                        params[p['name']] = matched_opt.get('value', raw_val)
                    else:
                        # 未匹配到任何选项，清空值以触发"参数不全"逻辑，让AI询问用户
                        params[p['name']] = ''

        if params:
            for p in task_params:
                if p.get('enum_mode') == 'neq' and p.get('neq_value') and p.get('name') in params:
                    params[p['name']] = AiService._normalize_neq_value(params[p['name']])

        # 获取数据库连接信息
        db_ids = task.get_database_ids()
        databases_info = []
        matched_db_id = None
        if db_ids:
            for db_id in db_ids:
                conn = DatabaseConnection.query.get(db_id)
                if conn:
                    databases_info.append({'id': conn.id, 'name': conn.name})
                    # 匹配用户指定的数据库名称
                    if database_name and (database_name.lower() in conn.name.lower() or conn.name.lower() in database_name.lower()):
                        matched_db_id = conn.id

        # 获取响应字段映射（仅API类型任务）
        response_mapping_info = []
        if (task.task_type or 'sql') == 'api':
            response_mapping = task.get_response_mapping()
            if response_mapping:
                response_mapping_info = response_mapping

        # AI执行要点（管理员配置的任务执行注意点）
        ai_notes = task.ai_notes or ''

        # API类型任务 + 参数齐全 + 不需要选择数据库 → 直接同步执行
        is_api_task = (task.task_type or 'sql') == 'api'
        is_script_task = (task.task_type or 'sql') == 'script'
        # 只按必填参数判断是否可执行，可选参数留空不阻塞
        required_params = [p for p in task_params if p.get('required')] if task_params else []
        if task_params:
            all_params_filled = all(
                p.get('name') in params and params[p.get('name')] not in (None, '')
                for p in required_params
            )
        else:
            # 没有配置参数，检查body中是否有未替换的占位符
            api_body = task.api_body or ''
            import re as _re
            placeholders = _re.findall(r'\{\{(\w+)\}\}', api_body)
            if placeholders:
                all_params_filled = all(p in params and params[p] not in (None, '') for p in placeholders)
            else:
                all_params_filled = True
        needs_dbSelection = len(databases_info) > 1 and not matched_db_id

        logger.info(f'系统任务自动执行判断: task_type={task.task_type}, is_api_task={is_api_task}, is_script_task={is_script_task}, all_params_filled={all_params_filled}, needs_dbSelection={needs_dbSelection}, task_params={len(task_params)}, params={params}')

        # ── 幂等守卫（请求级去重）──
        # 同一次 AI 请求内（含监督者 retry / 故障转移重入 / 链式循环重复调用），
        # 若对「同一任务 + 同一类型 + 同一参数」已执行过自动执行，则直接复用上次结果，避免副作用重复产生。
        # 缓存挂在 Flask 请求上下文 g 上：stream_with_context 保证同一请求（含 retry）共享同一 g。
        _idem_cache = None
        _idem_key = None
        try:
            from flask import g, has_request_context
            if has_request_context():
                _idem_cache = getattr(g, '_ai_tool_exec_cache', None)
                if _idem_cache is None:
                    _idem_cache = {}
                    g._ai_tool_exec_cache = _idem_cache
                _idem_key = f'systask:{task.id}:{task.task_type or "sql"}:{json.dumps(params, sort_keys=True, ensure_ascii=False)}'
                if _idem_key in _idem_cache:
                    logger.warning(f'幂等守卫命中：系统任务「{task.name}」在本请求内已用相同参数执行过，跳过重复执行')
                    return _idem_cache[_idem_key]
        except Exception as _idem_err:
            logger.warning(f'幂等守卫初始化失败（不影响正常执行）: {_idem_err}')
            _idem_cache = None
            _idem_key = None

        if is_api_task and all_params_filled and not needs_dbSelection:
            try:
                exec_result = SystemTaskService.execute_api_sync(task, params, user_id=user_id)
                logger.info(f'API系统任务同步执行完成: task={task.name}, success={exec_result.get("success")}, mapping_summary={exec_result.get("mapping_summary", "")}')
                # 构建返回给AI的结果，包含映射摘要
                result = {
                    'action_type': 'system_task',
                    'task_id': task.id,
                    'task_name': task.name,
                    'task_type': 'api',
                    'description': desc,
                    'params_values': params,
                    'auto_executed': True,
                    'ai_notes': ai_notes,
                    'success': exec_result.get('success', False),
                    'status_code': exec_result.get('status_code'),
                    'request': exec_result.get('request'),
                    'response': exec_result.get('response'),
                    'response_raw': exec_result.get('response_raw'),
                    'mapping_applied': exec_result.get('mapping_applied', False),
                    'mapping_info': exec_result.get('mapping_info', ''),
                    'mapping_summary': exec_result.get('mapping_summary', ''),
                    'response_mapping': response_mapping_info,
                    'skipped': exec_result.get('skipped', False),
                    'skip_reason': exec_result.get('skip_reason', ''),
                    'confirm_message': (
                        f'系统任务「{task.name}」已跳过：{exec_result.get("skip_reason", "")}'
                        if exec_result.get('skipped') else f'系统任务「{task.name}」已自动执行完成'
                    ),
                }
                if exec_result.get('error'):
                    result['error'] = exec_result['error']
                if _idem_cache is not None and _idem_key is not None:
                    _idem_cache[_idem_key] = result
                return result
            except Exception as e:
                logger.warning(f'API系统任务同步执行失败: {e}')
                # 执行失败，回退到确认卡片模式
                pass

        # 本地脚本类型任务 + 参数齐全 → 直接同步执行
        if is_script_task and all_params_filled:
            try:
                exec_result = SystemTaskService.execute_script_sync(task, params, user_id=user_id)
                logger.info(f'本地脚本任务同步执行完成: task={task.name}, success={exec_result.get("success")}')
                result = {
                    'action_type': 'system_task',
                    'task_id': task.id,
                    'task_name': task.name,
                    'task_type': 'script',
                    'description': desc,
                    'params_values': params,
                    'auto_executed': True,
                    'ai_notes': ai_notes,
                    'success': exec_result.get('success', False),
                    'returncode': exec_result.get('returncode'),
                    'stdout': exec_result.get('stdout'),
                    'stderr': exec_result.get('stderr'),
                    'confirm_message': f'系统任务「{task.name}」已自动执行完成',
                }
                if exec_result.get('error'):
                    result['error'] = exec_result['error']
                if _idem_cache is not None and _idem_key is not None:
                    _idem_cache[_idem_key] = result
                return result
            except Exception as e:
                logger.warning(f'本地脚本任务同步执行失败: {e}')
                pass

        hint = AiService._build_missing_params_hint(task_params, params, needs_dbSelection, databases_info)
        return {
            'action_type': 'system_task',
            'task_id': task.id,
            'task_name': task.name,
            'task_type': task.task_type or 'sql',
            'description': desc,
            'params': task_params,
            'params_values': params,
            'databases': databases_info,
            'database_id': matched_db_id,
            'response_mapping': response_mapping_info,
            'ai_notes': ai_notes,
            'confirm_message': f'AI 准备执行系统任务：{task.name}',
            '_hint': hint or '必填参数齐全，系统已直接开始执行该任务，请告知用户任务正在执行，不要再次询问是否确认。',
        }

    @staticmethod
    def _load_global_enum(enum_name: str) -> dict:
        """从系统配置加载指定名称的全局枚举参数"""
        if not enum_name:
            return None
        from app.models.system_config import SystemConfig
        config = SystemConfig.query.filter_by(config_key='system_task_enums').first()
        if not config or not config.config_value:
            return None
        try:
            data = json.loads(config.config_value)
            if isinstance(data, list):
                return next((e for e in data if e.get('name') == enum_name), None)
        except (json.JSONDecodeError, TypeError):
            pass
        return None

    @staticmethod
    def _build_missing_params_hint(task_params: list, params: dict, needs_db: bool, databases_info: list) -> str:
        """构建缺失参数提示，帮助AI询问用户补充信息"""
        missing = []
        for p in (task_params or []):
            # 只提示必填参数，可选参数留空由任务默认逻辑处理
            if not p.get('required'):
                continue
            name = p.get('name')
            val = params.get(name) if params else None
            if val in (None, ''):
                label = p.get('label') or name
                if p.get('type') == 'enum':
                    # 若引用全局枚举，从全局加载options
                    if p.get('enum_ref'):
                        ref_enum = AiService._load_global_enum(p['enum_ref'])
                        options = ref_enum.get('options', []) if ref_enum else []
                    else:
                        options = p.get('options') or []
                    opt_labels = [o.get('label') or o.get('value') for o in options]
                    missing.append(f"{label}（可选值: {'、'.join(opt_labels) if opt_labels else '未配置'}）")
                else:
                    missing.append(label)
        hints = []
        if missing:
            hints.append('请向用户确认以下参数后再次调用：' + '、'.join(missing))
        if needs_db:
            db_names = '、'.join(d.get('name', '') for d in databases_info)
            hints.append(f'请向用户确认目标数据库（可选: {db_names}）')
        return '；'.join(hints) if hints else ''

    @staticmethod
    def _tool_list_lookup_options(args: dict, user_id: int = None) -> dict:
        """列出信息查询选项（按用户权限过滤）"""
        from app.models.script import Script
        keyword = args.get('keyword', '').lower()
        scripts = Script.query.filter_by(type='lookup', is_active=True).all()
        scripts = AiService._filter_script_by_user(scripts, user_id)
        result = []
        for s in scripts:
            if keyword and keyword not in s.name.lower() and keyword not in (s.description or '').lower():
                continue
            params = s.get_params_config()
            query_fields = AiService._extract_select_columns(s.sql_text or '')
            result.append({
                'id': s.id,
                'name': s.name,
                'description': s.description or '',
                'params': params,
                'query_fields': query_fields,
            })
        resp = {'scripts': result, 'total': len(result)}
        if len(result) == 0:
            resp['_hint'] = '未找到匹配的信息查询选项。如果用户的请求无法通过现有查询完成，请主动询问用户是否要将此需求转化为工单交由人工处理（调用create_ticket工具）。'
        return resp

    @staticmethod
    def _tool_request_lookup(args: dict, user_id: int = None) -> dict:
        """处理信息查询请求 - 直接执行并返回结果"""
        from app.models.script import Script
        from app.models.user import User
        from app.services.lookup_service import LookupService
        lookup_name = args.get('lookup_name', '')
        desc = args.get('description', '')
        params = args.get('params') or {}
        if isinstance(params, str):
            # AI可能将params传为字符串，尝试解析为dict
            try:
                params = json.loads(params)
            except (json.JSONDecodeError, TypeError):
                params = {}
        if not isinstance(params, dict):
            params = {}
        show_all_fields = args.get('show_all_fields', False)

        script = Script.query.filter_by(name=lookup_name, type='lookup', is_active=True).first()
        if not script:
            script = Script.query.filter(
                Script.name.like(f'%{lookup_name}%'),
                Script.type == 'lookup',
                Script.is_active == True
            ).first()

        if not script:
            return {'error': f'未找到名为"{lookup_name}"的信息查询选项', 'action_type': 'lookup', '_hint': '未找到匹配的信息查询选项。如果用户的请求无法通过现有查询完成，请主动询问用户是否要将此需求转化为工单交由人工处理（调用create_ticket工具）。'}

        # 权限校验
        if user_id:
            user = User.query.get(user_id)
            if user and not user.is_admin():
                allowed_ids = user.get_script_ids()
                if allowed_ids and script.id not in allowed_ids:
                    return {'error': f'你没有权限使用信息查询选项"{script.name}"', 'action_type': 'lookup'}

        # 智能匹配参数名
        task_params = script.get_params_config() or []
        if params and task_params:
            mapped_params = {}
            param_names = {p['name'] for p in task_params}
            for key, val in params.items():
                if key in param_names:
                    mapped_params[key] = val
                else:
                    key_lower = key.lower().replace('_', '').replace('-', '')
                    matched = False
                    for p in task_params:
                        p_name = p['name']
                        p_label = (p.get('label') or '').lower()
                        p_name_lower = p_name.lower().replace('_', '').replace('-', '')
                        if p_label and key.lower() == p_label:
                            mapped_params[p_name] = val
                            matched = True
                            break
                        if key_lower == p_name_lower:
                            mapped_params[p_name] = val
                            matched = True
                            break
                        if key_lower in p_name_lower or p_name_lower in key_lower:
                            mapped_params[p_name] = val
                            matched = True
                            break
                        if p_label and key_lower in p_label.replace('_', '').replace('-', ''):
                            mapped_params[p_name] = val
                            matched = True
                            break
                    if not matched:
                        mapped_params[key] = val
            params = mapped_params
            logger.info(f'Lookup参数匹配结果: 原始={args.get("params", {})}, 映射后={params}, 脚本参数={[p["name"] for p in task_params]}')
        elif not params and task_params:
            # AI没有传params，尝试从description中提取参数值
            logger.warning(f'Lookup未收到params参数, description={desc}, 脚本参数={[p["name"] for p in task_params]}')

        # 检查必填参数
        missing_required = []
        for p in task_params:
            if p.get('required') and p['name'] not in params:
                missing_required.append(p.get('label') or p['name'])

        if missing_required:
            return {
                'error': f'缺少必填参数：{", ".join(missing_required)}',
                'missing_required': missing_required,
                'action_type': 'lookup',
            }

        # 直接执行查询
        result = LookupService.execute_lookup(script.id, params, user_id)

        if result.get('success'):
            return {
                'action_type': 'lookup',
                'script_id': script.id,
                'script_name': script.name,
                'description': desc,
                'params': task_params,
                'params_values': params,
                'query_fields': result.get('columns', []),
                'results': result.get('results', []),
                'row_count': result.get('row_count', 0),
                'columns': result.get('columns', []),
                'confirm_message': f'查询完成：{script.name}',
                'show_all_fields': show_all_fields,
            }
        else:
            return {
                'action_type': 'lookup',
                'script_id': script.id,
                'script_name': script.name,
                'description': desc,
                'params': task_params,
                'params_values': params,
                'error': result.get('error_message', '查询执行失败'),
                'show_all_fields': show_all_fields,
            }

    @staticmethod
    def extract_params_from_message(message: str, param_configs: list) -> dict:
        """尝试从用户消息中提取参数值，作为AI未传params时的fallback"""
        if not message or not param_configs:
            return {}
        params = {}
        for p in param_configs:
            name = p['name']
            label = (p.get('label') or '').strip()
            # 构建搜索词列表
            search_terms = []
            if label:
                search_terms.append(label)
            search_terms.append(name)
            for term in search_terms:
                # 模式1: term=value, term：value, term: value
                match = re.search(rf'{re.escape(term)}\s*[=：:]\s*([^\s,，]+)', message, re.IGNORECASE)
                if match:
                    params[name] = match.group(1)
                    break
            if name not in params:
                # 模式2: 常见中文模式 "SN号 ABC123" "商户号12345"
                for term in search_terms:
                    match = re.search(rf'{re.escape(term)}\s*[号号码]?\s*[:：]?\s*([A-Za-z0-9_\-]+)', message, re.IGNORECASE)
                    if match and match.group(1).lower() not in ('的', '是', '有', '在', '了', '和', '不', '没'):
                        params[name] = match.group(1)
                        break
        return params

    @staticmethod
    def _normalize_neq_value(value: str) -> bool:
        """将非即不等于参数值标准化为布尔值
        
        注意：非即不等于参数中，is_checked=True 表示使用 = neq_value（包含该值），
        is_checked=False 表示使用 != neq_value（排除该值）。
        
        因此：
        - 用户说"排除/不要/不"等 → 想表达用 != 排除该值 → is_checked = False
        - 用户说"是/要/包含"等 → 想表达用 = 包含该值 → is_checked = True
        """
        if isinstance(value, bool):
            return value
        if not isinstance(value, str):
            value = str(value)
        v = value.strip().lower()
        if not v:
            return True  # 默认使用 = 运算符

        # 先检查明确的否定/排除短语（这些意味着用 != 排除该值 → is_checked=False）
        negative_phrases = ['不要排除', '不需排除', '不用排除', '不启用', '不应用',
                           '不使用不等于', '不', '否', '不是', '不要', '不需要',
                           '不用', '没有', 'no', 'false', '排除', '不包含','未',
                           '0']
        for phrase in negative_phrases:
            if phrase in v:
                return False

        # 肯定词列表（这些意味着用 = 包含该值 → is_checked=True）
        positive_phrases = ['是', '要', '需要', '启用', '开启', '包含', '使用',
                           'yes', 'true','1']
        for phrase in positive_phrases:
            if phrase in v:
                return True

        # 默认值
        return True

    @staticmethod
    def _tool_request_export(args: dict, user_id: int = None) -> dict:
        """处理导出请求 - 返回结构化信息供前端确认（含权限校验）"""
        from app.models.script import Script
        from app.models.user import User
        export_name = args.get('export_option_name', '')
        params = args.get('params', {})
        if isinstance(params, str):
            try:
                params = json.loads(params)
            except (json.JSONDecodeError, TypeError):
                params = {}
        if not isinstance(params, dict):
            params = {}
        desc = args.get('description', '')

        # 查找匹配的导出选项（优先精确匹配，模糊匹配仅作兜底）
        exact_match = False
        script = Script.query.filter_by(name=export_name, type='export').first()
        if script:
            exact_match = True
        else:
            # 尝试模糊匹配
            script = Script.query.filter(Script.name.like(f'%{export_name}%'), Script.type == 'export').first()

        if not script:
            return {'error': f'未找到名为"{export_name}"的导出选项', '_hint': '未找到匹配的导出选项。如果用户的请求无法通过现有导出任务完成，请主动询问用户是否要将此需求转化为工单交由人工处理（调用create_ticket工具）。'}

        # 权限校验
        if user_id:
            user = User.query.get(user_id)
            if user and not user.is_admin():
                allowed_ids = user.get_script_ids()
                if allowed_ids and script.id not in allowed_ids:
                    return {'error': f'你没有权限使用导出选项"{script.name}"'}

        script_params = script.get_params_config()
        # 标准化非即不等于参数值：将自然语言中的否定/肯定词转为布尔值
        for p in script_params:
            if p.get('enum_enabled') and p.get('enum_mode') == 'neq' and p['name'] in params:
                params[p['name']] = AiService._normalize_neq_value(params[p['name']])

        # 自动将未提供且支持 allow_all 的参数标记为"全部"
        all_checked = {}
        for p in script_params:
            if p.get('allow_all') and p['name'] not in params:
                # 构建前端 allChecked 的 key（导出执行时是参数名本身，非独立参数用脚本ID_参数名）
                all_checked[p['name']] = True

        required_params = [p for p in script_params if p.get('required') and p['name'] not in params and p['name'] not in all_checked]

        return {
            'action_type': 'export',
            'script_id': script.id,
            'script_name': script.name,
            'params': params,
            'all_checked': all_checked,
            'output_format': args.get('output_format', 'sheets'),
            'required_missing': [p['name'] for p in required_params],
            'description': desc,
            'confirm_message': f'AI 准备执行导出：{script.name}，参数：{json.dumps(params, ensure_ascii=False)}，输出格式：{args.get("output_format", "sheets")}',
            # 已精确确定任务且必填参数齐全 → 只读导出可直接执行，无需确认卡片
            '_determined': exact_match,
            '_auto_execute': exact_match and not required_params,
        }

    @staticmethod
    def _tool_request_query(args: dict, user_id: int = None) -> dict:
        """处理查询请求 - 返回结构化信息供前端确认（含权限校验）"""
        import os
        from flask import current_app
        from app.models.script import Script
        from app.models.user import User
        query_name = args.get('query_option_name', '')
        desc = args.get('description', '')

        exact_match = False
        script = Script.query.filter_by(name=query_name, type='query').first()
        if script:
            exact_match = True
        else:
            script = Script.query.filter(Script.name.like(f'%{query_name}%'), Script.type == 'query').first()

        if not script:
            return {'error': f'未找到名为"{query_name}"的查询选项', '_hint': '未找到匹配的查询选项。如果用户的请求无法通过现有查询任务完成，请主动询问用户是否要将此需求转化为工单交由人工处理（调用create_ticket工具）。'}

        # 权限校验
        if user_id:
            user = User.query.get(user_id)
            if user and not user.is_admin():
                allowed_ids = user.get_script_ids()
                if allowed_ids and script.id not in allowed_ids:
                    return {'error': f'你没有权限使用查询选项"{script.name}"'}

        # 校验 AI 传入的已上传文件路径（仅允许上传/输出目录内的表格文件）
        file_path = (args.get('file_path') or '').strip()
        resolved_file_path = ''
        file_columns = []
        file_row_count = 0
        if file_path:
            try:
                upload_root = os.path.realpath(current_app.config.get('UPLOAD_FOLDER') or './uploads')
                output_root = os.path.realpath(current_app.config.get('OUTPUT_FOLDER') or './outputs')
                resolved = os.path.realpath(file_path)
                within_allowed = any(
                    resolved == root or resolved.startswith(root + os.sep)
                    for root in (upload_root, output_root)
                )
                if within_allowed and os.path.isfile(resolved):
                    from app.utils.file_reader import get_table_summary
                    summary = get_table_summary(resolved)
                    resolved_file_path = resolved
                    file_columns = summary.get('columns', [])
                    file_row_count = summary.get('row_count', 0)
            except Exception as e:
                logger.warning(f'校验查询任务文件失败: {e}')

        return {
            'action_type': 'query',
            'script_id': script.id,
            'script_name': script.name,
            'description': desc,
            'primary_key': script.primary_key or '',
            'param_column': script.param_column or '',
            'new_sheet': script.new_sheet if script.new_sheet is not None else True,
            'query_fields': AiService._extract_select_columns(script.sql_text or ''),
            'file_path': resolved_file_path,
            'file_name': os.path.basename(resolved_file_path) if resolved_file_path else '',
            'file_columns': file_columns,
            'file_row_count': file_row_count,
            'confirm_message': f'AI 准备执行查询：{script.name}',
            '_determined': exact_match,
            # 已精确确定任务且已有可读取的表格文件 → 只读查询可直接执行，无需确认卡片
            '_auto_execute': exact_match and bool(resolved_file_path and file_columns),
        }

    # ============ 工具调用记忆 ============

    @staticmethod
    def record_tool_memory(user_id: int, intent: str, tool_name: str, tool_args: dict, agent_id: int = None):
        """记录成功的工具调用模式，供后续对话参考"""
        from app.models.tool_memory import ToolMemory
        from app import db
        try:
            # 查找是否已有相同意图+工具+Agent的记录
            query = ToolMemory.query.filter_by(
                user_id=user_id, intent=intent, tool_name=tool_name
            )
            if agent_id:
                query = query.filter_by(agent_id=agent_id)
            else:
                query = query.filter_by(agent_id=None)
            existing = query.first()
            if existing:
                existing.success_count += 1
                existing.last_used_at = datetime.utcnow()
                existing.tool_args = json.dumps(tool_args, ensure_ascii=False)
            else:
                memory = ToolMemory(
                    user_id=user_id,
                    agent_id=agent_id,
                    intent=intent,
                    tool_name=tool_name,
                    tool_args=json.dumps(tool_args, ensure_ascii=False),
                    success_count=1,
                )
                db.session.add(memory)
            db.session.commit()
        except Exception as e:
            logger.warning(f'记录工具调用记忆失败: {e}')
            try:
                db.session.rollback()
            except:
                pass

    @staticmethod
    def get_tool_memories(user_id: int, limit: int = 20, agent_id: int = None) -> list:
        """获取用户的工具调用记忆，按成功次数和使用时间排序，按agent_id筛选"""
        from app.models.tool_memory import ToolMemory
        try:
            query = ToolMemory.query.filter_by(user_id=user_id)
            if agent_id:
                query = query.filter(
                    (ToolMemory.agent_id == agent_id)
                )
            memories = query.order_by(ToolMemory.success_count.desc(), ToolMemory.last_used_at.desc())\
                .limit(limit).all()
            return memories
        except Exception:
            return []

    @staticmethod
    def build_memory_context(user_id: int, agent_id: int = None) -> str:
        """构建工具调用记忆上下文，注入到系统提示词中，按agent_id筛选。限制5条避免token膨胀。"""
        memories = AiService.get_tool_memories(user_id, limit=5, agent_id=agent_id)
        if not memories:
            return ''

        lines = ['\n## 用户操作记忆（参考这些模式调用工具）']
        for m in memories:
            args_str = m.tool_args or '{}'
            # 精简：意图截断50字符，参数截断80字符
            intent_short = (m.intent[:50] + '...') if len(m.intent) > 50 else m.intent
            args_short = (args_str[:80] + '...') if len(args_str) > 80 else args_str
            lines.append(f'- "{intent_short}" → {m.tool_name}({args_short}) [×{m.success_count}]')
        return '\n'.join(lines)

    @staticmethod
    def _get_default_config():
        """获取默认AI配置，用于内部调用"""
        from app.models.ai_config import AiConfig
        config = AiConfig.query.filter_by(is_default=True, is_active=True).first()
        if not config:
            config = AiConfig.query.filter_by(is_active=True).first()
        return config

    @staticmethod
    def build_agent_memory_context(user_id: int, agent_id: int) -> str:
        """构建Agent记忆上下文，注入到系统提示词中。限制10条避免token膨胀。"""
        from app.models.agent_memory import AgentMemory

        memories = AgentMemory.query.filter_by(
            user_id=user_id, agent_id=agent_id, is_active=True
        ).order_by(AgentMemory.created_at.desc()).limit(10).all()

        if not memories:
            return ''

        lines = ['\n## 用户特别要求（必须遵守）']
        for m in memories:
            type_label = {'rule': '规则', 'preference': '偏好', 'fact': '事实'}.get(m.memory_type, '规则')
            # 内容截断200字符，保留关键信息不失真
            content_short = (m.content[:200] + '...') if len(m.content) > 200 else m.content
            lines.append(f'- [{type_label}] {content_short}')
        return '\n'.join(lines)

    @staticmethod
    def extract_and_save_memory(user_id: int, agent_id: int, user_message: str, ai_response: str, chat_id: int = None):
        """从对话中提取用户特别要求和偏好，保存为Agent记忆"""
        from app.models.agent_memory import AgentMemory
        from app import db

        if not agent_id or not user_message:
            return

        # 只分析用户消息较长的对话（短消息不太可能包含规则）
        if len(user_message) < 10:
            return

        # 检查是否包含规则性语言
        rule_indicators = [
            '不要', '别', '必须', '一定', '每次', '总是', '永远', '记住', '记得',
            '以后', '以后都', '下次', '以后请', '请务必', '千万', '务必',
            '不要再用', '不要再', '别再', '不要每次', '不要总是',
            '我喜欢', '我不喜欢', '我希望', '我习惯', '我偏好', '我更',
            '默认', '一般', '通常', '按照', '按我', '用我',
            '格式', '输出格式', '回答方式', '回复方式', '用中文', '用英文',
            '不要解释', '直接给', '只给', '简洁', '详细',
        ]

        has_rule_intent = any(indicator in user_message for indicator in rule_indicators)
        if not has_rule_intent:
            return

        try:
            # 获取已有记忆，避免重复
            existing_memories = AgentMemory.query.filter_by(
                user_id=user_id, agent_id=agent_id, is_active=True
            ).all()
            existing_contents = [m.content for m in existing_memories]

            # 用AI提取规则
            config = AiService._get_default_config()
            if not config:
                return

            existing_context = ''
            if existing_contents:
                existing_context = '\n已有记忆（避免重复提取）：\n' + '\n'.join(f'- {c}' for c in existing_contents)

            extract_prompt = f"""分析以下用户消息，提取用户表达的特别要求、偏好或规则。
只提取明确的、可持久化的要求，不要提取一次性指令或与当前具体任务相关的临时指令。
{existing_context}

用户消息：{user_message}
AI回复：{ai_response[:500] if ai_response else ''}

请以JSON格式返回提取结果，格式为：
{{"memories": [{{"type": "rule/preference/fact", "content": "简明的规则描述"}}]}}

如果没有可提取的规则，返回：{{"memories": []}}
只返回JSON，不要其他内容。"""

            messages = [
                {'role': 'system', 'content': '你是一个规则提取助手，从用户消息中提取持久化的偏好和规则。只返回JSON。'},
                {'role': 'user', 'content': extract_prompt}
            ]

            result, _, _, _, _, _ = AiService.chat(config, messages)
            if not result:
                return

            # 解析结果
            result = result.strip()
            if result.startswith('```'):
                result = re.sub(r'^```\w*\n?', '', result)
                result = re.sub(r'\n?```$', '', result)

            data = json.loads(result)
            memories = data.get('memories', [])

            for mem in memories:
                content = mem.get('content', '').strip()
                mem_type = mem.get('type', 'rule')

                if not content or len(content) < 5:
                    continue

                # 检查是否与已有记忆重复（简单相似度检查）
                is_duplicate = False
                for existing in existing_contents:
                    # 如果新内容和已有内容有高度重叠，跳过
                    overlap = sum(1 for w in content if w in existing)
                    if overlap / max(len(content), 1) > 0.7:
                        is_duplicate = True
                        break

                if not is_duplicate:
                    memory = AgentMemory(
                        user_id=user_id,
                        agent_id=agent_id,
                        memory_type=mem_type,
                        content=content,
                        source='auto',
                        chat_id=chat_id,
                    )
                    db.session.add(memory)
                    existing_contents.append(content)

            db.session.commit()
            logger.info(f'为用户{user_id}的Agent{agent_id}提取了{len(memories)}条记忆')

        except Exception as e:
            logger.warning(f'提取Agent记忆失败: {e}')
            try:
                db.session.rollback()
            except Exception:
                pass

    @staticmethod
    def _tool_request_profit_share(args: dict, user_id: int = None) -> dict:
        """处理分润导出请求：解析参数、校验、解析数据库连接，返回确认信息给前端"""
        from app.services.profit_share_service import ProfitShareService
        from app.models.user import User

        org_no = (args.get('org_no') or '').strip()
        start_time = (args.get('start_time') or '').strip()
        end_time = (args.get('end_time') or '').strip()
        database_name = (args.get('database_name') or '').strip()
        description = (args.get('description') or '').strip()

        # 参数校验
        missing = []
        if not org_no:
            missing.append('代理商编号(org_no)')
        if not start_time:
            missing.append('开始时间(start_time)')
        if not end_time:
            missing.append('结束时间(end_time)')
        if missing:
            return {
                'error': f'缺少必要参数: {", ".join(missing)}',
                'action_type': 'profit_share',
                'missing_params': missing,
            }

        # 权限校验：分润导出仅管理员可用
        if user_id:
            user = User.query.get(user_id)
            if user and not user.is_admin():
                return {
                    'error': '分润导出仅超级管理员可用，请联系管理员',
                    'action_type': 'profit_share',
                }

        # 解析数据库连接
        database_connection_id = None
        database_display_name = '融聚商户通(海科)'
        try:
            conn = ProfitShareService.find_database_connection(None)
            if conn:
                database_connection_id = conn.id
                database_display_name = conn.name
        except Exception as e:
            logger.warning(f'解析分润数据库连接失败: {e}')

        return {
            'action_type': 'profit_share',
            'org_no': org_no,
            'start_time': start_time,
            'end_time': end_time,
            'database_connection_id': database_connection_id,
            'database_name': database_display_name,
            'description': description or f'代理商 {org_no} 分润导出 {start_time} ~ {end_time}',
            'confirm_message': f'即将执行分润导出：\n• 代理商编号：{org_no}\n• 交易时间：{start_time} ~ {end_time}\n• 数据库：{database_display_name}\n\n系统将逐笔订单计算各级代理分润并导出 Excel。',
        }

    @staticmethod
    def _tool_list_pay_channels(args: dict, user_id: int = None) -> dict:
        """列出所有代付提现渠道及其配置"""
        from app.services import pay_service
        try:
            rows = pay_service.load_channels()
            channels = []
            for r in rows:
                cfg = pay_service.get_config(r['channel'])
                channels.append({
                    'channel': r['channel'],
                    'name': r['name'],
                    'interface_types': r.get('interface_types', []),
                    'real_time': r.get('real_time', False),
                    'execute_types': r.get('execute_types', []),
                    'has_config': cfg is not None,
                    'config_status': '已配置' if cfg else '未配置',
                })
            return {
                'action_type': 'list_pay_channels',
                'channels': channels,
                'total': len(channels),
            }
        except Exception as e:
            logger.exception('列出代付渠道失败')
            return {'error': f'获取代付渠道失败: {str(e)}'}

    @staticmethod
    def _tool_request_pay_withdraw(args: dict, user_id: int = None) -> dict:
        """处理代付提现请求：校验参数、返回确认信息"""
        from app.services import pay_service
        from app.models.user import User

        channel = (args.get('channel') or '').strip()
        interface_type = (args.get('interface_type') or '').strip()
        environment = (args.get('environment') or 'test').strip()
        file_path = (args.get('file_path') or '').strip()
        sheet_index = int(args.get('sheet_index', 0))
        real_time = (args.get('real_time') or '是').strip()
        execute_type = (args.get('execute_type') or '创建代付').strip()
        description = (args.get('description') or '').strip()

        missing = []
        if not channel:
            missing.append('渠道(channel)')
        if not interface_type:
            missing.append('接口类型(interface_type)')
        if not file_path:
            missing.append('Excel文件(file_path)')
        if missing:
            return {
                'error': f'缺少必要参数: {", ".join(missing)}',
                'action_type': 'pay_withdraw',
                'missing_params': missing,
                'ask_user': '请提供以下信息: ' + '、'.join(missing),
            }

        if user_id:
            user = User.query.get(user_id)
            if user and not user.is_admin():
                return {
                    'error': '代付提现仅管理员可用，请联系管理员',
                    'action_type': 'pay_withdraw',
                }

        if environment == 'pro':
            pass

        cfg = pay_service.get_config(channel)
        if not cfg:
            return {
                'error': f'渠道 {channel} 未配置，请先在系统配置中完成代付配置',
                'action_type': 'pay_withdraw',
            }

        try:
            sheets_info = pay_service.get_sheets_info(file_path)
        except Exception as e:
            return {
                'error': f'无法读取Excel文件: {str(e)}',
                'action_type': 'pay_withdraw',
            }

        if not sheets_info:
            return {
                'error': 'Excel文件中未找到任何工作表',
                'action_type': 'pay_withdraw',
            }

        if sheet_index >= len(sheets_info):
            return {
                'error': f'工作表索引 {sheet_index} 超出范围，文件共有 {len(sheets_info)} 个工作表（0~{len(sheets_info)-1}）',
                'action_type': 'pay_withdraw',
                'sheets': sheets_info,
            }

        selected_sheet = sheets_info[sheet_index]
        env_label = '生产' if environment == 'pro' else '测试'
        channel_name_map = {'helipay': '合利宝', 'dianyin': '电银', 'lepass': '乐商通PLUS', 'kls': '快乐刷'}
        channel_name = channel_name_map.get(channel, channel)

        confirm_lines = [
            f'即将执行代付提现操作：',
            f'• 渠道：{channel_name}({channel})',
            f'• 接口类型：{interface_type}',
            f'• 环境：{env_label}',
            f'• 工作表：{selected_sheet["name"]}（{selected_sheet["row_count"]} 行数据）',
        ]
        if channel == 'kls':
            confirm_lines.append(f'• 实时代付：{real_time}')
            if interface_type == '代付' and real_time == '否':
                confirm_lines.append(f'• 跑批步骤：{execute_type}')

        if environment == 'pro':
            confirm_lines.append('')
            confirm_lines.append('⚠️ 生产环境，将真实执行代付操作，请确认后执行。')

        return {
            'action_type': 'pay_withdraw',
            'channel': channel,
            'channel_name': channel_name,
            'interface_type': interface_type,
            'environment': environment,
            'file_path': file_path,
            'sheet_index': sheet_index,
            'sheet_name': selected_sheet['name'],
            'sheet_row_count': selected_sheet['row_count'],
            'sheets': sheets_info,
            'real_time': real_time,
            'execute_type': execute_type,
            'description': description or f'{channel_name} {interface_type}（{selected_sheet["name"]}）',
            'confirm_message': '\n'.join(confirm_lines),
        }

    @staticmethod
    def _tool_create_ticket(args: dict, user_id: int = None) -> dict:
        """处理创建工单请求：解析参数、校验指派人/AI Agent、创建工单

        场景：
          1. 用户直接要求创建工单
          2. AI无法完成用户任务时，征得用户同意后将任务转化为工单
          3. 缺失指派人信息时返回询问提示，由AI在回复中向用户询问
        """
        from app.models.user import User
        from app.models.business_system import BusinessSystem
        from app.models.ai_agent import AiAgent
        from app.routes.ticket_routes import create_ticket_from_ai

        title = (args.get('title') or '').strip()
        content = (args.get('content') or '').strip()
        assignee_type = (args.get('assignee_type') or '').strip().lower()
        assignee_name = (args.get('assignee_name') or '').strip()
        business_system_name = (args.get('business_system_name') or '').strip()
        description = (args.get('description') or '').strip()

        # 基础参数校验：合并缺失项一次性询问用户，避免多轮对话
        missing_params = []
        ask_messages = []
        if not title:
            missing_params.append('title')
            ask_messages.append('请提供工单标题（简明扼要概括问题，不超过50字）')
        if not content:
            missing_params.append('content')
            ask_messages.append('请详细描述工单内容（问题或需求）')
        # 指派对象必须由用户明确指定，不能默认
        if not assignee_type:
            missing_params.append('assignee_type')
            ask_messages.append('请问这个工单要指派给谁？可以指派给具体的人（请提供用户名或姓名），也可以指派给AI自动处理（回复"指派给AI"）')
        # 涉及的业务系统也必须由用户明确指定（包括明确表示"不涉及"）
        if not business_system_name:
            missing_params.append('business_system_name')
            ask_messages.append('请问这个工单涉及哪个业务系统？如不涉及任何系统请回复"不涉及"')

        if missing_params:
            return {
                'error': '缺少必要参数，需要向用户询问',
                'action_type': 'create_ticket',
                'missing_params': missing_params,
                'ask_user': '\n'.join(ask_messages),
            }

        if assignee_type not in ('user', 'ai'):
            return {
                'error': "指派类型只能为 'user' 或 'ai'",
                'action_type': 'create_ticket',
                'missing_params': ['assignee_type'],
                'ask_user': '请明确指派类型：指派给具体人请回复"指派给某人"，指派给AI请回复"指派给AI"',
            }

        # 必须有提交人
        if not user_id:
            return {
                'error': '无法识别当前用户，不能创建工单',
                'action_type': 'create_ticket',
            }

        assignee_id = None
        assignee_agent_id = None
        assignee_display = None

        if assignee_type == 'user':
            # 指派给具体用户：必须有 assignee_name
            if not assignee_name:
                return {
                    'error': '指派给具体用户时必须提供指派人姓名或用户名',
                    'action_type': 'create_ticket',
                    'missing_params': ['assignee_name'],
                    'ask_user': '请告知要将工单指派给谁（可提供用户名或姓名）',
                }

            # 按 username 精确匹配，其次按 display_name 匹配
            user = User.query.filter_by(username=assignee_name, is_active=True).first()
            if not user:
                user = User.query.filter_by(display_name=assignee_name, is_active=True).first()
            if not user:
                # 模糊匹配 display_name
                user = User.query.filter(
                    User.display_name.like(f'%{assignee_name}%'),
                    User.is_active.is_(True),
                ).first()

            if not user:
                return {
                    'error': f'未找到匹配的指派人: {assignee_name}',
                    'action_type': 'create_ticket',
                    'missing_params': ['assignee_name'],
                    'ask_user': f'未找到用户"{assignee_name}"，请确认指派人的用户名或姓名后重新告知',
                }

            assignee_id = user.id
            assignee_display = user.display_name or user.username
        else:
            # 指派给AI：可选 assignee_name 匹配 Agent 名称，未指定则用默认 Agent
            # 权限校验：普通用户无切换权限或不在授权范围内的Agent会被忽略，降级用默认
            creator_user = User.query.get(user_id) if user_id else None
            creator_can_switch = creator_user.can_switch_agent() if creator_user else True

            if assignee_name:
                agent = AiAgent.query.filter(
                    AiAgent.name.like(f'%{assignee_name}%'),
                    AiAgent.is_active.is_(True),
                ).first()
                if agent:
                    # 普通用户校验授权范围
                    if creator_user and not creator_user.is_admin():
                        if not creator_can_switch or not creator_user.can_use_agent(agent.id):
                            # 无权限使用该Agent，忽略并降级用默认
                            agent = None
                    if agent:
                        assignee_agent_id = agent.id
                        assignee_display = agent.name
            if not assignee_agent_id:
                agent = AiAgent.query.filter_by(is_active=True, is_default=True).first()
                if not agent:
                    agent = AiAgent.query.filter_by(is_active=True).first()
                if not agent:
                    return {
                        'error': '未找到可用的AI Agent，无法指派给AI',
                        'action_type': 'create_ticket',
                        'ask_user': '当前系统未配置可用的AI Agent，请改为指派给具体的人',
                    }
                assignee_agent_id = agent.id
                assignee_display = agent.name

        # 匹配业务系统
        business_system_id = None
        business_system_display = None
        # 用户明确表示不涉及业务系统的关键词
        no_system_keywords = {'无', '不涉及', '不需要', '没有', 'none', 'n/a', '不关联', '暂无', '无系统'}
        if business_system_name and business_system_name.lower() not in no_system_keywords:
            bs = BusinessSystem.query.filter(
                BusinessSystem.name.like(f'%{business_system_name}%')
            ).first()
            if bs:
                business_system_id = bs.id
                business_system_display = bs.name
            else:
                # 用户提供了系统名称但匹配不到，记录原始值供前端展示
                business_system_display = business_system_name

        # 创建工单
        try:
            ticket = create_ticket_from_ai(
                title=title,
                content=content,
                assignee_type=assignee_type,
                assignee_id=assignee_id,
                assignee_agent_id=assignee_agent_id,
                business_system_id=business_system_id,
                created_by=user_id,
            )
        except Exception as e:
            logger.exception('AI创建工单失败')
            return {
                'error': f'创建工单失败: {str(e)}',
                'action_type': 'create_ticket',
            }

        if not ticket:
            return {
                'error': '创建工单失败',
                'action_type': 'create_ticket',
            }

        # 构造返回结果（供前端渲染工单卡片）
        result = {
            'action_type': 'create_ticket',
            'ticket_id': ticket.id,
            'ticket_no': ticket.ticket_no,
            'title': ticket.title,
            'content': ticket.content or '',
            'assignee_type': ticket.assignee_type,
            'assignee_name': assignee_display,
            'business_system_name': business_system_display,
            'status': ticket.status,
            'status_label': '已提交',
            'created_at': ticket.created_at.strftime('%Y-%m-%d %H:%M:%S') if ticket.created_at else None,
        }

        if assignee_type == 'ai':
            result['confirm_message'] = (
                f'工单已创建并指派给AI（{assignee_display}），AI正在处理中。\n'
                f'• 工单编号：{ticket.ticket_no}\n'
                f'• 标题：{ticket.title}\n'
                f'• 状态：处理中\n\n'
                f'AI处理完成后会自动更新工单状态，请稍后在工单管理页面查看结果。'
            )
        else:
            result['confirm_message'] = (
                f'工单已创建并指派给 {assignee_display}。\n'
                f'• 工单编号：{ticket.ticket_no}\n'
                f'• 标题：{ticket.title}\n'
                f'• 状态：已提交\n\n'
                f'指派人会在工单管理页面收到通知。'
            )

        return result

    @staticmethod
    def _tool_save_skill(args: dict, user_id: int = None, agent_id: int = None) -> dict:
        """保存用户要求的SKILLS/规则（带Agent作用域归属）"""
        from app.models.ai_skill import AiSkill
        from app import db
        
        name = args.get('name', '')
        category = args.get('category', '规则')
        description = args.get('description', '')
        content = args.get('content', '')
        
        if not name or not content:
            return {'error': '技能名称和内容不能为空'}
        
        if not user_id:
            return {'error': '未登录用户无法保存技能'}
        
        try:
            # 检查是否已存在同名技能（同一用户、同一Agent作用域）
            existing = AiSkill.query.filter_by(
                user_id=user_id,
                name=name,
                skill_type='user',
                agent_id=agent_id
            ).first()
            
            if existing:
                # 更新现有技能
                existing.category = category
                existing.description = description
                existing.content = content
                skill_id = existing.id
                action = 'updated'
            else:
                # 创建新技能
                skill = AiSkill(
                    name=name,
                    skill_type='user',
                    category=category,
                    description=description,
                    content=content,
                    user_id=user_id,
                    agent_id=agent_id,
                    source='chat',
                    is_active=True,
                )
                db.session.add(skill)
                db.session.flush()
                skill_id = skill.id
                action = 'created'
            
            db.session.commit()
            logger.info(f'技能{action}: id={skill_id}, name={name}, user_id={user_id}')
            return {
                'success': True,
                'skill_id': skill_id,
                'action': action,
                'message': f'技能「{name}」已{action}，下次对话时会自动生效'
            }
        except Exception as e:
            db.session.rollback()
            logger.error(f'保存技能失败: {e}')
            return {'error': f'保存技能失败: {str(e)}'}

    @staticmethod
    def _tool_send_email(args: dict, user_id: int = None) -> dict:
        """发送邮件通知"""
        import os
        from app.models.system_config import SystemConfig
        
        to_emails = args.get('to_emails', '').strip()
        subject = args.get('subject', '').strip()
        body = args.get('body', '').strip()
        content_type = args.get('content_type', 'text')
        attachment_path = args.get('attachment_path', '').strip()
        attachment_name = args.get('attachment_name', '').strip()
        
        if not to_emails:
            return {'error': '收件人邮箱不能为空'}
        if not subject and not body:
            return {'error': '邮件主题和正文至少填一项'}
        
        # 解析收件人列表
        email_list = [e.strip() for e in to_emails.replace('，', ',').split(',') if e.strip()]
        if not email_list:
            return {'error': '收件人邮箱格式错误'}
        
        # 获取SMTP配置
        def _get_config(key):
            config = SystemConfig.query.filter_by(config_key=key).first()
            return config.config_value if config and config.config_value else ''
        
        def _get_encrypted_config(key):
            config = SystemConfig.query.filter_by(config_key=key).first()
            return config.get_encrypted_value() if config else ''
        
        smtp_host = _get_config(SystemConfig.EMAIL_SMTP_HOST)
        smtp_port = _get_config(SystemConfig.EMAIL_SMTP_PORT)
        smtp_user = _get_config(SystemConfig.EMAIL_SMTP_USER)
        smtp_password = _get_encrypted_config(SystemConfig.EMAIL_SMTP_PASSWORD)
        smtp_ssl = _get_config(SystemConfig.EMAIL_SMTP_SSL)
        from_name = _get_config(SystemConfig.EMAIL_FROM_NAME) or 'Excel Database Query'
        from_address = _get_config(SystemConfig.EMAIL_FROM_ADDRESS) or smtp_user
        
        if not smtp_host:
            return {'error': 'SMTP主机未配置，请在系统配置中设置'}
        if not smtp_user:
            return {'error': 'SMTP用户未配置，请在系统配置中设置'}
        if not smtp_password:
            return {'error': 'SMTP密码未配置，请在系统配置中设置'}
        
        try:
            import smtplib
            from email.mime.text import MIMEText
            from email.mime.multipart import MIMEMultipart
            from email.mime.base import MIMEBase
            from email import encoders
            from email.utils import formataddr, formatdate, make_msgid
            
            port = int(smtp_port) if smtp_port else 465
            use_ssl = smtp_ssl.lower() in ('true', '1', 'yes') if smtp_ssl else True
            
            # 构建邮件
            msg = MIMEMultipart()
            msg['From'] = formataddr((from_name, from_address))
            msg['To'] = ', '.join(email_list)
            msg['Subject'] = subject
            msg['Date'] = formatdate(localtime=True)
            msg['Message-ID'] = make_msgid()
            
            # 添加正文
            if content_type == 'html':
                msg.attach(MIMEText(body, 'html', 'utf-8'))
            else:
                msg.attach(MIMEText(body, 'plain', 'utf-8'))
            
            # 添加附件
            if attachment_path:
                # 安全限制：仅允许挂载输出目录内的文件，防止服务器任意文件被邮件外发
                from flask import current_app
                allowed_root = os.path.realpath(current_app.config.get('OUTPUT_FOLDER') or './outputs')
                real_path = os.path.realpath(attachment_path)
                if real_path != allowed_root and not real_path.startswith(allowed_root + os.sep):
                    return {'error': '附件文件不在允许的输出目录内，仅支持挂载导出/查询输出目录中的文件'}
                if not os.path.exists(attachment_path):
                    return {'error': f'附件文件不存在: {attachment_path}'}
                
                filename = attachment_name or os.path.basename(attachment_path)
                with open(attachment_path, 'rb') as f:
                    part = MIMEBase('application', 'octet-stream')
                    part.set_payload(f.read())
                    encoders.encode_base64(part)
                    part.add_header('Content-Disposition', f'attachment; filename="{filename}"')
                    msg.attach(part)
            
            # 发送邮件
            if use_ssl:
                server = smtplib.SMTP_SSL(smtp_host, port, timeout=30)
            else:
                server = smtplib.SMTP(smtp_host, port, timeout=30)
                server.starttls()
            
            server.login(smtp_user, smtp_password)
            server.sendmail(from_address, email_list, msg.as_string())
            server.quit()
            
            logger.info(f'邮件发送成功: to={email_list}, subject={subject}')
            return {
                'success': True,
                'to_emails': email_list,
                'subject': subject,
                'message': f'邮件已成功发送给 {len(email_list)} 个收件人'
            }
        except Exception as e:
            logger.error(f'邮件发送失败: {e}')
            return {'error': f'邮件发送失败: {str(e)}'}

    @staticmethod
    def _tool_create_file(args: dict, user_id: int = None) -> dict:
        """把对话内容生成为可下载的真实文件"""
        from app.services.file_generation_service import create_file

        filename = (args.get('filename') or '').strip()
        if not filename:
            return {'error': '请提供 filename（含扩展名的目标文件名）'}
        try:
            result = create_file(
                filename=filename,
                content=args.get('content'),
                sheets=args.get('sheets'),
                title=args.get('title'),
                fmt=args.get('format'),
            )
        except Exception as e:
            logger.error(f'生成文件失败: {e}', exc_info=True)
            return {'error': f'生成文件失败: {str(e)}'}
        if result.get('error'):
            return result
        logger.info(f'AI 生成文件成功: {result.get("file_path")} (user_id={user_id})')
        return result

    @staticmethod
    def _tool_generate_image(args: dict, user_id: int = None) -> dict:
        """调用已配置的图片生成模型生成图片文件"""
        from app.services.file_generation_service import generate_image

        prompt = (args.get('prompt') or '').strip()
        if not prompt:
            return {'error': '请提供 prompt（图片描述）'}
        try:
            result = generate_image(
                prompt=prompt,
                size=(args.get('size') or '').strip() or None,
                model=(args.get('model') or '').strip() or None,
                filename=(args.get('filename') or '').strip() or None,
            )
        except Exception as e:
            logger.error(f'生成图片失败: {e}', exc_info=True)
            return {'error': f'生成图片失败: {str(e)}'}
        if result.get('error'):
            return result
        logger.info(f'AI 生成图片成功: {result.get("file_path")} (user_id={user_id})')
        return result

    # 工作流节点配置字段说明（供AI构图参考）
    WORKFLOW_NODE_CONFIG_HELP = {
        'start': '无需配置，输出运行入参 inputs',
        'query': {'script_ids': '[脚本ID]', 'input_file': 'Excel参数文件的服务器路径',
                  'database_ids': '[数据库ID]', 'param_values': '{参数名: 值}',
                  'param_column': '参数列名', 'merge_strategy': 'concat 或 priority'},
        'export': {'script_ids': '[脚本ID]', 'param_values': '{参数名: 值}',
                   'output_format': 'sheets 或 zip'},
        'system_task': {'system_task_id': '系统任务ID', 'param_values': '{参数名: 值}',
                        'database_id': '数据库ID'},
        'script': {'script_id': '要执行的 SQL 脚本ID（脚本库中任意类型，见 scripts 列表）',
                   'param_values': '{参数名: 值}，支持模板；列表参数会按 IN 展开',
                   'input_file': '仅 query 类型：Excel 参数文件路径（可含模板）',
                   'database_ids': '仅 query/system 类型：指定数据库连接ID列表，留空用脚本自身配置',
                   'param_column': '仅 query 类型：参数列名，默认参数名',
                   'merge_strategy': '仅 query 类型：append/merge/replace，默认 append',
                   'output_format': '仅 export 类型：sheets 或 zip，默认沿用脚本配置',
                   '说明': '按脚本自身类型调用原服务：query 查询、export 导出、lookup 信息查询、system 执行 SQL（DML/DDL）'},
        'lookup': {'script_id': '信息查询脚本ID', 'param_values': '{参数名: 值}'},
        'ai': {'agent_id': '可选，执行该节点的智能Agent ID（可用Agent见 agents 列表）',
               'capability': 'auto 自动判断 / email 发送邮件 / log_query 查询分析日志 / file_generate 生成文件 / summary 总结 / custom 自定义',
               'instruction': '白话文任务指令（可含模板），是该节点要完成的自然语言任务',
               'include_context': '是否注入流程上下文，默认true',
               'context_limit': '注入上下文的字符上限，默认6000',
               'max_rounds': '工具调用最大轮次，默认5，最大10',
               'log_type': '仅 capability=log_query：operation 或 login',
               'keyword': '仅 capability=log_query：用户名关键词',
               'action': '仅 capability=log_query：操作动作',
               'limit': '仅 capability=log_query：日志条数，默认50，最多500',
               'output': '输出 content（AI结论文本），可被后续节点用 {{节点ID.content}} 引用'},
        'email': '（已归并为 ai 节点，仅兼容旧流程）收件人 to、主题 subject、正文 content',
        'log_query': '（已归并为 ai 节点，仅兼容旧流程）日志类型 log_type、keyword、action、limit',
        'file_generate': '（已归并为 ai 节点，仅兼容旧流程）filename、content、title、fmt',
        'approval': {'mode': 'manual 或 ai', 'approvers': '[审批人用户ID]',
                     'message': '审批说明（可含模板）', 'ai_instruction': 'AI督查员的审批要求'},
        'condition': {'expression': '如 lookup1.row_count > 0，支持 > < >= <= == != contains 与 and/or'},
        'delay': {'seconds': '延时秒数，最大300'},
        'end': {'message': '结束说明（可含模板）'},
    }

    @staticmethod
    def _tool_list_workflow_resources(args: dict, user_id: int = None) -> dict:
        """返回工作流编排可用的节点类型、配置说明与资源清单"""
        from app.services import workflow_service

        keyword = (args.get('keyword') or '').strip().lower()
        caps = workflow_service.get_capabilities()
        scripts = caps.get('scripts') or []

        # 按用户权限过滤脚本
        if user_id:
            from app.models.user import User
            user = User.query.get(user_id)
            if user and not user.is_admin():
                allowed = set(user.get_script_ids())
                scripts = [s for s in scripts if s.get('id') in allowed]

        def _matched(name, desc=''):
            return not keyword or keyword in (name or '').lower() or keyword in (desc or '').lower()

        items = []
        for s in scripts:
            if not _matched(s.get('name')):
                continue
            params = []
            for p in s.get('params_config') or []:
                if isinstance(p, dict):
                    params.append({
                        'name': p.get('name'),
                        'label': p.get('label') or p.get('name'),
                        'required': bool(p.get('required')),
                    })
            items.append({
                'id': s.get('id'),
                'name': s.get('name'),
                'type': s.get('type'),
                'tag': s.get('tag') or '',
                'params': params,
                'database_ids': s.get('database_ids') or [],
            })

        system_tasks = [t for t in (caps.get('system_tasks') or []) if _matched(t.get('name'))]

        return {
            'scripts': items,
            'total_scripts': len(items),
            'databases': caps.get('databases') or [],
            'system_tasks': system_tasks,
            'approvers': caps.get('approvers') or [],
            'agents': caps.get('agents') or [],
            'node_types': caps.get('node_types') or [],
            'node_config_help': AiService.WORKFLOW_NODE_CONFIG_HELP,
            'template_syntax': '用 {{节点ID.字段}} 引用节点输出，用 {{inputs.变量名}} 引用运行入参；节点输出默认写入与节点ID同名的上下文键，可用 output_key 覆盖。',
            'edge_branches': {'condition': ['true', 'false'], 'approval': ['approved', 'rejected'],
                              '任意节点失败': ['fail'], '普通连线': ['default']},
            'loop_help': '业务任务节点（query/export/system_task/script/lookup/ai）支持自循环，在 config.loop 中配置：'
                         '{"enabled": true, "max_times": 3, "exit_condition": "节点ID.字段 > 0", "interval": 0}。'
                         '节点执行完成后判断跳出条件：为真或达到最大次数（1-100）后继续后续节点，否则重复执行本节点；interval 为每次间隔秒数（0-60）。',
        }

    @staticmethod
    def _tool_create_workflow(args: dict, user_id: int = None) -> dict:
        """根据AI生成的节点与连线创建混合工作流"""
        from app import db
        from app.services import workflow_service
        from app.services.workflow_service import NODE_TYPE_LABELS

        name = (args.get('name') or '').strip()
        if not name:
            return {'error': '请提供工作流名称 name'}
        raw_nodes = args.get('nodes')
        if not isinstance(raw_nodes, list) or not raw_nodes:
            return {'error': '请提供 nodes 节点列表'}

        warnings = []
        nodes = []
        used_ids = set()
        explicit_pos = {}
        counters = {}

        for idx, raw in enumerate(raw_nodes):
            if not isinstance(raw, dict):
                warnings.append(f'第 {idx + 1} 个节点格式不正确，已忽略')
                continue
            node_type = (raw.get('type') or '').strip()
            if node_type not in NODE_TYPE_LABELS:
                warnings.append(f'节点类型 "{node_type}" 不支持，已忽略')
                continue
            node_id = (raw.get('id') or '').strip()
            if not node_id or node_id in used_ids:
                counters[node_type] = counters.get(node_type, 0) + 1
                node_id = f'{node_type}_{counters[node_type]}'
                while node_id in used_ids:
                    counters[node_type] += 1
                    node_id = f'{node_type}_{counters[node_type]}'
            used_ids.add(node_id)
            node = {
                'id': node_id,
                'type': node_type,
                'name': (raw.get('name') or '').strip() or NODE_TYPE_LABELS[node_type],
                'config': raw.get('config') if isinstance(raw.get('config'), dict) else {},
            }
            if raw.get('output_key'):
                node['output_key'] = str(raw['output_key']).strip()
            if isinstance(raw.get('x'), (int, float)) and isinstance(raw.get('y'), (int, float)):
                node['x'] = int(raw['x'])
                node['y'] = int(raw['y'])
                explicit_pos[node_id] = True
            nodes.append(node)

        if not nodes:
            return {'error': '没有可用的节点，请检查 type 是否为支持的节点类型'}
        if not any(n['type'] == 'start' for n in nodes):
            first_target = next((n for n in nodes if n['type'] != 'end'), nodes[0])
            start_node = {'id': 'start_1', 'type': 'start', 'name': '开始', 'config': {}}
            while start_node['id'] in used_ids:
                start_node['id'] += '_1'
            nodes.insert(0, start_node)
            used_ids.add(start_node['id'])
            warnings.append(f'缺少开始节点，已自动添加并连接「{first_target["name"]}」')

        # 补全缺失坐标（网格排版）
        auto_idx = 0
        for node in nodes:
            if node['id'] in explicit_pos:
                continue
            node['x'] = 80 + (auto_idx % 4) * 300
            node['y'] = 80 + (auto_idx // 4) * 170
            auto_idx += 1

        edges = []
        seen_edges = set()
        for raw in args.get('edges') or []:
            if not isinstance(raw, dict):
                continue
            source = str(raw.get('source') or '').strip()
            target = str(raw.get('target') or '').strip()
            if source not in used_ids or target not in used_ids:
                warnings.append(f'连线 {source} -> {target} 引用了不存在的节点，已忽略')
                continue
            branch = str(raw.get('branch') or '').strip()
            key = (source, target, branch)
            if key in seen_edges:
                continue
            seen_edges.add(key)
            edge = {'id': f'e_{len(edges) + 1}', 'source': source, 'target': target}
            if branch:
                edge['branch'] = branch
            edges.append(edge)

        # 自动补上开始节点到首个节点的连线
        start_node = next(n for n in nodes if n['type'] == 'start')
        if not any(e['source'] == start_node['id'] for e in edges):
            target = next((n['id'] for n in nodes if n['id'] != start_node['id']), None)
            if target:
                edges.insert(0, {'id': f'e_{len(edges) + 1}', 'source': start_node['id'],
                                 'target': target, 'branch': 'default'})

        if not any(n['type'] == 'end' for n in nodes):
            warnings.append('未包含结束节点，流程会在没有后继节点时自动结束')

        variables = [{'name': v['name'], 'label': v.get('label') or v['name'],
                      'default': v.get('default'), 'required': bool(v.get('required'))}
                     for v in (args.get('variables') or [])
                     if isinstance(v, dict) and v.get('name')]

        data = {
            'name': name,
            'description': (args.get('description') or '').strip(),
            'graph': {'nodes': nodes, 'edges': edges},
            'variables': variables,
        }
        try:
            wf = workflow_service.create_workflow(data, created_by=user_id)
        except Exception as e:
            db.session.rollback()
            logger.error(f'AI 创建工作流失败: {e}', exc_info=True)
            return {'error': f'创建工作流失败: {str(e)}'}

        logger.info(f'AI 创建工作流成功: #{wf.get("id")} {name} (user_id={user_id})')
        return {
            'success': True,
            'workflow_id': wf.get('id'),
            'name': wf.get('name'),
            'node_count': len(nodes),
            'edge_count': len(edges),
            'path': '/workflows',
            'warnings': warnings,
            'message': f'工作流「{name}」已创建，可在「混合工作流」页面查看、调整并一键运行。',
        }

    @staticmethod
    def _tool_list_workflows(args: dict, user_id: int = None) -> dict:
        """列出可执行的混合工作流及其运行变量"""
        from app.services import workflow_service

        keyword = (args.get('keyword') or '').strip()
        result = workflow_service.get_workflows(page=1, per_page=200, keyword=keyword or None)
        items = []
        for w in result.get('items') or []:
            if not w.get('is_enabled'):
                continue
            variables = []
            for v in w.get('variables') or []:
                if not isinstance(v, dict) or not v.get('name'):
                    continue
                variables.append({
                    'name': v['name'],
                    'label': v.get('label') or v['name'],
                    'required': _workflow_var_required(v),
                    'has_default': v.get('default') not in (None, ''),
                })
            items.append({
                'id': w.get('id'),
                'name': w.get('name'),
                'description': w.get('description') or '',
                'variables': variables,
            })
        return {
            'workflows': items,
            'total': len(items),
            '_hint': '用户要求执行流程时调用 run_workflow，并从指令中解析变量值；缺少必填变量时先向用户询问。',
        }

    @staticmethod
    def _tool_run_workflow(args: dict, user_id: int = None) -> dict:
        """AI 触发执行混合工作流：解析参数，缺必填参数则让 AI 向用户确认"""
        from app.models.workflow import Workflow
        from app.services import workflow_service

        name = (args.get('workflow_name') or args.get('name') or '').strip()
        if not name:
            return {'error': '请提供要执行的工作流名称 workflow_name', 'action_type': 'workflow',
                    '_hint': '可先调用 list_workflows 查看可执行的流程。'}

        params = args.get('params') or {}
        if isinstance(params, str):
            try:
                params = json.loads(params)
            except (json.JSONDecodeError, TypeError):
                params = {}
        if not isinstance(params, dict):
            params = {}

        wf = Workflow.query.filter_by(name=name, is_enabled=True).first()
        if not wf:
            wf = (Workflow.query.filter(Workflow.name.contains(name), Workflow.is_enabled == True)
                  .order_by(Workflow.id.desc()).first())
        if not wf:
            return {'error': f'未找到名为"{name}"的可运行工作流', 'action_type': 'workflow',
                    '_hint': '请告知用户没有匹配的流程，并调用 list_workflows 列出可执行流程供用户选择。'}

        variables = [v for v in (wf.get_variables() or [])
                     if isinstance(v, dict) and v.get('name')]
        parsed = {}
        for key, val in params.items():
            if val is None or (isinstance(val, str) and not val.strip()):
                continue
            matched = _match_workflow_var(key, variables)
            if matched:
                parsed[matched] = val

        missing = [v for v in variables
                   if _workflow_var_required(v) and parsed.get(v['name']) in (None, '')]
        if missing:
            labels = [v.get('label') or v['name'] for v in missing]
            return {
                'action_type': 'workflow',
                'workflow_id': wf.id,
                'workflow_name': wf.name,
                'variables': [{'name': v['name'], 'label': v.get('label') or v['name'],
                               'required': _workflow_var_required(v)} for v in variables],
                'parsed_params': parsed,
                'missing_params': [{'name': v['name'], 'label': v.get('label') or v['name']}
                                   for v in missing],
                'missing_required': labels,
                '_hint': (f'工作流「{wf.name}」缺少必填参数：{"、".join(labels)}。'
                          '请先用一句中文向用户说明这些参数并询问取值，用户回复后再调用 run_workflow；'
                          '不要编造参数或使用空值。'),
            }

        known_names = {v['name'] for v in variables}
        inputs = {}
        for v in variables:
            if parsed.get(v['name']) not in (None, ''):
                inputs[v['name']] = parsed[v['name']]
            elif v.get('default') not in (None, ''):
                inputs[v['name']] = v['default']
        # 未声明但被传入的普通键也带入，兼容历史流程
        for key, val in params.items():
            if key in known_names or key in inputs:
                continue
            if isinstance(val, (str, int, float, bool)) and str(val).strip():
                inputs[key] = val

        try:
            run = workflow_service.start_run(wf.id, inputs=inputs, created_by=user_id)
        except Exception as e:
            logger.error(f'AI 触发工作流失败: #{wf.id} {e}', exc_info=True)
            return {'error': f'启动工作流失败: {str(e)}', 'action_type': 'workflow'}

        run_id = run.get('run_id') or ''
        logger.info(f'AI 触发工作流: #{wf.id} {wf.name} run={run_id} (user_id={user_id})')
        return {
            'action_type': 'workflow',
            'auto_executed': True,
            'workflow_id': wf.id,
            'workflow_name': wf.name,
            'run_id': run_id,
            'status': run.get('status'),
            'params_values': inputs,
            'path': '/workflows',
            '_hint': (f'工作流「{wf.name}」已启动（运行ID {run_id[:8]}）。'
                      '请告知用户已开始执行，可在「混合工作流 → 执行记录」查看进度与结果。'),
        }

    @staticmethod
    def _tool_fetch_url(args: dict) -> dict:
        """调用外部URL获取数据"""
        url = args.get('url', '')
        if not url:
            return {'error': 'URL不能为空'}

        # 安全检查：只允许HTTP/HTTPS协议
        if not url.startswith(('http://', 'https://')):
            return {'error': '只支持HTTP/HTTPS协议的URL'}

        method = args.get('method', 'GET').upper()
        headers = args.get('headers', {})
        body = args.get('body')
        timeout = min(args.get('timeout', 15), 30)  # 最大30秒

        try:
            req_headers = {'Accept': 'application/json, text/plain, */*'}
            if headers and isinstance(headers, dict):
                req_headers.update(headers)

            if method == 'POST':
                resp = requests.post(url, headers=req_headers, json=body, timeout=timeout)
            else:
                resp = requests.get(url, headers=req_headers, timeout=timeout)

            resp.raise_for_status()

            # 尝试解析JSON
            content_type = resp.headers.get('Content-Type', '')
            if 'json' in content_type or 'javascript' in content_type:
                try:
                    data = resp.json()
                    # 限制返回数据大小，避免过大
                    data_str = json.dumps(data, ensure_ascii=False)
                    if len(data_str) > 50000:
                        data_str = data_str[:50000] + '\n... (数据已截断)'
                        data = json.loads(data_str) if data_str.endswith('}]\n... (数据已截断)') else {'_truncated': True, 'preview': data_str[:5000]}
                    return {'status_code': resp.status_code, 'data': data}
                except (json.JSONDecodeError, ValueError):
                    pass

            # 非JSON响应
            text = resp.text
            if len(text) > 50000:
                text = text[:50000] + '... (数据已截断)'
            return {'status_code': resp.status_code, 'content': text}

        except requests.Timeout:
            return {'error': f'请求超时（{timeout}秒）'}
        except requests.ConnectionError:
            return {'error': '连接失败，请检查URL是否正确'}
        except requests.HTTPError as e:
            return {'error': f'HTTP错误: {e.response.status_code}', 'status_code': e.response.status_code}
        except Exception as e:
            return {'error': f'请求失败: {str(e)}'}
