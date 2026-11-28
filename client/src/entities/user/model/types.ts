export type UserModel = {
    id: number;
    username: string;
    email: string;
    first_name: string;
    last_name: string;
    has_password?: boolean;
    avatar?: string | null;
};
