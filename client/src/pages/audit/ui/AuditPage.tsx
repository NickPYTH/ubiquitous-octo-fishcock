import {Button, Input, Popconfirm, Result, Select, Space, Spin, Table, Tabs, Tag, Typography, Upload} from "antd";
import type {UploadProps} from "antd";
import {useState} from "react";
import {Link, useParams} from "react-router-dom";
import {auditApi, Finding, FindingStatus, STATUS_LABEL} from "entities/audit";
import {errorDetail} from "shared/api/errorText";
import {mediaUrl} from "shared/config/mediaUrl";

const STATUS_OPTIONS = (Object.keys(STATUS_LABEL) as FindingStatus[]).map((value) => ({
    value,
    label: STATUS_LABEL[value],
}));

function statusColor(status: FindingStatus): string {
    if (status === "compliant") return "green";
    if (status === "partial") return "gold";
    if (status === "non_compliant" || status === "not_found") return "red";
    return "default";
}

export const AuditPage = () => {
    const params = useParams();
    const auditId = Number(params.auditId);
    const {data, isLoading, error} = auditApi.useGetAuditQuery(auditId, {skip: !auditId});
    const {data: report} = auditApi.useGetReportQuery(auditId, {skip: !auditId});
    const [uploadDocument, {isLoading: uploading}] = auditApi.useUploadDocumentMutation();
    const [deleteDocument] = auditApi.useDeleteDocumentMutation();
    const [updateFinding] = auditApi.useUpdateFindingMutation();
    const [title, setTitle] = useState("");
    const [uploadError, setUploadError] = useState("");

    if (!auditId) {
        return <Result status="404" title="Проверка не найдена"/>;
    }
    if (isLoading) {
        return <Spin/>;
    }
    if (error || !data) {
        return <Result status="404" title="Проверка не найдена" extra={<Link to="/">К списку</Link>}/>;
    }

    const beforeUpload: UploadProps["beforeUpload"] = async (file) => {
        setUploadError("");
        const extension = file.name.split(".").pop()?.toLowerCase();
        if (extension !== "pdf" && extension !== "docx") {
            setUploadError("Нужен файл PDF или DOCX");
            return Upload.LIST_IGNORE;
        }
        if (file.size > 20 * 1024 * 1024) {
            setUploadError("Файл больше 20 МБ");
            return Upload.LIST_IGNORE;
        }
        try {
            await uploadDocument({auditId, file, title}).unwrap();
            setTitle("");
        } catch (caught) {
            setUploadError(errorDetail(caught, "Не удалось загрузить документ"));
        }
        return Upload.LIST_IGNORE;
    };

    const saveFinding = (finding: Finding, patch: Partial<Pick<Finding, "status" | "quote" | "comment">>) => {
        void updateFinding({
            auditId,
            findingId: finding.id,
            status: patch.status ?? finding.status,
            quote: patch.quote ?? finding.quote,
            comment: patch.comment ?? finding.comment,
        });
    };

    return (
        <div>
            <Typography.Title level={3} style={{marginBottom: 4}}>{data.name}</Typography.Title>
            <Typography.Paragraph type="secondary">{data.description || "Без описания"}</Typography.Paragraph>
            <Tabs
                items={[
                    {
                        key: "documents",
                        label: `Документы (${data.documents.length})`,
                        children: (
                            <div>
                                <Space style={{marginBottom: 16}} align="start">
                                    <Input
                                        placeholder="Название документа"
                                        value={title}
                                        onChange={(event) => setTitle(event.target.value)}
                                        style={{width: 280}}
                                    />
                                    <Upload beforeUpload={beforeUpload} showUploadList={false} accept=".pdf,.docx">
                                        <Button type="primary" loading={uploading}>Загрузить PDF или DOCX</Button>
                                    </Upload>
                                </Space>
                                {uploadError && <Typography.Paragraph type="danger">{uploadError}</Typography.Paragraph>}
                                <Table
                                    rowKey="id"
                                    pagination={false}
                                    dataSource={data.documents}
                                    locale={{emptyText: "Документы ещё не загружены"}}
                                    columns={[
                                        {title: "Название", dataIndex: "title"},
                                        {title: "Файл", dataIndex: "original_name"},
                                        {
                                            title: "Текст",
                                            dataIndex: "has_text",
                                            render: (hasText: boolean) => hasText ? "Извлечён" : "Не извлечён",
                                        },
                                        {
                                            title: "",
                                            render: (_, document) => (
                                                <Space>
                                                    {document.url && <a href={mediaUrl(document.url)} target="_blank" rel="noreferrer">Открыть</a>}
                                                    <Popconfirm title="Удалить документ?" onConfirm={() => deleteDocument({auditId, documentId: document.id})}>
                                                        <Button type="link" danger>Удалить</Button>
                                                    </Popconfirm>
                                                </Space>
                                            ),
                                        },
                                    ]}
                                />
                            </div>
                        ),
                    },
                    {
                        key: "matrix",
                        label: "Сопоставление",
                        children: (
                            <Table
                                rowKey="id"
                                dataSource={data.findings}
                                pagination={{pageSize: 15}}
                                columns={[
                                    {title: "Код", dataIndex: "code", width: 160},
                                    {title: "Раздел", dataIndex: "section", width: 180},
                                    {
                                        title: "Требование",
                                        dataIndex: "text",
                                        ellipsis: true,
                                    },
                                    {
                                        title: "Статус",
                                        dataIndex: "status",
                                        width: 200,
                                        render: (status: FindingStatus, finding: Finding) => (
                                            <Select
                                                value={status}
                                                options={STATUS_OPTIONS}
                                                style={{width: 180}}
                                                onChange={(value) => saveFinding(finding, {status: value})}
                                            />
                                        ),
                                    },
                                    {
                                        title: "Комментарий",
                                        dataIndex: "comment",
                                        render: (comment: string, finding: Finding) => (
                                            <Input
                                                defaultValue={comment}
                                                key={`${finding.id}-${comment}`}
                                                onBlur={(event) => {
                                                    if (event.target.value !== finding.comment) {
                                                        saveFinding(finding, {comment: event.target.value});
                                                    }
                                                }}
                                            />
                                        ),
                                    },
                                ]}
                            />
                        ),
                    },
                    {
                        key: "report",
                        label: "Отчёт",
                        children: report ? (
                            <div>
                                <Space wrap style={{marginBottom: 16}}>
                                    <Tag>Всего {report.total}</Tag>
                                    <Tag color="green">Соответствует {report.compliant}</Tag>
                                    <Tag color="gold">Частично {report.partial}</Tag>
                                    <Tag color="red">Не соответствует {report.non_compliant}</Tag>
                                    <Tag color="red">Не найдено {report.not_found}</Tag>
                                    <Tag>Не оценено {report.not_assessed}</Tag>
                                </Space>
                                <Typography.Title level={4}>Несоответствия</Typography.Title>
                                <Table
                                    rowKey="code"
                                    pagination={false}
                                    dataSource={report.gaps}
                                    locale={{emptyText: "Пробелов с выбранными статусами нет"}}
                                    columns={[
                                        {title: "Код", dataIndex: "code", width: 160},
                                        {title: "Требование", dataIndex: "text"},
                                        {
                                            title: "Статус",
                                            dataIndex: "status",
                                            width: 180,
                                            render: (status: FindingStatus) => (
                                                <Tag color={statusColor(status)}>{STATUS_LABEL[status]}</Tag>
                                            ),
                                        },
                                        {title: "Комментарий", dataIndex: "comment"},
                                    ]}
                                />
                            </div>
                        ) : <Spin/>,
                    },
                ]}
            />
        </div>
    );
};
