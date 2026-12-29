FROM node:24-bookworm-slim
WORKDIR /srv/pi
COPY pi-agent/package*.json ./
RUN npm ci --omit=dev
COPY pi-agent/index.js .
COPY pi-agent/skills skills
USER node
CMD ["node","index.js"]
