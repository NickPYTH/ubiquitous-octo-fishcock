import {Button, Empty, Form, Input, List, Modal, Typography} from "antd";
import {useState} from "react";
import {useNavigate} from "react-router-dom";
import {auditApi} from "entities/audit";
import {errorDetail} from "shared/api/errorText";

type CreateValues = {
    name: string;
    description?: string;
};

export const AuditsPage = () => {
    const navigate = useNavigate();
    const {data, isLoading} = auditApi.useListAuditsQuery();
    const [createAudit, {isLoading: creating}] = auditApi.useCreateAuditMutation();
    const [open, setOpen] = useState(false);
    const [error, setError] = useState("");

    const onFinish = async (values: CreateValues) => {
        setError("");
        try {
            const created = await createAudit({
                name: values.name.trim(),
                description: values.description?.trim() ?? "",
            }).unwrap();
            setOpen(false);
            navigate(`/audits/${created.id}`);
        } catch (caught) {
            setError(errorDetail(caught, "Не удалось создать проверку"));
        }
    };

    return (
        <div>
            <div style={{display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 16}}>
                <Typography.Title level={3} style={{margin: 0}}>Проверки</Typography.Title>
                <Button type="primary" onClick={() => setOpen(true)}>Новая проверка</Button>
            </div>
            <List
                loading={isLoading}
                locale={{emptyText: <Empty description="Проверок пока нет"/>}}
                dataSource={data ?? []}
                renderItem={(audit) => (
                    <List.Item
                        style={{cursor: "pointer"}}
                        onClick={() => navigate(`/audits/${audit.id}`)}
                    >
                        <List.Item.Meta
                            title={audit.name}
                            description={audit.description || "Без описания"}
                        />
                        <div>
                            {audit.gaps} пробелов из {audit.requirements_total}
                        </div>
                    </List.Item>
                )}
            />
            <Modal
                title="Новая проверка"
                open={open}
                onCancel={() => setOpen(false)}
                footer={null}
                destroyOnClose
            >
                <Form<CreateValues> layout="vertical" onFinish={onFinish} requiredMark={false}>
                    {error && <Typography.Paragraph type="danger">{error}</Typography.Paragraph>}
                    <Form.Item label="Информационная система" name="name" rules={[{required: true, message: "Введите название"}]}>
                        <Input autoFocus placeholder="Например, бухгалтерия администрации"/>
                    </Form.Item>
                    <Form.Item label="Описание" name="description">
                        <Input.TextArea rows={3}/>
                    </Form.Item>
                    <Button type="primary" htmlType="submit" loading={creating}>Создать</Button>
                </Form>
            </Modal>
        </div>
    );
};
