import {Input, Table, Typography} from "antd";
import {useState} from "react";
import {auditApi} from "entities/audit";

export const RequirementsPage = () => {
    const [query, setQuery] = useState("");
    const {data, isLoading} = auditApi.useListRequirementsQuery(query.trim());

    return (
        <div>
            <Typography.Title level={3}>Требования приказа ФСТЭК № 117</Typography.Title>
            <Input.Search
                allowClear
                placeholder="Поиск по разделу или тексту"
                style={{maxWidth: 420, marginBottom: 16}}
                onSearch={setQuery}
                onChange={(event) => {
                    if (!event.target.value) {
                        setQuery("");
                    }
                }}
            />
            <Table
                rowKey="code"
                loading={isLoading}
                dataSource={data ?? []}
                pagination={{pageSize: 20}}
                columns={[
                    {title: "Код", dataIndex: "code", width: 180},
                    {title: "Раздел", dataIndex: "section", width: 200},
                    {title: "Требование", dataIndex: "text"},
                ]}
            />
        </div>
    );
};
