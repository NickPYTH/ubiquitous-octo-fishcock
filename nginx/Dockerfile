FROM node:22-alpine AS client
WORKDIR /src
COPY client/package.json client/package-lock.json ./
RUN npm ci
COPY client/ ./
ARG MUI_X_LICENSE_KEY=
ENV MUI_X_LICENSE_KEY=$MUI_X_LICENSE_KEY
RUN npm run build:prod

FROM nginx:1.27-alpine
COPY nginx/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=client /src/build /usr/share/nginx/html
