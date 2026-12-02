# Separate verification tooling; never part of the application images.
FROM mcr.microsoft.com/playwright:v1.62.1-noble
WORKDIR /tools
RUN npm install --no-audit --no-fund --save-exact playwright@1.62.1
ENV PLAYWRIGHT_MODULE=/tools/node_modules/playwright \
    BROWSER_CHANNEL=chromium \
    BASE_URL=http://127.0.0.1:5173
WORKDIR /work
CMD ["node", "/work/tests/browser/judge-browser.mjs"]
