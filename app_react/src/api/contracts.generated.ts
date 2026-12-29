// 此文件由 npm run api:generate 从 FastAPI 路由生成，请勿手改。
export interface paths {
    "/api/adjustments/available-teachers": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Available Teachers
         * @description 显示按实际日期和上下午核对的冲突，以及现行考表的去重负荷。
         */
        get: operations["get_available_teachers_api_adjustments_available_teachers_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/adjustments/change-classroom": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Change Classroom Endpoint
         * @description 更换教室并同步原教室的固定监考。
         */
        post: operations["change_classroom_endpoint_api_adjustments_change_classroom_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/adjustments/change-teacher": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Change Teacher Endpoint
         * @description 更换一项监考职责，巡考按整个半天交接。
         */
        post: operations["change_teacher_endpoint_api_adjustments_change_teacher_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/adjustments/move-exam-time": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Move Exam Time Endpoint
         * @description 移动考试并维护受影响的巡考名单。
         */
        post: operations["move_exam_time_endpoint_api_adjustments_move_exam_time_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/adjustments/redo-patrol": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Redo Patrol Endpoint
         * @description 在场次与天数上限内重新选派本半天的巡考人员。
         */
        post: operations["redo_patrol_endpoint_api_adjustments_redo_patrol_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/adjustments/set-lock": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Set Lock
         * @description 锁定或解锁指定考试，保持其它明细不变。
         */
        post: operations["set_lock_api_adjustments_set_lock_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/adjustments/teacher-batch-transfer": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Teacher Batch Transfer Endpoint
         * @description 按指定考试转交，省略考试列表时转交全部岗位。
         */
        post: operations["teacher_batch_transfer_endpoint_api_adjustments_teacher_batch_transfer_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/adjustments/teacher-swap": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Teacher Swap Endpoint
         * @description 交换教师的固定或巡考职责。
         */
        post: operations["teacher_swap_endpoint_api_adjustments_teacher_swap_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/adjustments/teacher-transfer": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Teacher Transfer Endpoint
         * @description 转交固定监考或同一半天的巡考职责。
         */
        post: operations["teacher_transfer_endpoint_api_adjustments_teacher_transfer_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/adjustments/undo-last": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Undo Last Endpoint
         * @description 撤销当前版本对应的最近一次调整，不跨版本或考试批次。
         */
        post: operations["undo_last_endpoint_api_adjustments_undo_last_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/audit-logs/": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Audit Logs
         * @description 获取审计日志列表 (支持多维过滤)
         */
        get: operations["list_audit_logs_api_audit_logs__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/chat/message": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Chat Message Get
         * @description SSE 流式对话接口（GET 方式，用于 EventSource）
         *
         *     查询参数:
         *     - message: 用户消息
         *
         *     响应: text/event-stream
         */
        get: operations["chat_message_get_api_chat_message_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/chat/status": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Chat Status
         * @description 获取聊天服务状态
         */
        get: operations["chat_status_api_chat_status_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/chat/stream": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Chat Stream
         * @description SSE 流式对话接口
         *
         *     请求体:
         *     {
         *         "sessionId": "session_xxx",  // 可选
         *         "messages": [
         *             {"role": "user", "content": "周三T2有哪些空教室？"}
         *         ]
         *     }
         *
         *     响应: text/event-stream
         *
         *     配置说明:
         *     - 基础模式（默认）：使用正则表达式进行意图识别，无需配置 API Key
         *     - DeepSeek 模式：在 .env 中设置 USE_DEEPSEEK=true 并配置 DEEPSEEK_API_KEY
         */
        post: operations["chat_stream_api_chat_stream_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/classes/": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Classes
         * @description 获取班级列表 (支持按专业过滤)
         */
        get: operations["list_classes_api_classes__get"];
        put?: never;
        /**
         * Create Class
         * @description 创建班级
         */
        post: operations["create_class_api_classes__post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/classes/{class_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Class
         * @description 获取班级详情
         */
        get: operations["get_class_api_classes__class_id__get"];
        /**
         * Update Class
         * @description 更新班级
         */
        put: operations["update_class_api_classes__class_id__put"];
        post?: never;
        /**
         * Delete Class
         * @description 删除班级
         */
        delete: operations["delete_class_api_classes__class_id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/classrooms/": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Classrooms
         * @description 获取教室列表
         */
        get: operations["list_classrooms_api_classrooms__get"];
        put?: never;
        /**
         * Create Classroom
         * @description 创建教室
         */
        post: operations["create_classroom_api_classrooms__post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/classrooms/{classroom_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Classroom
         * @description 获取教室详情
         */
        get: operations["get_classroom_api_classrooms__classroom_id__get"];
        /**
         * Update Classroom
         * @description 更新教室
         */
        put: operations["update_classroom_api_classrooms__classroom_id__put"];
        post?: never;
        /**
         * Delete Classroom
         * @description 删除教室
         */
        delete: operations["delete_classroom_api_classrooms__classroom_id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/classrooms/{classroom_id}/exams": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Classroom Exams
         * @description 获取在指定教室安排的所有考试
         */
        get: operations["get_classroom_exams_api_classrooms__classroom_id__exams_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/classrooms/{classroom_id}/toggle-active": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        /**
         * Toggle Classroom Active
         * @description 切换教室启用/禁用状态
         */
        patch: operations["toggle_classroom_active_api_classrooms__classroom_id__toggle_active_patch"];
        trace?: never;
    };
    "/api/courses/": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Courses
         * @description 获取课程列表
         */
        get: operations["list_courses_api_courses__get"];
        put?: never;
        /**
         * Create Course
         * @description 创建课程 (含班级关联)
         */
        post: operations["create_course_api_courses__post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/courses/assigned-slots": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Assigned Slots
         * @description 仅列出已启用且有指定时段的公共课，不加载排考和班级明细。
         */
        get: operations["assigned_slots_api_courses_assigned_slots_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/courses/{course_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Course
         * @description 获取课程详情
         */
        get: operations["get_course_api_courses__course_id__get"];
        /**
         * Update Course
         * @description 更新课程
         */
        put: operations["update_course_api_courses__course_id__put"];
        post?: never;
        /**
         * Delete Course
         * @description 删除课程
         */
        delete: operations["delete_course_api_courses__course_id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/courses/{course_id}/classes": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Course Classes
         * @description 获取课程关联的班级（含专业信息）
         */
        get: operations["get_course_classes_api_courses__course_id__classes_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/courses/{course_id}/exams": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Course Exams
         * @description 获取指定课程的考试安排
         */
        get: operations["get_course_exams_api_courses__course_id__exams_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/courses/{course_id}/link-class": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Link Class To Course
         * @description 关联班级到课程
         */
        post: operations["link_class_to_course_api_courses__course_id__link_class_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/courses/{course_id}/mark-ab": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        /**
         * Mark Course Ab
         * @description 标记/取消标记课程为AB卷
         */
        patch: operations["mark_course_ab_api_courses__course_id__mark_ab_patch"];
        trace?: never;
    };
    "/api/courses/{course_id}/unlink-class/{class_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /**
         * Unlink Class From Course
         * @description 取消班级与课程的关联
         */
        delete: operations["unlink_class_from_course_api_courses__course_id__unlink_class__class_id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/exams/": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Exams
         * @description 考试列表。快照与现行表共用日期、课程、状态和关键词过滤。
         */
        get: operations["list_exams_api_exams__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/exams/classes/batch-schedule": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Batch Class Schedule */
        get: operations["get_batch_class_schedule_api_exams_classes_batch_schedule_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/exams/classes/{class_id}/schedule": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Class Schedule */
        get: operations["get_class_schedule_api_exams_classes__class_id__schedule_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/exams/classrooms/matrix": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Classroom Matrix */
        get: operations["get_classroom_matrix_api_exams_classrooms_matrix_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/exams/courses/{course_id}/detail": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Course Exam Detail */
        get: operations["get_course_exam_detail_api_exams_courses__course_id__detail_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/exams/overview/matrix": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Exam Overview Matrix */
        get: operations["get_exam_overview_matrix_api_exams_overview_matrix_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/exams/patrol/matrix": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Patrol Matrix
         * @description 巡考矩阵按实际节次展示，空白节次不补造记录。
         */
        get: operations["get_patrol_matrix_api_exams_patrol_matrix_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/exams/teachers/day-distribution": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Teacher Day Distribution */
        get: operations["get_teacher_day_distribution_api_exams_teachers_day_distribution_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/exams/teachers/gantt": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Teacher Gantt */
        get: operations["get_teacher_gantt_api_exams_teachers_gantt_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/exams/{course_id}/exams": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Course Exam Detail */
        get: operations["get_course_exam_detail_api_exams__course_id__exams_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/exams/{exam_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Exam */
        get: operations["get_exam_api_exams__exam_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/health": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Health Check
         * @description 服务健康检查
         */
        get: operations["health_check_api_health_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/import-export/batch-delete/{entity}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Batch Delete
         * @description 批量删除指定实体的数据
         *
         *     请求体: { "ids": [1, 2, 3] }
         */
        post: operations["batch_delete_api_import_export_batch_delete__entity__post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/import-export/clear-data": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Clear All Data
         * @description 仅在没有排考记录或版本时清空基础资料，保留所有时段、配置和审计日志。
         */
        post: operations["clear_all_data_api_import_export_clear_data_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/import-export/export/excel": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Export Excel File
         * @description 导出排考明细、分班和监考 Excel。
         */
        get: operations["export_excel_file_api_import_export_export_excel_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/import-export/export/json": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Export Json File
         * @description 导出同一份考表的考试、分班、教师岗位、巡考和工作量。
         */
        get: operations["export_json_file_api_import_export_export_json_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/import-export/export/sql": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Export Sql File
         * @description 导出供隔离库核对的排考明细 SQL。恢复基础资料或版本历史须使用数据库备份。
         */
        get: operations["export_sql_file_api_import_export_export_sql_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/import-export/export/teacher-stats": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Export Teacher Stats File
         * @description 按真实考试日期导出教师监考场次统计表。
         */
        get: operations["export_teacher_stats_file_api_import_export_export_teacher_stats_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/import-export/import-excel-all": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Import Excel All Endpoint
         * @description 全量数据级联导入（单文件多Sheet）
         */
        post: operations["import_excel_all_endpoint_api_import_export_import_excel_all_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/import-export/import-excel/{entity}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Import Excel Endpoint
         * @description Excel 批量导入数据
         */
        post: operations["import_excel_endpoint_api_import_export_import_excel__entity__post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/import-export/import/classrooms": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Import Classrooms
         * @description 预检或导入教室 CSV 文件。
         */
        post: operations["import_classrooms_api_import_export_import_classrooms_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/import-export/import/course-classes": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Import Course Classes
         * @description 预检或导入课程-班级关联 CSV 文件。
         */
        post: operations["import_course_classes_api_import_export_import_course_classes_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/import-export/import/courses": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Import Courses
         * @description 预检或导入课程 CSV 文件。
         */
        post: operations["import_courses_api_import_export_import_courses_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/import-export/import/students": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Import Students
         * @description 预检或导入学生 CSV 文件。
         */
        post: operations["import_students_api_import_export_import_students_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/import-export/import/teachers": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Import Teachers
         * @description 预检或导入教师 CSV 文件。
         */
        post: operations["import_teachers_api_import_export_import_teachers_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/import-export/import/validate": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Validate Data
         * @description 校验全部数据的完整性与一致性
         */
        get: operations["validate_data_api_import_export_import_validate_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/import-export/init-time-slots": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Init Time Slots
         * @description 仅补齐缺失的周模板，保留已有主键、自定义时间和课程引用。
         */
        post: operations["init_time_slots_api_import_export_init_time_slots_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/import-export/templates/all-in-one": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Download All In One Template
         * @description 下载全量数据导入模板（多Sheet）
         */
        get: operations["download_all_in_one_template_api_import_export_templates_all_in_one_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/import-export/templates/{entity}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Download Template
         * @description 下载指定实体的 Excel 导入模板
         */
        get: operations["download_template_api_import_export_templates__entity__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/kpi/": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Kpi Data
         * @description 仅对与生效版本完成双向核对的现行考表显示校验通过。
         */
        get: operations["get_kpi_data_api_kpi__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/majors/": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Majors
         * @description 获取专业列表
         */
        get: operations["list_majors_api_majors__get"];
        put?: never;
        /**
         * Create Major
         * @description 创建专业
         */
        post: operations["create_major_api_majors__post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/majors/{major_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Major
         * @description 获取专业详情
         */
        get: operations["get_major_api_majors__major_id__get"];
        /**
         * Update Major
         * @description 更新专业
         */
        put: operations["update_major_api_majors__major_id__put"];
        post?: never;
        /**
         * Delete Major
         * @description 删除专业
         */
        delete: operations["delete_major_api_majors__major_id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/majors/{major_id}/classes-exam-counts": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Major Classes Exam Counts
         * @description 获取专业下所有班级的考试数量（批量接口）
         */
        get: operations["get_major_classes_exam_counts_api_majors__major_id__classes_exam_counts_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/scheduler/apply/{version_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Apply Schedule Version */
        post: operations["apply_schedule_version_api_scheduler_apply__version_id__post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/scheduler/cancel/{job_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Cancel Scheduler Job
         * @description 取消自己的任务。管理员可取消其他人的任务，已结束的任务保持原状。
         */
        post: operations["cancel_scheduler_job_api_scheduler_cancel__job_id__post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/scheduler/config": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Schedule Config
         * @description 获取排考配置
         */
        get: operations["get_schedule_config_api_scheduler_config_get"];
        /**
         * Update Schedule Config
         * @description 更新排考配置
         */
        put: operations["update_schedule_config_api_scheduler_config_put"];
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/scheduler/latest": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Latest Scheduler Job
         * @description 恢复登录账号自己的任务，优先返回仍在执行或排队的请求。
         */
        get: operations["latest_scheduler_job_api_scheduler_latest_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/scheduler/rollback/{version_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Rollback Schedule Version */
        post: operations["rollback_schedule_version_api_scheduler_rollback__version_id__post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/scheduler/run": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Run Scheduler
         * @description 登记排考任务并返回任务号。后台只会生成草稿，发布仍需管理员确认。
         */
        post: operations["run_scheduler_api_scheduler_run_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/scheduler/status/{job_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Scheduler Status */
        get: operations["get_scheduler_status_api_scheduler_status__job_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/scheduler/versions": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** List Schedule Versions */
        get: operations["list_schedule_versions_api_scheduler_versions_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/scheduler/versions/{version_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Get Schedule Version */
        get: operations["get_schedule_version_api_scheduler_versions__version_id__get"];
        put?: never;
        post?: never;
        /** Delete Schedule Version */
        delete: operations["delete_schedule_version_api_scheduler_versions__version_id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/session": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Current Session
         * @description 仅返回当前登录人的标识和权限，不返回凭据。
         */
        get: operations["current_session_api_session_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/students/": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Students
         * @description 获取学生列表 (支持按班级过滤)
         */
        get: operations["list_students_api_students__get"];
        put?: never;
        /**
         * Create Student
         * @description 创建学生
         */
        post: operations["create_student_api_students__post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/students/{student_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Student
         * @description 获取学生详情
         */
        get: operations["get_student_api_students__student_id__get"];
        /**
         * Update Student
         * @description 更新学生
         */
        put: operations["update_student_api_students__student_id__put"];
        post?: never;
        /**
         * Delete Student
         * @description 删除学生
         */
        delete: operations["delete_student_api_students__student_id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/teachers/": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Teachers
         * @description 获取教师列表，支持分页、搜索、类型过滤
         */
        get: operations["list_teachers_api_teachers__get"];
        put?: never;
        /**
         * Create Teacher
         * @description 创建教师
         */
        post: operations["create_teacher_api_teachers__post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/teachers/workload/stats": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Teacher Workload
         * @description 获取教师负荷统计
         */
        get: operations["get_teacher_workload_api_teachers_workload_stats_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/teachers/{teacher_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Teacher
         * @description 获取教师详情
         */
        get: operations["get_teacher_api_teachers__teacher_id__get"];
        /**
         * Update Teacher
         * @description 更新教师信息 (含 max_slots 调整)
         */
        put: operations["update_teacher_api_teachers__teacher_id__put"];
        post?: never;
        /**
         * Delete Teacher
         * @description 删除教师
         */
        delete: operations["delete_teacher_api_teachers__teacher_id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/teachers/{teacher_id}/exams": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Teacher Exams
         * @description 获取教师的监考安排详情
         */
        get: operations["get_teacher_exams_api_teachers__teacher_id__exams_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/teachers/{teacher_id}/toggle-active": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        /**
         * Toggle Teacher Active
         * @description 切换教师启用/禁用状态
         */
        patch: operations["toggle_teacher_active_api_teachers__teacher_id__toggle_active_patch"];
        trace?: never;
    };
    "/api/time-slots/": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Time Slots
         * @description 获取时段列表 (含占用状态)，兼容原有按批次取完整日历的请求。
         */
        get: operations["list_time_slots_api_time_slots__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/time-slots/generate": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Generate Time Slots
         * @description 复用完全一致的日历。管理员可显式另建批次，不能覆盖已有日历。
         */
        post: operations["generate_time_slots_api_time_slots_generate_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/time-slots/overview": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Time Slot Overview
         * @description 获取时段总览矩阵 (日期 x 时段)
         */
        get: operations["get_time_slot_overview_api_time_slots_overview_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/time-slots/periods": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * List Periods
         * @description 按日期列出所有考试批次，包括尚无生效版本的批次。
         */
        get: operations["list_periods_api_time_slots_periods_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/time-slots/{time_slot_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post?: never;
        /**
         * Delete Time Slot
         * @description 时段不可单删，保留旧接口并返回受保护原因。
         */
        delete: operations["delete_time_slot_api_time_slots__time_slot_id__delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/transfer/batch": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Teacher Batch Transfer Endpoint
         * @description 按指定考试转交，省略考试列表时转交全部岗位。
         */
        post: operations["teacher_batch_transfer_endpoint_api_transfer_batch_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/transfer/history": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Get Transfer History
         * @description 按考试批次查询已持久化的调整版本，包括已经被撤销或取代的版本。
         */
        get: operations["get_transfer_history_api_transfer_history_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/transfer/swap": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Teacher Swap Endpoint
         * @description 交换教师的固定或巡考职责。
         */
        post: operations["teacher_swap_endpoint_api_transfer_swap_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/transfer/transfer": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Teacher Transfer Endpoint
         * @description 转交固定监考或同一半天的巡考职责。
         */
        post: operations["teacher_transfer_endpoint_api_transfer_transfer_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/transfer/undo/{operation_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Undo Transfer
         * @description 旧路径允许通过查询参数传修订号，操作编号必须匹配当前活动版本。
         */
        post: operations["undo_transfer_api_transfer_undo__operation_id__post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
}
export type webhooks = Record<string, never>;
export interface components {
    schemas: {
        /** ABAnalysis */
        ABAnalysis: {
            /** A Exam Id */
            a_exam_id: number | null;
            /** A Student Count */
            a_student_count: number;
            /** A Time Slot */
            a_time_slot: string;
            /** B Exam Id */
            b_exam_id: number | null;
            /** B Student Count */
            b_student_count: number;
            /** B Time Slot */
            b_time_slot: string;
            /** Balance */
            balance: string;
        };
        /** AssignedSlot */
        AssignedSlot: {
            /** Dept Assigned Date */
            dept_assigned_date: number;
            /** Dept Assigned Time Slot Id */
            dept_assigned_time_slot_id: number;
            /** Id */
            id: number;
            /** Name */
            name: string;
            /** Needs Ab */
            needs_ab: boolean;
        };
        /** AssignedSlotList */
        AssignedSlotList: {
            /** Items */
            items: components["schemas"]["AssignedSlot"][];
        };
        /** BasePage[ClassListItem] */
        BasePage_ClassListItem_: {
            /** Items */
            items: components["schemas"]["ClassListItem"][];
            /** Limit */
            limit: number;
            /** Skip */
            skip: number;
            /** Total */
            total: number;
        };
        /** BasePage[MajorResponse] */
        BasePage_MajorResponse_: {
            /** Items */
            items: components["schemas"]["MajorResponse"][];
            /** Limit */
            limit: number;
            /** Skip */
            skip: number;
            /** Total */
            total: number;
        };
        /** BasePage[StudentListItem] */
        BasePage_StudentListItem_: {
            /** Items */
            items: components["schemas"]["StudentListItem"][];
            /** Limit */
            limit: number;
            /** Skip */
            skip: number;
            /** Total */
            total: number;
        };
        /** BatchClassScheduleResponse */
        BatchClassScheduleResponse: {
            /** Classes */
            classes: components["schemas"]["ClassScheduleResponse"][];
        };
        /** BatchDeleteRequest */
        BatchDeleteRequest: {
            /** Ids */
            ids: number[];
        };
        /** Body_import_classrooms_api_import_export_import_classrooms_post */
        Body_import_classrooms_api_import_export_import_classrooms_post: {
            /**
             * File
             * Format: binary
             */
            file: string;
        };
        /** Body_import_course_classes_api_import_export_import_course_classes_post */
        Body_import_course_classes_api_import_export_import_course_classes_post: {
            /**
             * File
             * Format: binary
             */
            file: string;
        };
        /** Body_import_courses_api_import_export_import_courses_post */
        Body_import_courses_api_import_export_import_courses_post: {
            /**
             * File
             * Format: binary
             */
            file: string;
        };
        /** Body_import_excel_all_endpoint_api_import_export_import_excel_all_post */
        Body_import_excel_all_endpoint_api_import_export_import_excel_all_post: {
            /**
             * File
             * Format: binary
             */
            file: string;
        };
        /** Body_import_excel_endpoint_api_import_export_import_excel__entity__post */
        Body_import_excel_endpoint_api_import_export_import_excel__entity__post: {
            /**
             * File
             * Format: binary
             */
            file: string;
        };
        /** Body_import_students_api_import_export_import_students_post */
        Body_import_students_api_import_export_import_students_post: {
            /**
             * File
             * Format: binary
             */
            file: string;
        };
        /** Body_import_teachers_api_import_export_import_teachers_post */
        Body_import_teachers_api_import_export_import_teachers_post: {
            /**
             * File
             * Format: binary
             */
            file: string;
        };
        /** ChangeClassroomRequest */
        ChangeClassroomRequest: {
            /** Exam Id */
            exam_id: number;
            /** Expected Revision */
            expected_revision: number;
            /** New Classroom Id */
            new_classroom_id: number;
            /** Old Classroom Id */
            old_classroom_id: number;
            /** Reason */
            reason: string;
        };
        /** ChangeTeacherRequest */
        ChangeTeacherRequest: {
            /** Exam Id */
            exam_id: number;
            /** Expected Revision */
            expected_revision: number;
            /** New Teacher Id */
            new_teacher_id: number;
            /** Old Teacher Id */
            old_teacher_id: number;
            /** Reason */
            reason: string;
            /**
             * Role
             * @default fixed
             * @enum {string}
             */
            role?: "fixed" | "patrol";
        };
        /** ChatMessage */
        ChatMessage: {
            /** Content */
            content: string;
            /** Role */
            role: string;
        };
        /** ChatRequest */
        ChatRequest: {
            /**
             * Messages
             * @default []
             */
            messages?: components["schemas"]["ChatMessage"][];
            /**
             * Sessionid
             * @default default
             */
            sessionId?: string;
        };
        /**
         * ClassCreate
         * @description 创建班级请求模型
         */
        ClassCreate: {
            /**
             * Grade
             * @description 年级 (1=大一, 2=大二, 3=大三, 4=大四)
             */
            grade: number;
            /**
             * Major Id
             * @description 所属专业ID
             */
            major_id: number;
            /**
             * Name
             * @description 班级名称
             */
            name: string;
            /**
             * Student Count
             * @description 学生人数
             * @default 0
             */
            student_count?: number;
        };
        /** ClassExam */
        ClassExam: {
            /** Classroom Name */
            classroom_name: string;
            /** Course Id */
            course_id: number;
            /** Course Name */
            course_name: string;
            /** Course Type */
            course_type: string;
            /** Date Label */
            date_label: string | null;
            /** Day Name */
            day_name: string;
            /** Day Of Week */
            day_of_week: number | null;
            /** Exam Date */
            exam_date: string | null;
            /** Exam Id */
            exam_id: number | null;
            /** Exam Label */
            exam_label: string | null;
            /** Is Locked */
            is_locked: boolean;
            /** Slot Code */
            slot_code: string | null;
            /** Status */
            status: string;
            /** Teacher Names */
            teacher_names: string[];
            /** Time Range */
            time_range: string;
            /** Time Slot Id */
            time_slot_id: number | null;
        };
        /** ClassListItem */
        ClassListItem: {
            /** Created At */
            created_at?: string | null;
            /**
             * Grade
             * @description 年级 (1=大一, 2=大二, 3=大三, 4=大四)
             */
            grade: number;
            /** Id */
            id: number;
            /**
             * Major Id
             * @description 所属专业ID
             */
            major_id: number;
            /** Major Name */
            major_name: string | null;
            /**
             * Name
             * @description 班级名称
             */
            name: string;
            /**
             * Student Count
             * @description 学生人数
             * @default 0
             */
            student_count?: number;
            /** Updated At */
            updated_at?: string | null;
        };
        /** ClassScheduleResponse */
        ClassScheduleResponse: {
            /** Class Id */
            class_id: number;
            /** Class Name */
            class_name: string;
            /** Exam Count */
            exam_count: number;
            /** Exams */
            exams: components["schemas"]["ClassExam"][];
            /** Grade */
            grade: number | null;
        };
        /**
         * ClassUpdate
         * @description 更新班级请求模型
         */
        ClassUpdate: {
            /**
             * Grade
             * @description 年级 (1=大一, 2=大二, 3=大三, 4=大四)
             */
            grade?: number | null;
            /**
             * Major Id
             * @description 所属专业ID
             */
            major_id?: number | null;
            /**
             * Name
             * @description 班级名称
             */
            name?: string | null;
            /**
             * Student Count
             * @description 学生人数
             */
            student_count?: number | null;
        };
        /**
         * ClassroomCreate
         * @description 创建教室请求模型
         */
        ClassroomCreate: {
            /**
             * Building
             * @description 所在教学楼
             * @default
             */
            building?: string;
            /**
             * Capacity
             * @description 容纳人数
             * @default 40
             */
            capacity?: number;
            /**
             * Floor
             * @description 所在楼层
             * @default 1
             */
            floor?: number;
            /**
             * Is Active
             * @description 是否启用
             * @default true
             */
            is_active?: boolean;
            /**
             * Name
             * @description 教室名称
             */
            name: string;
            /**
             * @description 教室类型: regular(普通), lecture(阶梯)
             * @default regular
             */
            room_type?: components["schemas"]["ClassroomType"];
        };
        /** ClassroomEvent */
        ClassroomEvent: {
            /** Class Names */
            class_names: string[];
            /** Course Id */
            course_id: number;
            /** Course Name */
            course_name: string;
            /** Course Type */
            course_type: string;
            /** Date Label */
            date_label: string | null;
            /** Day Name */
            day_name: string;
            /** Day Of Week */
            day_of_week: number | null;
            /** Exam Date */
            exam_date: string | null;
            /** Exam Id */
            exam_id: number | null;
            /** Exam Label */
            exam_label: string | null;
            /** Is Locked */
            is_locked: boolean;
            /** Slot Code */
            slot_code: string | null;
            /** Teacher Names */
            teacher_names: string[];
            /** Time Range */
            time_range: string;
            /** Time Slot Id */
            time_slot_id: number | null;
            /** Total Students */
            total_students: number;
        };
        /**
         * ClassroomMatrixResponse
         * @description 外层按教室名分组，内层以日期和节次为键。
         */
        ClassroomMatrixResponse: {
            /** Matrix */
            matrix: {
                [key: string]: {
                    [key: string]: components["schemas"]["ClassroomEvent"][];
                };
            };
        };
        /**
         * ClassroomResponse
         * @description 教室响应模型
         */
        ClassroomResponse: {
            /**
             * Building
             * @description 所在教学楼
             * @default
             */
            building?: string;
            /**
             * Capacity
             * @description 容纳人数
             * @default 40
             */
            capacity?: number;
            /** Created At */
            created_at?: string | null;
            /**
             * Floor
             * @description 所在楼层
             * @default 1
             */
            floor?: number;
            /** Id */
            id: number;
            /**
             * Is Active
             * @description 是否启用
             * @default true
             */
            is_active?: boolean;
            /**
             * Name
             * @description 教室名称
             */
            name: string;
            /**
             * @description 教室类型: regular(普通), lecture(阶梯)
             * @default regular
             */
            room_type?: components["schemas"]["ClassroomType"];
            /** Updated At */
            updated_at?: string | null;
        };
        /**
         * ClassroomType
         * @description 教室类型枚举
         * @enum {string}
         */
        ClassroomType: "regular" | "lecture";
        /**
         * ClassroomUpdate
         * @description 更新教室请求模型
         */
        ClassroomUpdate: {
            /**
             * Building
             * @description 所在教学楼
             */
            building?: string | null;
            /**
             * Capacity
             * @description 容纳人数
             */
            capacity?: number | null;
            /**
             * Floor
             * @description 所在楼层
             */
            floor?: number | null;
            /**
             * Is Active
             * @description 是否启用
             */
            is_active?: boolean | null;
            /**
             * Name
             * @description 教室名称
             */
            name?: string | null;
            /** @description 教室类型 */
            room_type?: components["schemas"]["ClassroomType"] | null;
        };
        /** ClearDataRequest */
        ClearDataRequest: {
            /**
             * Confirm
             * @default false
             */
            confirm?: boolean;
            /**
             * Preserve Audit Logs
             * @default true
             */
            preserve_audit_logs?: boolean;
        };
        /** ClearResult */
        ClearResult: {
            /** Cleared */
            cleared: {
                [key: string]: string;
            };
            /** Preserved */
            preserved: string[];
        };
        /**
         * CourseClassLink
         * @description 课程-班级关联 (创建课程时传递)
         */
        CourseClassLink: {
            /**
             * Class Id
             * @description 班级ID
             */
            class_id: number;
            /**
             * Grade
             * @description 年级
             */
            grade: number;
        };
        /**
         * CourseCreate
         * @description 创建课程请求模型
         */
        CourseCreate: {
            /**
             * Class Ids
             * @description 关联的班级列表
             */
            class_ids?: components["schemas"]["CourseClassLink"][];
            /**
             * @description 课程类型: public(公共课), major(专业课)
             * @default major
             */
            course_type?: components["schemas"]["CourseType"];
            /**
             * Dept Assigned Date
             * @description 公共课已分配日期 (1-5)
             */
            dept_assigned_date?: number | null;
            /**
             * Dept Assigned Time Slot Id
             * @description 公共课已分配时段ID
             */
            dept_assigned_time_slot_id?: number | null;
            /**
             * Is Active
             * @description 是否启用
             * @default true
             */
            is_active?: boolean;
            /**
             * Name
             * @description 课程名称
             */
            name: string;
            /**
             * Needs Ab
             * @description 是否需要分AB卷考试
             * @default false
             */
            needs_ab?: boolean;
        };
        /** CourseExamsResponse */
        CourseExamsResponse: {
            ab_analysis: components["schemas"]["ABAnalysis"] | null;
            /** Course Id */
            course_id: number;
            /** Course Name */
            course_name: string;
            /** Course Type */
            course_type: string;
            /** Exam Count */
            exam_count: number;
            /** Exams */
            exams: components["schemas"]["ExamDetail"][];
            /** Needs Ab */
            needs_ab: boolean;
        };
        /** CourseGroup */
        CourseGroup: {
            /**
             * Class Id
             * @description 班级ID
             */
            class_id: number;
            /** Class Name */
            class_name: string | null;
            /**
             * Grade
             * @description 年级
             */
            grade: number;
        };
        /** CourseListItem */
        CourseListItem: {
            /** A Student Count */
            a_student_count: number;
            /** B Student Count */
            b_student_count: number;
            /**
             * @description 课程类型: public(公共课), major(专业课)
             * @default major
             */
            course_type?: components["schemas"]["CourseType"];
            /** Created At */
            created_at?: string | null;
            /**
             * Dept Assigned Date
             * @description 公共课已分配日期 (1-5)
             */
            dept_assigned_date?: number | null;
            /**
             * Dept Assigned Time Slot Id
             * @description 公共课已分配时段ID
             */
            dept_assigned_time_slot_id?: number | null;
            /** Exam Count */
            exam_count: number;
            /** Id */
            id: number;
            /**
             * Is Active
             * @description 是否启用
             * @default true
             */
            is_active?: boolean;
            /** Linked Class Count */
            linked_class_count: number;
            /** Linked Classes */
            linked_classes: components["schemas"]["CourseGroup"][];
            /**
             * Name
             * @description 课程名称
             */
            name: string;
            /**
             * Needs Ab
             * @description 是否需要分AB卷考试
             * @default false
             */
            needs_ab?: boolean;
            /**
             * Schedule Status
             * @enum {string}
             */
            schedule_status: "unscheduled" | "scheduled" | "partial";
            /** Scheduled Class Count */
            scheduled_class_count: number;
            /** Scheduled Classes */
            scheduled_classes: components["schemas"]["CourseGroup"][];
            /** Scheduled Time Slots */
            scheduled_time_slots: components["schemas"]["CourseSlot"][];
            /** Student Count */
            student_count: number;
            /** Unscheduled Class Count */
            unscheduled_class_count: number;
            /** Unscheduled Classes */
            unscheduled_classes: components["schemas"]["CourseGroup"][];
            /** Updated At */
            updated_at?: string | null;
        };
        /** CourseSlot */
        CourseSlot: {
            /** Day Name */
            day_name: string;
            /** Day Of Week */
            day_of_week: number;
            /** End Time */
            end_time: string;
            /** Start Time */
            start_time: string;
            /** Time Slot Id */
            time_slot_id: number;
        };
        /**
         * CourseType
         * @description 课程类型枚举
         * @enum {string}
         */
        CourseType: "public" | "major";
        /**
         * CourseUpdate
         * @description 更新课程请求模型
         */
        CourseUpdate: {
            /** @description 课程类型 */
            course_type?: components["schemas"]["CourseType"] | null;
            /**
             * Dept Assigned Date
             * @description 已分配日期
             */
            dept_assigned_date?: number | null;
            /**
             * Dept Assigned Time Slot Id
             * @description 已分配时段ID
             */
            dept_assigned_time_slot_id?: number | null;
            /**
             * Is Active
             * @description 是否启用
             */
            is_active?: boolean | null;
            /**
             * Name
             * @description 课程名称
             */
            name?: string | null;
            /**
             * Needs Ab
             * @description 是否需要AB卷
             */
            needs_ab?: boolean | null;
        };
        /** DatedSlot */
        DatedSlot: {
            /** Created At */
            created_at?: string | null;
            /**
             * Date Label
             * @description 日期标签 (如 06-02)
             */
            date_label?: string | null;
            /** Day Name */
            day_name: string;
            /**
             * Day Of Week
             * @description 星期几 (1=周一, ..., 5=周五)
             */
            day_of_week: number;
            /**
             * End Time
             * @description 结束时间 (如 10:10)
             */
            end_time: string;
            /**
             * Exam Date
             * @description 考试具体日期 (多周排考时使用)
             */
            exam_date?: string | null;
            /** Id */
            id: number;
            /**
             * Is Continuous
             * @description 是否与下一时段连续
             * @default true
             */
            is_continuous?: boolean;
            /**
             * Period Id
             * @description 考试批次，周模板和未归属的旧时段为空
             */
            period_id?: number | null;
            /**
             * Slot Code
             * @description 时段编码 (T1-T4)
             */
            slot_code: string;
            /**
             * Start Time
             * @description 开始时间 (如 08:30)
             */
            start_time: string;
            /** Updated At */
            updated_at?: string | null;
        };
        /**
         * ExamDetail
         * @description 未排考的记录可缺时段，历史快照不补造现行表时间戳。
         */
        ExamDetail: {
            /** Classrooms */
            classrooms: components["schemas"]["ExamRoom"][];
            /** Course Id */
            course_id: number;
            /** Course Name */
            course_name: string;
            /** Course Type */
            course_type: string;
            /** Created At */
            created_at?: string | null;
            /** Date Label */
            date_label: string | null;
            /** Day Name */
            day_name: string;
            /** Day Of Week */
            day_of_week: number | null;
            /** End Time */
            end_time: string | null;
            /** Exam Date */
            exam_date: string | null;
            /** Exam Id */
            exam_id: number | null;
            /** Exam Label */
            exam_label: string | null;
            /** Fixed Teachers */
            fixed_teachers: components["schemas"]["ExamPost"][];
            /** Id */
            id: number | null;
            /** Is Locked */
            is_locked: boolean;
            /** Patrol Teachers */
            patrol_teachers: components["schemas"]["ExamPost"][];
            /** Period Id */
            period_id: number | null;
            /** Slot Code */
            slot_code: string | null;
            /** Start Time */
            start_time: string | null;
            /** Status */
            status: string;
            /** Teachers */
            teachers: components["schemas"]["ExamPost"][];
            /** Time Range */
            time_range: string;
            time_slot: components["schemas"]["ExamSlot"];
            /** Time Slot Id */
            time_slot_id: number | null;
            /** Total Students */
            total_students: number;
            /** Updated At */
            updated_at?: string | null;
        };
        /** ExamList */
        ExamList: {
            /** Items */
            items: components["schemas"]["ExamDetail"][];
            /** Limit */
            limit: number;
            /** Skip */
            skip: number;
            /** Total */
            total: number;
        };
        /** ExamPost */
        ExamPost: {
            /** Classroom Id */
            classroom_id: number | null;
            /** Classroom Name */
            classroom_name: string | null;
            /** Max Slots */
            max_slots: number | null;
            /** Patrol Group Name */
            patrol_group_name: string | null;
            /** Role */
            role: string;
            /** Teacher Id */
            teacher_id: number;
            /** Teacher Name */
            teacher_name: string;
            /** Teacher Type */
            teacher_type: string | null;
        };
        /** ExamRoom */
        ExamRoom: {
            /** Capacity */
            capacity: number;
            /** Classes */
            classes: components["schemas"]["RoomClass"][];
            /** Classroom Id */
            classroom_id: number;
            /** Classroom Name */
            classroom_name: string;
            /** Total Students */
            total_students: number;
        };
        /** ExamSlot */
        ExamSlot: {
            /** Date Label */
            date_label: string | null;
            /** Day Name */
            day_name: string;
            /** Day Of Week */
            day_of_week: number | null;
            /** End Time */
            end_time: string | null;
            /** Exam Date */
            exam_date: string | null;
            /** Id */
            id: number | null;
            /** Period Id */
            period_id: number | null;
            /** Slot Code */
            slot_code: string | null;
            /** Start Time */
            start_time: string | null;
            /** Time Range */
            time_range: string;
        };
        /**
         * ExamStatus
         * @description 考试状态枚举
         * @enum {string}
         */
        ExamStatus: "pending" | "scheduled" | "failed";
        /** ExportResponse */
        ExportResponse: {
            /**
             * Code
             * @constant
             * @enum {integer}
             */
            code: 0;
            data: components["schemas"]["ScheduleReport"];
            /** Message */
            message: string;
        };
        /** HTTPValidationError */
        HTTPValidationError: {
            /** Detail */
            detail?: components["schemas"]["ValidationError"][];
        };
        /** Identity */
        Identity: {
            /** Name */
            name: string;
            /**
             * Role
             * @enum {string}
             */
            role: "viewer" | "operator" | "exporter" | "admin";
        };
        /** ImportIssue */
        ImportIssue: {
            /** Cell */
            cell: string | null;
            /** Column */
            column: string | null;
            /** Entity */
            entity: string;
            /** Message */
            message: string;
            /** Row */
            row: number | null;
            /** Sheet Name */
            sheet_name: string;
        };
        /** ImportReport */
        ImportReport: {
            /** Committed */
            committed: boolean;
            /** Dry Run */
            dry_run: boolean;
            /** Error Count */
            error_count: number;
            /** Errors */
            errors: string[];
            /** Issues */
            issues: components["schemas"]["ImportIssue"][];
            /** Overall Summary */
            overall_summary: string;
            /** Sheets */
            sheets: components["schemas"]["SheetReport"][];
            /** Success */
            success: boolean;
            /** Success Count */
            success_count: number;
            /** Total Count */
            total_count: number;
            /** Valid Count */
            valid_count: number;
            /** Warnings */
            warnings: string[];
        };
        /** ImportResponse */
        ImportResponse: {
            /** Code */
            code: number;
            data: components["schemas"]["ImportReport"];
            /** Message */
            message: string;
        };
        /**
         * ImportValidation
         * @description 整库导入后的资料完整性检查，与文件的逐行预检分开。
         */
        ImportValidation: {
            /** Errors */
            errors: string[];
            /** Valid */
            valid: boolean;
            /** Warnings */
            warnings: string[];
        };
        /** JobResult */
        JobResult: {
            /** Active */
            active: boolean;
            /** Adjustable */
            adjustable: boolean;
            /** Base Revision */
            base_revision: number | null;
            /** Block Reason */
            block_reason: string | null;
            /** Created At */
            created_at: string | null;
            /** Description */
            description: string | null;
            /** Exams Scheduled */
            exams_scheduled: number;
            /** Id */
            id: number;
            /** Kind */
            kind: string | null;
            /** Operator */
            operator: string | null;
            /** Parent Version Id */
            parent_version_id: number | null;
            /** Period Id */
            period_id: number | null;
            /** Publishable */
            publishable: boolean;
            /** Reason */
            reason: string | null;
            /** Revision */
            revision: number;
            /** Rollbackable */
            rollbackable: boolean;
            /** Solve Time */
            solve_time: string;
            /**
             * Status
             * @enum {string}
             */
            status: "draft" | "published" | "archived";
            /** Success */
            success: boolean | null;
            /** Undoable */
            undoable: boolean;
            validation: components["schemas"]["ScheduleValidation"] | null;
            /**
             * Validation Status
             * @enum {string}
             */
            validation_status: "passed" | "failed" | "unverified";
            /** Version Id */
            version_id: number;
            /** Version No */
            version_no: string;
            /** Violations */
            violations: string[];
        };
        /** LockRequest */
        LockRequest: {
            /** Exam Id */
            exam_id: number;
            /** Expected Revision */
            expected_revision: number;
            /** Is Locked */
            is_locked: boolean;
            /** Reason */
            reason: string;
        };
        /**
         * MajorCreate
         * @description 创建专业请求模型
         */
        MajorCreate: {
            /**
             * Name
             * @description 专业名称
             */
            name: string;
        };
        /**
         * MajorResponse
         * @description 专业响应模型
         */
        MajorResponse: {
            /** Created At */
            created_at?: string | null;
            /** Id */
            id: number;
            /**
             * Name
             * @description 专业名称
             */
            name: string;
            /** Updated At */
            updated_at?: string | null;
        };
        /**
         * MajorUpdate
         * @description 更新专业请求模型
         */
        MajorUpdate: {
            /**
             * Name
             * @description 专业名称
             */
            name?: string | null;
        };
        /** MoveExamTimeRequest */
        MoveExamTimeRequest: {
            /** Exam Id */
            exam_id: number;
            /** Expected Revision */
            expected_revision: number;
            /** New Time Slot Id */
            new_time_slot_id: number;
            /** Reason */
            reason: string;
        };
        /** OverviewExam */
        OverviewExam: {
            /** Classrooms */
            classrooms: components["schemas"]["ExamRoom"][];
            /** Course Id */
            course_id: number;
            /** Course Name */
            course_name: string;
            /** Course Type */
            course_type: string;
            /** Date Label */
            date_label: string | null;
            /** Day Name */
            day_name: string;
            /** Day Of Week */
            day_of_week: number | null;
            /** Exam Date */
            exam_date: string | null;
            /** Exam Id */
            exam_id: number | null;
            /** Exam Label */
            exam_label: string | null;
            /** Is Locked */
            is_locked: boolean;
            /** Slot Code */
            slot_code: string | null;
            /** Teachers */
            teachers: components["schemas"]["ExamPost"][];
            /** Time Range */
            time_range: string;
            /** Time Slot Id */
            time_slot_id: number | null;
            /** Total Students */
            total_students: number;
        };
        /**
         * OverviewMatrixResponse
         * @description 外层按实际日期或星期分组，内层以节次编码为键。
         */
        OverviewMatrixResponse: {
            /** Matrix */
            matrix: {
                [key: string]: {
                    [key: string]: components["schemas"]["OverviewExam"][];
                };
            };
        };
        /** PageWithStats[ClassroomResponse] */
        PageWithStats_ClassroomResponse_: {
            /** Items */
            items: components["schemas"]["ClassroomResponse"][];
            /** Limit */
            limit: number;
            /** Skip */
            skip: number;
            /** Stats */
            stats: {
                [key: string]: number;
            };
            /** Total */
            total: number;
        };
        /** PageWithStats[CourseListItem] */
        PageWithStats_CourseListItem_: {
            /** Items */
            items: components["schemas"]["CourseListItem"][];
            /** Limit */
            limit: number;
            /** Skip */
            skip: number;
            /** Stats */
            stats: {
                [key: string]: number;
            };
            /** Total */
            total: number;
        };
        /** PageWithStats[TeacherResponse] */
        PageWithStats_TeacherResponse_: {
            /** Items */
            items: components["schemas"]["TeacherResponse"][];
            /** Limit */
            limit: number;
            /** Skip */
            skip: number;
            /** Stats */
            stats: {
                [key: string]: number;
            };
            /** Total */
            total: number;
        };
        /**
         * PatrolEvent
         * @description 巡考按实际节次展示，同一教师在同节只显示一次。
         */
        PatrolEvent: {
            /** Classroom Id */
            classroom_id: number | null;
            /** Classroom Name */
            classroom_name: string | null;
            /** Date Label */
            date_label: string | null;
            /** Day Name */
            day_name: string;
            /** Day Of Week */
            day_of_week: number | null;
            /** Exam Date */
            exam_date: string | null;
            /** Max Slots */
            max_slots: number | null;
            /** Patrol Group Name */
            patrol_group_name: string | null;
            /** Role */
            role: string;
            /** Teacher Id */
            teacher_id: number;
            /** Teacher Name */
            teacher_name: string;
            /** Teacher Type */
            teacher_type: string | null;
        };
        /** PatrolMatrixResponse */
        PatrolMatrixResponse: {
            /** Group Colors */
            group_colors: {
                [key: string]: string;
            };
            /** Matrix */
            matrix: {
                [key: string]: {
                    [key: string]: components["schemas"]["PatrolEvent"][];
                };
            };
        };
        /** PatrolTeam */
        PatrolTeam: {
            /** Teacher Ids */
            teacher_ids: number[];
            /** Teacher Names */
            teacher_names: string[];
            /** Time Slot Id */
            time_slot_id: number;
        };
        /** PeriodInfo */
        PeriodInfo: {
            /** Active Version Id */
            active_version_id: number | null;
            /** Id */
            id: number;
            /** Revision */
            revision: number;
            /**
             * Start Date
             * Format: date
             */
            start_date: string;
            /** Weeks */
            weeks: number;
        };
        /** PeriodList */
        PeriodList: {
            /** Items */
            items: components["schemas"]["PeriodInfo"][];
            /** Total */
            total: number;
        };
        /** RedoPatrolRequest */
        RedoPatrolRequest: {
            /** Expected Revision */
            expected_revision: number;
            /** Reason */
            reason: string;
            /** Time Slot Id */
            time_slot_id: number;
        };
        /** ReportClass */
        ReportClass: {
            /** Class Id */
            class_id: number;
            /** Class Name */
            class_name: string;
            /** Student Count */
            student_count: number;
        };
        /** ReportExam */
        ReportExam: {
            /** Classrooms */
            classrooms: components["schemas"]["ReportRoom"][];
            /** Course Id */
            course_id: number;
            /** Course Name */
            course_name: string;
            /**
             * Course Type
             * @enum {string}
             */
            course_type: "major" | "public" | "common";
            /** Exam Label */
            exam_label: ("A" | "B") | null;
            /** Id */
            id: number;
            /** Is Locked */
            is_locked: boolean;
            /**
             * Status
             * @constant
             * @enum {string}
             */
            status: "scheduled";
            /** Teachers */
            teachers: components["schemas"]["ReportPost"][];
            time_slot: components["schemas"]["ReportSlot"];
        };
        /** ReportPost */
        ReportPost: {
            /** Classroom Id */
            classroom_id: number | null;
            /** Patrol Group Name */
            patrol_group_name: string | null;
            /**
             * Role
             * @enum {string}
             */
            role: "fixed" | "patrol";
            /** Teacher Id */
            teacher_id: number;
            /** Teacher Name */
            teacher_name: string;
        };
        /** ReportRoom */
        ReportRoom: {
            /** Capacity */
            capacity: number;
            /** Classes */
            classes: components["schemas"]["ReportClass"][];
            /** Classroom Id */
            classroom_id: number;
            /** Classroom Name */
            classroom_name: string;
            /** Total Students */
            total_students: number;
        };
        /** ReportSlot */
        ReportSlot: {
            /** Day Of Week */
            day_of_week: number;
            /** End Time */
            end_time: string;
            /** Exam Date */
            exam_date: string | null;
            /** Id */
            id: number;
            /** Period Id */
            period_id: number | null;
            /**
             * Slot Code
             * @enum {string}
             */
            slot_code: "T1" | "T2" | "T3" | "T4";
            /** Start Time */
            start_time: string;
        };
        /** Result[AssignedSlotList] */
        Result_AssignedSlotList_: {
            /**
             * Code
             * @constant
             * @enum {integer}
             */
            code: 0;
            data: components["schemas"]["AssignedSlotList"];
            /** Message */
            message: string;
        };
        /** Result[BasePage[ClassListItem]] */
        Result_BasePage_ClassListItem__: {
            /**
             * Code
             * @constant
             * @enum {integer}
             */
            code: 0;
            data: components["schemas"]["BasePage_ClassListItem_"];
            /** Message */
            message: string;
        };
        /** Result[BasePage[MajorResponse]] */
        Result_BasePage_MajorResponse__: {
            /**
             * Code
             * @constant
             * @enum {integer}
             */
            code: 0;
            data: components["schemas"]["BasePage_MajorResponse_"];
            /** Message */
            message: string;
        };
        /** Result[BasePage[StudentListItem]] */
        Result_BasePage_StudentListItem__: {
            /**
             * Code
             * @constant
             * @enum {integer}
             */
            code: 0;
            data: components["schemas"]["BasePage_StudentListItem_"];
            /** Message */
            message: string;
        };
        /** Result[BatchClassScheduleResponse] */
        Result_BatchClassScheduleResponse_: {
            /**
             * Code
             * @constant
             * @enum {integer}
             */
            code: 0;
            data: components["schemas"]["BatchClassScheduleResponse"];
            /** Message */
            message: string;
        };
        /** Result[ClassScheduleResponse] */
        Result_ClassScheduleResponse_: {
            /**
             * Code
             * @constant
             * @enum {integer}
             */
            code: 0;
            data: components["schemas"]["ClassScheduleResponse"];
            /** Message */
            message: string;
        };
        /** Result[ClassroomMatrixResponse] */
        Result_ClassroomMatrixResponse_: {
            /**
             * Code
             * @constant
             * @enum {integer}
             */
            code: 0;
            data: components["schemas"]["ClassroomMatrixResponse"];
            /** Message */
            message: string;
        };
        /** Result[ClearResult] */
        Result_ClearResult_: {
            /**
             * Code
             * @constant
             * @enum {integer}
             */
            code: 0;
            data: components["schemas"]["ClearResult"];
            /** Message */
            message: string;
        };
        /** Result[CourseExamsResponse] */
        Result_CourseExamsResponse_: {
            /**
             * Code
             * @constant
             * @enum {integer}
             */
            code: 0;
            data: components["schemas"]["CourseExamsResponse"];
            /** Message */
            message: string;
        };
        /** Result[ExamDetail] */
        Result_ExamDetail_: {
            /**
             * Code
             * @constant
             * @enum {integer}
             */
            code: 0;
            data: components["schemas"]["ExamDetail"];
            /** Message */
            message: string;
        };
        /** Result[ExamList] */
        Result_ExamList_: {
            /**
             * Code
             * @constant
             * @enum {integer}
             */
            code: 0;
            data: components["schemas"]["ExamList"];
            /** Message */
            message: string;
        };
        /** Result[ImportValidation] */
        Result_ImportValidation_: {
            /**
             * Code
             * @constant
             * @enum {integer}
             */
            code: 0;
            data: components["schemas"]["ImportValidation"];
            /** Message */
            message: string;
        };
        /** Result[OverviewMatrixResponse] */
        Result_OverviewMatrixResponse_: {
            /**
             * Code
             * @constant
             * @enum {integer}
             */
            code: 0;
            data: components["schemas"]["OverviewMatrixResponse"];
            /** Message */
            message: string;
        };
        /** Result[PageWithStats[ClassroomResponse]] */
        Result_PageWithStats_ClassroomResponse__: {
            /**
             * Code
             * @constant
             * @enum {integer}
             */
            code: 0;
            data: components["schemas"]["PageWithStats_ClassroomResponse_"];
            /** Message */
            message: string;
        };
        /** Result[PageWithStats[CourseListItem]] */
        Result_PageWithStats_CourseListItem__: {
            /**
             * Code
             * @constant
             * @enum {integer}
             */
            code: 0;
            data: components["schemas"]["PageWithStats_CourseListItem_"];
            /** Message */
            message: string;
        };
        /** Result[PageWithStats[TeacherResponse]] */
        Result_PageWithStats_TeacherResponse__: {
            /**
             * Code
             * @constant
             * @enum {integer}
             */
            code: 0;
            data: components["schemas"]["PageWithStats_TeacherResponse_"];
            /** Message */
            message: string;
        };
        /** Result[PatrolMatrixResponse] */
        Result_PatrolMatrixResponse_: {
            /**
             * Code
             * @constant
             * @enum {integer}
             */
            code: 0;
            data: components["schemas"]["PatrolMatrixResponse"];
            /** Message */
            message: string;
        };
        /** Result[PeriodList] */
        Result_PeriodList_: {
            /**
             * Code
             * @constant
             * @enum {integer}
             */
            code: 0;
            data: components["schemas"]["PeriodList"];
            /** Message */
            message: string;
        };
        /** Result[ScheduleJob] */
        Result_ScheduleJob_: {
            /**
             * Code
             * @constant
             * @enum {integer}
             */
            code: 0;
            data: components["schemas"]["ScheduleJob"];
            /** Message */
            message: string;
        };
        /** Result[ScheduleKPI] */
        Result_ScheduleKPI_: {
            /**
             * Code
             * @constant
             * @enum {integer}
             */
            code: 0;
            data: components["schemas"]["ScheduleKPI"];
            /** Message */
            message: string;
        };
        /** Result[SlotList[DatedSlot]] */
        Result_SlotList_DatedSlot__: {
            /**
             * Code
             * @constant
             * @enum {integer}
             */
            code: 0;
            data: components["schemas"]["SlotList_DatedSlot_"];
            /** Message */
            message: string;
        };
        /** Result[SlotList[SlotUsage]] */
        Result_SlotList_SlotUsage__: {
            /**
             * Code
             * @constant
             * @enum {integer}
             */
            code: 0;
            data: components["schemas"]["SlotList_SlotUsage_"];
            /** Message */
            message: string;
        };
        /** Result[TeacherDayDistributionResponse] */
        Result_TeacherDayDistributionResponse_: {
            /**
             * Code
             * @constant
             * @enum {integer}
             */
            code: 0;
            data: components["schemas"]["TeacherDayDistributionResponse"];
            /** Message */
            message: string;
        };
        /** Result[TeacherGanttResponse] */
        Result_TeacherGanttResponse_: {
            /**
             * Code
             * @constant
             * @enum {integer}
             */
            code: 0;
            data: components["schemas"]["TeacherGanttResponse"];
            /** Message */
            message: string;
        };
        /** Result[Union[ScheduleJob, NoneType]] */
        Result_Union_ScheduleJob__NoneType__: {
            /**
             * Code
             * @constant
             * @enum {integer}
             */
            code: 0;
            data: components["schemas"]["ScheduleJob"] | null;
            /** Message */
            message: string;
        };
        /** Result[VersionDetail] */
        Result_VersionDetail_: {
            /**
             * Code
             * @constant
             * @enum {integer}
             */
            code: 0;
            data: components["schemas"]["VersionDetail"];
            /** Message */
            message: string;
        };
        /** Result[VersionList] */
        Result_VersionList_: {
            /**
             * Code
             * @constant
             * @enum {integer}
             */
            code: 0;
            data: components["schemas"]["VersionList"];
            /** Message */
            message: string;
        };
        /** Result[VersionSwitch] */
        Result_VersionSwitch_: {
            /**
             * Code
             * @constant
             * @enum {integer}
             */
            code: 0;
            data: components["schemas"]["VersionSwitch"];
            /** Message */
            message: string;
        };
        /** RoomClass */
        RoomClass: {
            /** Class Id */
            class_id: number;
            /** Class Name */
            class_name: string;
            /** Student Count */
            student_count: number;
        };
        /**
         * ScheduleConfigUpdate
         * @description 更新排考配置请求
         */
        ScheduleConfigUpdate: {
            /**
             * Ab Major Preference
             * @description AB卷同专业集中偏好
             * @default false
             */
            ab_major_preference?: boolean;
            /**
             * Ab Major Tolerance
             * @description AB卷同专业集中人数均衡容忍度
             * @default 0.15
             */
            ab_major_tolerance?: number;
            /**
             * Classroom Priority Rules
             * @description 教室优先级规则
             */
            classroom_priority_rules?: Record<string, unknown>[];
            /**
             * Enable Day Continuity Constraint
             * @description 是否启用日期连续性约束
             * @default true
             */
            enable_day_continuity_constraint?: boolean;
            /**
             * Enable Max Days Constraint
             * @description 是否启用最大监考天数约束
             * @default true
             */
            enable_max_days_constraint?: boolean;
            /**
             * Exam Start Date
             * @description 考试起始日期
             */
            exam_start_date?: string | null;
            /**
             * Exam Weeks
             * @description 考试周数
             * @default 1
             */
            exam_weeks?: number;
            /**
             * Fixed Teachers Per Room
             * @description 每教室固定监考人数
             * @default 2
             */
            fixed_teachers_per_room?: number;
            /**
             * Max Days
             * @description 最大监考天数上限
             * @default 3
             */
            max_days?: number;
            /**
             * Patrol Group Rules
             * @description 流动监考分组规则
             */
            patrol_group_rules?: Record<string, unknown>[];
            /**
             * Patrol Teacher Count Per Slot Pair
             * @description 每时段对流动监考人数
             * @default 2
             */
            patrol_teacher_count_per_slot_pair?: number;
        };
        /** ScheduleJob */
        ScheduleJob: {
            /** Created At */
            created_at: string;
            /** Error */
            error?: string | null;
            /** Finished At */
            finished_at: string | null;
            /** Job Id */
            job_id: string;
            /** Period Id */
            period_id: number | null;
            /** Progress */
            progress: number;
            /** Request Key */
            request_key: string | null;
            result: components["schemas"]["JobResult"] | null;
            /** Stage */
            stage: string;
            /** Started At */
            started_at: string | null;
            /**
             * Status
             * @enum {string}
             */
            status: "pending" | "running" | "failed" | "completed" | "completed_with_violations" | "cancelled" | "timed_out";
        };
        /** ScheduleKPI */
        ScheduleKPI: {
            /** Assigned Teacher Slots */
            assigned_teacher_slots: number;
            /** Avg Classroom Load */
            avg_classroom_load: number;
            /** Classroom Utilization */
            classroom_utilization: number | null;
            /** Conflict Count */
            conflict_count: number | null;
            /** Pending Exams */
            pending_exams: number;
            /** Scheduled Exams */
            scheduled_exams: number;
            /** Student Flow */
            student_flow: number;
            /** Teacher Assignment Rate */
            teacher_assignment_rate: number | null;
            /** Total Exam Sessions */
            total_exam_sessions: number;
            /**
             * Validation Status
             * @enum {string}
             */
            validation_status: "passed" | "unverified";
        };
        /** ScheduleReport */
        ScheduleReport: {
            /** Exams */
            exams: components["schemas"]["ReportExam"][];
            /** Export Time */
            export_time: string;
            /** Patrol Teachers */
            patrol_teachers: components["schemas"]["PatrolTeam"][];
            /** Period Id */
            period_id: number | null;
            /** Teacher Workload */
            teacher_workload: components["schemas"]["TeacherWorkload"][];
            /** Total Exams */
            total_exams: number;
            /** Version Id */
            version_id: number | null;
            /** Version Status */
            version_status: ("draft" | "archived" | "published") | null;
        };
        /**
         * ScheduleRunRequest
         * @description 运行排考引擎请求
         */
        ScheduleRunRequest: {
            /**
             * Course Ids
             * @description 指定排考的课程ID列表 (None=全部)
             */
            course_ids?: number[] | null;
            /**
             * Enable Day Continuity Constraint
             * @description 是否启用日期连续性约束 (None=使用数据库配置)
             */
            enable_day_continuity_constraint?: boolean | null;
            /**
             * Enable Max Days Constraint
             * @description 是否启用最大监考天数约束 (None=使用数据库配置)
             */
            enable_max_days_constraint?: boolean | null;
            /**
             * Exam Start Date
             * @description 考试起始日期 (None=使用数据库配置)
             */
            exam_start_date?: string | null;
            /**
             * Exam Weeks
             * @description 考试周数 (None=使用数据库配置)
             */
            exam_weeks?: number | null;
            /**
             * Fixed Teachers Per Room
             * @description 每教室固定监考人数 (None=使用数据库配置)
             */
            fixed_teachers_per_room?: number | null;
            /**
             * Max Days
             * @description 最大监考天数上限 (None=使用数据库配置或引擎自动计算)
             */
            max_days?: number | null;
            /** Period Id */
            period_id?: number | null;
            /**
             * Request Key
             * @description 同一提交重试时沿用的请求编号
             */
            request_key?: string | null;
            /**
             * Strategy
             * @description 策略: full / public_only / major_only
             * @default full
             * @enum {string}
             */
            strategy?: "full" | "public_only" | "major_only";
        };
        /** ScheduleValidation */
        ScheduleValidation: {
            /** Issues */
            issues: components["schemas"]["ValidationIssue"][];
            /** Valid */
            valid: boolean;
        };
        /** SheetReport */
        SheetReport: {
            /** Entity */
            entity: string;
            /** Error Count */
            error_count: number;
            /** Errors */
            errors: string[];
            /** Label */
            label: string;
            /** Sheet Name */
            sheet_name: string;
            /** Success */
            success: boolean;
            /** Success Count */
            success_count: number;
            /** Total Count */
            total_count: number;
            /** Valid Count */
            valid_count: number;
            /** Warnings */
            warnings: string[];
        };
        /**
         * SingleImportResponse
         * @description 单表保留旧客户端使用的顶层计数。新客户端统一读取 data。
         */
        SingleImportResponse: {
            /** Code */
            code: number;
            data: components["schemas"]["ImportReport"];
            /** Error Count */
            error_count: number;
            /** Errors */
            errors: string[];
            /** Message */
            message: string;
            /** Success */
            success: boolean;
            /** Success Count */
            success_count: number;
            /** Warnings */
            warnings: string[];
        };
        /** SlotList[DatedSlot] */
        SlotList_DatedSlot_: {
            /** Items */
            items: components["schemas"]["DatedSlot"][];
            /** Period Id */
            period_id: number | null;
            /** Total */
            total: number;
        };
        /** SlotList[SlotUsage] */
        SlotList_SlotUsage_: {
            /** Items */
            items: components["schemas"]["SlotUsage"][];
            /** Period Id */
            period_id: number | null;
            /** Total */
            total: number;
        };
        /** SlotUsage */
        SlotUsage: {
            /** Created At */
            created_at?: string | null;
            /**
             * Date Label
             * @description 日期标签 (如 06-02)
             */
            date_label?: string | null;
            /** Day Name */
            day_name: string;
            /**
             * Day Of Week
             * @description 星期几 (1=周一, ..., 5=周五)
             */
            day_of_week: number;
            /**
             * End Time
             * @description 结束时间 (如 10:10)
             */
            end_time: string;
            /** Exam Count */
            exam_count: number;
            /**
             * Exam Date
             * @description 考试具体日期 (多周排考时使用)
             */
            exam_date?: string | null;
            /** Id */
            id: number;
            /**
             * Is Continuous
             * @description 是否与下一时段连续
             * @default true
             */
            is_continuous?: boolean;
            /** Is Fully Occupied */
            is_fully_occupied: boolean;
            /** Patrol Count */
            patrol_count: number;
            /**
             * Period Id
             * @description 考试批次，周模板和未归属的旧时段为空
             */
            period_id?: number | null;
            /**
             * Slot Code
             * @description 时段编码 (T1-T4)
             */
            slot_code: string;
            /**
             * Start Time
             * @description 开始时间 (如 08:30)
             */
            start_time: string;
            /** Updated At */
            updated_at?: string | null;
        };
        /**
         * StudentCreate
         * @description 创建学生请求模型
         */
        StudentCreate: {
            /**
             * Class Id
             * @description 所属班级ID
             */
            class_id: number;
            /**
             * Class Name
             * @description 班级名称（与grade二选一，优先于class_id）
             */
            class_name?: string | null;
            /**
             * Grade
             * @description 年级（与class_name配合使用）
             */
            grade?: number | null;
            /**
             * Name
             * @description 学生姓名
             */
            name: string;
            /**
             * Student No
             * @description 学号 (全局唯一)
             */
            student_no: string;
        };
        /** StudentListItem */
        StudentListItem: {
            /**
             * Class Id
             * @description 所属班级ID
             */
            class_id: number;
            /** Class Name */
            class_name: string | null;
            /** Created At */
            created_at?: string | null;
            /** Grade */
            grade: number | null;
            /** Id */
            id: number;
            /**
             * Name
             * @description 学生姓名
             */
            name: string;
            /**
             * Student No
             * @description 学号 (全局唯一)
             */
            student_no: string;
            /** Updated At */
            updated_at?: string | null;
        };
        /**
         * StudentUpdate
         * @description 更新学生请求模型
         */
        StudentUpdate: {
            /**
             * Class Id
             * @description 所属班级ID
             */
            class_id?: number | null;
            /**
             * Class Name
             * @description 班级名称（与grade配合使用）
             */
            class_name?: string | null;
            /**
             * Grade
             * @description 年级
             */
            grade?: number | null;
            /**
             * Name
             * @description 姓名
             */
            name?: string | null;
            /**
             * Student No
             * @description 学号
             */
            student_no?: string | null;
        };
        /** SwitchRequest */
        SwitchRequest: {
            /** Expected Revision */
            expected_revision: number;
            /** Reason */
            reason: string;
        };
        /** TeacherBatchTransferRequest */
        TeacherBatchTransferRequest: {
            /** Exam Ids */
            exam_ids?: number[] | null;
            /** Expected Revision */
            expected_revision: number;
            /** From Teacher Id */
            from_teacher_id: number;
            /** Reason */
            reason: string;
            /** To Teacher Id */
            to_teacher_id: number;
        };
        /**
         * TeacherCreate
         * @description 创建教师请求模型
         */
        TeacherCreate: {
            /**
             * Current Slots
             * @description 当前已排监考场次
             * @default 0
             */
            current_slots?: number;
            /**
             * Is Active
             * @description 是否启用
             * @default true
             */
            is_active?: boolean;
            /**
             * Max Slots
             * @description 最大监考场次上限
             * @default 0
             */
            max_slots?: number;
            /**
             * Name
             * @description 教师姓名
             */
            name: string;
            /**
             * @description 教师类型: full_time(专任), part_time(兼职)
             * @default full_time
             */
            teacher_type?: components["schemas"]["TeacherType"];
        };
        /** TeacherDay */
        TeacherDay: {
            /** Date */
            date: string;
            /** Day Name */
            day_name: string;
            /** Slot Code */
            slot_code: string;
        };
        /**
         * TeacherDayDistributionItem
         * @description 固定监考按节计，巡考按同一实际日期的半天计。
         */
        TeacherDayDistributionItem: {
            /** Day List */
            day_list: components["schemas"]["TeacherDay"][];
            /** Fixed Count */
            fixed_count: number;
            /** Patrol Count */
            patrol_count: number;
            /** Teacher Id */
            teacher_id: number;
            /** Teacher Name */
            teacher_name: string;
            /** Total Events */
            total_events: number;
            /** Unique Days Count */
            unique_days_count: number;
        };
        /** TeacherDayDistributionResponse */
        TeacherDayDistributionResponse: {
            /** Teachers */
            teachers: components["schemas"]["TeacherDayDistributionItem"][];
        };
        /** TeacherEvent */
        TeacherEvent: {
            /** Assigned Classroom */
            assigned_classroom: string | null;
            /** Class Names */
            class_names: string[];
            /** Classrooms */
            classrooms: string[];
            /** Course Id */
            course_id: number;
            /** Course Name */
            course_name: string;
            /** Course Type */
            course_type: string;
            /** Date Label */
            date_label: string | null;
            /** Day Name */
            day_name: string;
            /** Day Of Week */
            day_of_week: number | null;
            /** Exam Date */
            exam_date: string | null;
            /** Exam Id */
            exam_id: number | null;
            /** Exam Label */
            exam_label: string | null;
            /** Is Locked */
            is_locked: boolean;
            /** Patrol Group Name */
            patrol_group_name: string | null;
            /** Role */
            role: string;
            /** Room Details */
            room_details: components["schemas"]["TeacherRoom"][];
            /** Slot Code */
            slot_code: string | null;
            /** Student Count */
            student_count: number;
            /** Time Range */
            time_range: string;
            /** Time Slot Id */
            time_slot_id: number | null;
        };
        /** TeacherGanttItem */
        TeacherGanttItem: {
            /** Events */
            events: components["schemas"]["TeacherEvent"][];
            /** Max Slots */
            max_slots: number | null;
            /** Teacher Id */
            teacher_id: number;
            /** Teacher Name */
            teacher_name: string;
            /** Teacher Type */
            teacher_type: string | null;
        };
        /** TeacherGanttResponse */
        TeacherGanttResponse: {
            /** Teachers */
            teachers: components["schemas"]["TeacherGanttItem"][];
        };
        /**
         * TeacherResponse
         * @description 教师响应模型 (含ID和时间戳)
         */
        TeacherResponse: {
            /** Created At */
            created_at?: string | null;
            /**
             * Current Slots
             * @description 当前已排监考场次
             * @default 0
             */
            current_slots?: number;
            /** Id */
            id: number;
            /**
             * Is Active
             * @description 是否启用
             * @default true
             */
            is_active?: boolean;
            /**
             * Max Slots
             * @description 最大监考场次上限
             * @default 0
             */
            max_slots?: number;
            /**
             * Name
             * @description 教师姓名
             */
            name: string;
            /**
             * @description 教师类型: full_time(专任), part_time(兼职)
             * @default full_time
             */
            teacher_type?: components["schemas"]["TeacherType"];
            /** Updated At */
            updated_at?: string | null;
        };
        /** TeacherRoom */
        TeacherRoom: {
            /** Class Names */
            class_names: string[];
            /** Classroom */
            classroom: string;
            /** Student Count */
            student_count: number;
        };
        /** TeacherSwapRequest */
        TeacherSwapRequest: {
            /** Exam A Id */
            exam_a_id: number;
            /** Exam B Id */
            exam_b_id: number;
            /** Expected Revision */
            expected_revision: number;
            /** Reason */
            reason: string;
            /** Teacher A Id */
            teacher_a_id: number;
            /** Teacher B Id */
            teacher_b_id: number;
        };
        /** TeacherTransferRequest */
        TeacherTransferRequest: {
            /** Exam Id */
            exam_id: number;
            /** Expected Revision */
            expected_revision: number;
            /** From Teacher Id */
            from_teacher_id: number;
            /** Reason */
            reason: string;
            /** Role */
            role?: ("fixed" | "patrol") | null;
            /** To Teacher Id */
            to_teacher_id: number;
        };
        /**
         * TeacherType
         * @description 教师类型枚举
         * @enum {string}
         */
        TeacherType: "full_time" | "part_time";
        /**
         * TeacherUpdate
         * @description 更新教师请求模型 (所有字段可选)
         */
        TeacherUpdate: {
            /**
             * Is Active
             * @description 是否启用
             */
            is_active?: boolean | null;
            /**
             * Max Slots
             * @description 最大监考场次上限
             */
            max_slots?: number | null;
            /**
             * Name
             * @description 教师姓名
             */
            name?: string | null;
            /** @description 教师类型 */
            teacher_type?: components["schemas"]["TeacherType"] | null;
        };
        /** TeacherWorkload */
        TeacherWorkload: {
            /** Fixed Count */
            fixed_count: number;
            /** Patrol Count */
            patrol_count: number;
            /** Teacher Id */
            teacher_id: number;
            /** Teacher Name */
            teacher_name: string;
            /** Total Slots */
            total_slots: number;
        };
        /**
         * TimeSlotGenerateRequest
         * @description 生成考试时段请求
         */
        TimeSlotGenerateRequest: {
            /**
             * New Period
             * @description 管理员显式另建日期不重叠的批次
             * @default false
             */
            new_period?: boolean;
            /**
             * Start Date
             * Format: date
             * @description 考试起始日期 (必须是周一)
             */
            start_date: string;
            /**
             * Weeks
             * @description 考试周数 (1-4)
             * @default 1
             */
            weeks?: number;
        };
        /** UndoRequest */
        UndoRequest: {
            /** Expected Revision */
            expected_revision: number;
            /** Operation Id */
            operation_id?: number | null;
            /**
             * Reason
             * @default 撤销最近调整
             */
            reason?: string;
        };
        /** ValidationError */
        ValidationError: {
            /** Location */
            loc: (string | number)[];
            /** Message */
            msg: string;
            /** Error Type */
            type: string;
        };
        /** ValidationIssue */
        ValidationIssue: {
            /** Actual */
            actual: unknown;
            /** Code */
            code: string;
            /** Message */
            message: string;
            /** Objects */
            objects: Record<string, unknown>;
            /** Required */
            required: unknown;
            /**
             * Severity
             * @default error
             */
            severity?: string;
        };
        /** VersionDetail */
        VersionDetail: {
            /** Active */
            active: boolean;
            /** Adjustable */
            adjustable: boolean;
            /** Base Revision */
            base_revision: number | null;
            /** Block Reason */
            block_reason: string | null;
            /** Created At */
            created_at: string | null;
            /** Description */
            description: string | null;
            /** Id */
            id: number;
            /** Kind */
            kind: string | null;
            /** Operator */
            operator: string | null;
            /** Parent Version Id */
            parent_version_id: number | null;
            /** Period Id */
            period_id: number | null;
            /** Publishable */
            publishable: boolean;
            /** Reason */
            reason: string | null;
            /** Revision */
            revision: number;
            /** Rollbackable */
            rollbackable: boolean;
            /** Snapshot */
            snapshot: Record<string, unknown> | null;
            /**
             * Status
             * @enum {string}
             */
            status: "draft" | "published" | "archived";
            /** Success */
            success: boolean | null;
            /** Undoable */
            undoable: boolean;
            validation: components["schemas"]["ScheduleValidation"] | null;
            /**
             * Validation Status
             * @enum {string}
             */
            validation_status: "passed" | "failed" | "unverified";
            /** Version No */
            version_no: string;
        };
        /** VersionList */
        VersionList: {
            /** Active Version Id */
            active_version_id: number | null;
            /** Items */
            items: components["schemas"]["VersionSummary"][];
            /** Revision */
            revision: number;
            /** Total */
            total: number;
        };
        /** VersionSummary */
        VersionSummary: {
            /** Active */
            active: boolean;
            /** Adjustable */
            adjustable: boolean;
            /** Base Revision */
            base_revision: number | null;
            /** Block Reason */
            block_reason: string | null;
            /** Created At */
            created_at: string | null;
            /** Description */
            description: string | null;
            /** Id */
            id: number;
            /** Kind */
            kind: string | null;
            /** Operator */
            operator: string | null;
            /** Parent Version Id */
            parent_version_id: number | null;
            /** Period Id */
            period_id: number | null;
            /** Publishable */
            publishable: boolean;
            /** Reason */
            reason: string | null;
            /** Revision */
            revision: number;
            /** Rollbackable */
            rollbackable: boolean;
            /**
             * Status
             * @enum {string}
             */
            status: "draft" | "published" | "archived";
            /** Success */
            success: boolean | null;
            /** Undoable */
            undoable: boolean;
            /**
             * Validation Status
             * @enum {string}
             */
            validation_status: "passed" | "failed" | "unverified";
            /** Version No */
            version_no: string;
        };
        /** VersionSwitch */
        VersionSwitch: {
            /** Operation Id */
            operation_id: number;
            /** Parent Version Id */
            parent_version_id: number | null;
            /** Period Id */
            period_id: number;
            /** Replayed */
            replayed: boolean;
            /** Revision */
            revision: number;
            /** Version Id */
            version_id: number;
        };
    };
    responses: never;
    parameters: never;
    requestBodies: never;
    headers: never;
    pathItems: never;
}
export type $defs = Record<string, never>;
export interface operations {
    get_available_teachers_api_adjustments_available_teachers_get: {
        parameters: {
            query: {
                time_slot_id: number;
                exclude_teacher_id?: number | null;
                role?: "fixed" | "patrol";
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    change_classroom_endpoint_api_adjustments_change_classroom_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ChangeClassroomRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    change_teacher_endpoint_api_adjustments_change_teacher_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ChangeTeacherRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    move_exam_time_endpoint_api_adjustments_move_exam_time_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["MoveExamTimeRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    redo_patrol_endpoint_api_adjustments_redo_patrol_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["RedoPatrolRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    set_lock_api_adjustments_set_lock_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["LockRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    teacher_batch_transfer_endpoint_api_adjustments_teacher_batch_transfer_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["TeacherBatchTransferRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    teacher_swap_endpoint_api_adjustments_teacher_swap_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["TeacherSwapRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    teacher_transfer_endpoint_api_adjustments_teacher_transfer_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["TeacherTransferRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    undo_last_endpoint_api_adjustments_undo_last_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["UndoRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_audit_logs_api_audit_logs__get: {
        parameters: {
            query?: {
                /** @description 按操作类型过滤 */
                action?: string | null;
                /** @description 按实体类型过滤 */
                entity_type?: string | null;
                /** @description 按实体ID过滤 */
                entity_id?: number | null;
                /** @description 按操作人过滤 */
                operator?: string | null;
                /** @description 起始日期 (YYYY-MM-DD) */
                date_from?: string | null;
                /** @description 结束日期 (YYYY-MM-DD) */
                date_to?: string | null;
                skip?: number;
                limit?: number;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": Record<string, unknown>;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    chat_message_get_api_chat_message_get: {
        parameters: {
            query: {
                message: string;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    chat_status_api_chat_status_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
        };
    };
    chat_stream_api_chat_stream_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ChatRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_classes_api_classes__get: {
        parameters: {
            query?: {
                skip?: number;
                limit?: number;
                /** @description 按专业过滤 */
                major_id?: number | null;
                /** @description 按年级过滤 */
                grade?: number | null;
                /** @description 按名称搜索 */
                search?: string | null;
                /** @description 返回所有记录 */
                all?: boolean;
                /** @description 搜索时同时匹配专业名称 */
                include_major?: boolean;
                /** @description 严格匹配班名，用于按班名和年级查找 */
                exact_name?: string | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Result_BasePage_ClassListItem__"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_class_api_classes__post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ClassCreate"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": Record<string, unknown>;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_class_api_classes__class_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                class_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": Record<string, unknown>;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_class_api_classes__class_id__put: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                class_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ClassUpdate"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": Record<string, unknown>;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    delete_class_api_classes__class_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                class_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": Record<string, unknown>;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_classrooms_api_classrooms__get: {
        parameters: {
            query?: {
                skip?: number;
                limit?: number;
                /** @description 按名称搜索 */
                search?: string | null;
                /** @description 按教学楼过滤 */
                building?: string | null;
                /** @description 按启用状态过滤 */
                is_active?: boolean | null;
                /** @description 返回所有记录 */
                all?: boolean;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Result_PageWithStats_ClassroomResponse__"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_classroom_api_classrooms__post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ClassroomCreate"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": Record<string, unknown>;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_classroom_api_classrooms__classroom_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                classroom_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": Record<string, unknown>;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_classroom_api_classrooms__classroom_id__put: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                classroom_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ClassroomUpdate"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": Record<string, unknown>;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    delete_classroom_api_classrooms__classroom_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                classroom_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": Record<string, unknown>;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_classroom_exams_api_classrooms__classroom_id__exams_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                classroom_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": Record<string, unknown>;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    toggle_classroom_active_api_classrooms__classroom_id__toggle_active_patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                classroom_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": Record<string, unknown>;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_courses_api_courses__get: {
        parameters: {
            query?: {
                skip?: number;
                limit?: number;
                /** @description 按类型过滤 public/major */
                course_type?: string | null;
                /** @description 按名称搜索 */
                search?: string | null;
                /** @description 返回所有记录 */
                all?: boolean;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Result_PageWithStats_CourseListItem__"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_course_api_courses__post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CourseCreate"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": Record<string, unknown>;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    assigned_slots_api_courses_assigned_slots_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Result_AssignedSlotList_"];
                };
            };
        };
    };
    get_course_api_courses__course_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                course_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": Record<string, unknown>;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_course_api_courses__course_id__put: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                course_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CourseUpdate"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": Record<string, unknown>;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    delete_course_api_courses__course_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                course_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": Record<string, unknown>;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_course_classes_api_courses__course_id__classes_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                course_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": Record<string, unknown>;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_course_exams_api_courses__course_id__exams_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                course_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": Record<string, unknown>;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    link_class_to_course_api_courses__course_id__link_class_post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                course_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["CourseClassLink"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": Record<string, unknown>;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    mark_course_ab_api_courses__course_id__mark_ab_patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                course_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": Record<string, unknown>;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    unlink_class_from_course_api_courses__course_id__unlink_class__class_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                course_id: number;
                class_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": Record<string, unknown>;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_exams_api_exams__get: {
        parameters: {
            query?: {
                time_slot_id?: number | null;
                course_id?: number | null;
                status?: components["schemas"]["ExamStatus"] | null;
                course_type?: string | null;
                /** @description 实际考试日期或星期，例如 2026-06-01 或周一 */
                date?: string | null;
                search?: string | null;
                skip?: number;
                limit?: number;
                /** @description 指定版本时读取其快照，否则查询现行考表 */
                version_id?: number | null;
                /** @description 限制到指定考试批次 */
                period_id?: number | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Result_ExamList_"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_batch_class_schedule_api_exams_classes_batch_schedule_get: {
        parameters: {
            query?: {
                /** @description 指定版本时读取其快照，否则查询现行考表 */
                version_id?: number | null;
                /** @description 限制到指定考试批次 */
                period_id?: number | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Result_BatchClassScheduleResponse_"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_class_schedule_api_exams_classes__class_id__schedule_get: {
        parameters: {
            query?: {
                /** @description 指定版本时读取其快照，否则查询现行考表 */
                version_id?: number | null;
                /** @description 限制到指定考试批次 */
                period_id?: number | null;
            };
            header?: never;
            path: {
                class_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Result_ClassScheduleResponse_"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_classroom_matrix_api_exams_classrooms_matrix_get: {
        parameters: {
            query?: {
                /** @description 指定版本时读取其快照，否则查询现行考表 */
                version_id?: number | null;
                /** @description 限制到指定考试批次 */
                period_id?: number | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Result_ClassroomMatrixResponse_"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_course_exam_detail_api_exams_courses__course_id__detail_get: {
        parameters: {
            query?: {
                /** @description 指定版本时读取其快照，否则查询现行考表 */
                version_id?: number | null;
                /** @description 限制到指定考试批次 */
                period_id?: number | null;
            };
            header?: never;
            path: {
                course_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Result_CourseExamsResponse_"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_exam_overview_matrix_api_exams_overview_matrix_get: {
        parameters: {
            query?: {
                /** @description 指定版本时读取其快照，否则查询现行考表 */
                version_id?: number | null;
                /** @description 限制到指定考试批次 */
                period_id?: number | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Result_OverviewMatrixResponse_"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_patrol_matrix_api_exams_patrol_matrix_get: {
        parameters: {
            query?: {
                /** @description 指定版本时读取其快照，否则查询现行考表 */
                version_id?: number | null;
                /** @description 限制到指定考试批次 */
                period_id?: number | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Result_PatrolMatrixResponse_"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_teacher_day_distribution_api_exams_teachers_day_distribution_get: {
        parameters: {
            query?: {
                /** @description 指定版本时读取其快照，否则查询现行考表 */
                version_id?: number | null;
                /** @description 限制到指定考试批次 */
                period_id?: number | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Result_TeacherDayDistributionResponse_"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_teacher_gantt_api_exams_teachers_gantt_get: {
        parameters: {
            query?: {
                /** @description 指定版本时读取其快照，否则查询现行考表 */
                version_id?: number | null;
                /** @description 限制到指定考试批次 */
                period_id?: number | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Result_TeacherGanttResponse_"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_course_exam_detail_api_exams__course_id__exams_get: {
        parameters: {
            query?: {
                /** @description 指定版本时读取其快照，否则查询现行考表 */
                version_id?: number | null;
                /** @description 限制到指定考试批次 */
                period_id?: number | null;
            };
            header?: never;
            path: {
                course_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Result_CourseExamsResponse_"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_exam_api_exams__exam_id__get: {
        parameters: {
            query?: {
                /** @description 指定版本时读取其快照，否则查询现行考表 */
                version_id?: number | null;
                /** @description 限制到指定考试批次 */
                period_id?: number | null;
            };
            header?: never;
            path: {
                exam_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Result_ExamDetail_"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    health_check_api_health_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": Record<string, unknown>;
                };
            };
        };
    };
    batch_delete_api_import_export_batch_delete__entity__post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                entity: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["BatchDeleteRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": Record<string, unknown>;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    clear_all_data_api_import_export_clear_data_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ClearDataRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Result_ClearResult_"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    export_excel_file_api_import_export_export_excel_get: {
        parameters: {
            query?: {
                /** @description 不传读取现行考表，指定编号只读取该版本的明细 */
                version_id?: number | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": string;
                };
            };
            /** @description 版本不存在 */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description 没有完整可还原的排考明细 */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    export_json_file_api_import_export_export_json_get: {
        parameters: {
            query?: {
                /** @description 不传读取现行考表，指定编号只读取该版本的明细 */
                version_id?: number | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ExportResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    export_sql_file_api_import_export_export_sql_get: {
        parameters: {
            query?: {
                /** @description 不传读取现行考表，指定编号只读取该版本的明细 */
                version_id?: number | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "text/plain": string;
                };
            };
            /** @description 版本不存在 */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description 没有完整可还原的排考明细 */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    export_teacher_stats_file_api_import_export_export_teacher_stats_get: {
        parameters: {
            query?: {
                /** @description 不传读取现行考表，指定编号只读取该版本的明细 */
                version_id?: number | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": string;
                };
            };
            /** @description 版本不存在 */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description 没有完整可还原的排考明细 */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    import_excel_all_endpoint_api_import_export_import_excel_all_post: {
        parameters: {
            query?: {
                dry_run?: boolean;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "multipart/form-data": components["schemas"]["Body_import_excel_all_endpoint_api_import_export_import_excel_all_post"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ImportResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    import_excel_endpoint_api_import_export_import_excel__entity__post: {
        parameters: {
            query?: {
                dry_run?: boolean;
            };
            header?: never;
            path: {
                entity: string;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "multipart/form-data": components["schemas"]["Body_import_excel_endpoint_api_import_export_import_excel__entity__post"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SingleImportResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    import_classrooms_api_import_export_import_classrooms_post: {
        parameters: {
            query?: {
                dry_run?: boolean;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "multipart/form-data": components["schemas"]["Body_import_classrooms_api_import_export_import_classrooms_post"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SingleImportResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    import_course_classes_api_import_export_import_course_classes_post: {
        parameters: {
            query?: {
                dry_run?: boolean;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "multipart/form-data": components["schemas"]["Body_import_course_classes_api_import_export_import_course_classes_post"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SingleImportResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    import_courses_api_import_export_import_courses_post: {
        parameters: {
            query?: {
                dry_run?: boolean;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "multipart/form-data": components["schemas"]["Body_import_courses_api_import_export_import_courses_post"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SingleImportResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    import_students_api_import_export_import_students_post: {
        parameters: {
            query?: {
                dry_run?: boolean;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "multipart/form-data": components["schemas"]["Body_import_students_api_import_export_import_students_post"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SingleImportResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    import_teachers_api_import_export_import_teachers_post: {
        parameters: {
            query?: {
                dry_run?: boolean;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "multipart/form-data": components["schemas"]["Body_import_teachers_api_import_export_import_teachers_post"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["SingleImportResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    validate_data_api_import_export_import_validate_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Result_ImportValidation_"];
                };
            };
        };
    };
    init_time_slots_api_import_export_init_time_slots_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": Record<string, unknown>;
                };
            };
        };
    };
    download_all_in_one_template_api_import_export_templates_all_in_one_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": string;
                };
            };
            /** @description 版本不存在 */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description 没有完整可还原的排考明细 */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    download_template_api_import_export_templates__entity__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                entity: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": string;
                };
            };
            /** @description 版本不存在 */
            404: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description 没有完整可还原的排考明细 */
            409: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_kpi_data_api_kpi__get: {
        parameters: {
            query?: {
                /** @description 指定版本时读取其快照，否则查询现行考表 */
                version_id?: number | null;
                /** @description 限制到指定考试批次 */
                period_id?: number | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Result_ScheduleKPI_"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_majors_api_majors__get: {
        parameters: {
            query?: {
                skip?: number;
                limit?: number;
                /** @description 按名称搜索 */
                search?: string | null;
                /** @description 返回所有记录 */
                all?: boolean;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Result_BasePage_MajorResponse__"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_major_api_majors__post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["MajorCreate"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": Record<string, unknown>;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_major_api_majors__major_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                major_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": Record<string, unknown>;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_major_api_majors__major_id__put: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                major_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["MajorUpdate"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": Record<string, unknown>;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    delete_major_api_majors__major_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                major_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": Record<string, unknown>;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_major_classes_exam_counts_api_majors__major_id__classes_exam_counts_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                major_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": Record<string, unknown>;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    apply_schedule_version_api_scheduler_apply__version_id__post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                version_id: number;
            };
            cookie?: never;
        };
        requestBody?: {
            content: {
                "application/json": components["schemas"]["SwitchRequest"] | null;
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Result_VersionSwitch_"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    cancel_scheduler_job_api_scheduler_cancel__job_id__post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                job_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Result_ScheduleJob_"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_schedule_config_api_scheduler_config_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": Record<string, unknown>;
                };
            };
        };
    };
    update_schedule_config_api_scheduler_config_put: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ScheduleConfigUpdate"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": Record<string, unknown>;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    latest_scheduler_job_api_scheduler_latest_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Result_Union_ScheduleJob__NoneType__"];
                };
            };
        };
    };
    rollback_schedule_version_api_scheduler_rollback__version_id__post: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                version_id: number;
            };
            cookie?: never;
        };
        requestBody?: {
            content: {
                "application/json": components["schemas"]["SwitchRequest"] | null;
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Result_VersionSwitch_"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    run_scheduler_api_scheduler_run_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["ScheduleRunRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            202: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Result_ScheduleJob_"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_scheduler_status_api_scheduler_status__job_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                job_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Result_ScheduleJob_"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_schedule_versions_api_scheduler_versions_get: {
        parameters: {
            query?: {
                period_id?: number | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Result_VersionList_"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_schedule_version_api_scheduler_versions__version_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                version_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Result_VersionDetail_"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    delete_schedule_version_api_scheduler_versions__version_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                version_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": Record<string, unknown>;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    current_session_api_session_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Identity"];
                };
            };
        };
    };
    list_students_api_students__get: {
        parameters: {
            query?: {
                skip?: number;
                limit?: number;
                /** @description 按班级过滤 */
                class_id?: number | null;
                /** @description 按学号或姓名搜索 */
                search?: string | null;
                /** @description 返回所有记录 */
                all?: boolean;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Result_BasePage_StudentListItem__"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_student_api_students__post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["StudentCreate"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": Record<string, unknown>;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_student_api_students__student_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                student_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": Record<string, unknown>;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_student_api_students__student_id__put: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                student_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["StudentUpdate"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": Record<string, unknown>;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    delete_student_api_students__student_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                student_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": Record<string, unknown>;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_teachers_api_teachers__get: {
        parameters: {
            query?: {
                /** @description 跳过记录数 */
                skip?: number;
                /** @description 每页记录数 */
                limit?: number;
                /** @description 按姓名搜索 */
                search?: string | null;
                /** @description 按类型过滤 */
                teacher_type?: components["schemas"]["TeacherType"] | null;
                /** @description 按启用状态过滤 */
                is_active?: boolean | null;
                /** @description 返回所有记录，忽略分页 */
                all?: boolean;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Result_PageWithStats_TeacherResponse__"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_teacher_api_teachers__post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["TeacherCreate"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": Record<string, unknown>;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_teacher_workload_api_teachers_workload_stats_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": Record<string, unknown>;
                };
            };
        };
    };
    get_teacher_api_teachers__teacher_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                teacher_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": Record<string, unknown>;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    update_teacher_api_teachers__teacher_id__put: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                teacher_id: number;
            };
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["TeacherUpdate"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": Record<string, unknown>;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    delete_teacher_api_teachers__teacher_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                teacher_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": Record<string, unknown>;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_teacher_exams_api_teachers__teacher_id__exams_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                teacher_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": Record<string, unknown>;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    toggle_teacher_active_api_teachers__teacher_id__toggle_active_patch: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                teacher_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": Record<string, unknown>;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_time_slots_api_time_slots__get: {
        parameters: {
            query?: {
                /** @description 按星期过滤 */
                day_of_week?: number | null;
                /** @description 考试批次 */
                period_id?: number | null;
                skip?: number;
                /** @description 省略时不限制条数 */
                limit?: number | null;
                /** @description 按日期、星期、节次或时间搜索 */
                search?: string | null;
                /** @description 仅查询无日期周模板 */
                templates_only?: boolean;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Result_SlotList_SlotUsage__"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    generate_time_slots_api_time_slots_generate_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["TimeSlotGenerateRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Result_SlotList_DatedSlot__"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_time_slot_overview_api_time_slots_overview_get: {
        parameters: {
            query?: {
                /** @description 考试批次 */
                period_id?: number | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": Record<string, unknown>;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    list_periods_api_time_slots_periods_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Result_PeriodList_"];
                };
            };
        };
    };
    delete_time_slot_api_time_slots__time_slot_id__delete: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                time_slot_id: number;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": Record<string, unknown>;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    teacher_batch_transfer_endpoint_api_transfer_batch_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["TeacherBatchTransferRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_transfer_history_api_transfer_history_get: {
        parameters: {
            query?: {
                page?: number;
                page_size?: number;
                period_id?: number | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    teacher_swap_endpoint_api_transfer_swap_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["TeacherSwapRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    teacher_transfer_endpoint_api_transfer_transfer_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["TeacherTransferRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    undo_transfer_api_transfer_undo__operation_id__post: {
        parameters: {
            query?: {
                expected_revision?: number | null;
            };
            header?: never;
            path: {
                operation_id: number;
            };
            cookie?: never;
        };
        requestBody?: {
            content: {
                "application/json": components["schemas"]["UndoRequest"] | null;
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
}
