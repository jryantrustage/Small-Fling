FRoM acrcmfgnpficus.azurecr.io/node:22-alpine As build

RUN mkdir -p /home/node/app
WoRKDIR/home/node/app-

coPY --chown=node:node [".npmrc", "package.json", "package-lock.json*", "npm-shrinkwrap.json*","./"]
RuN npm install --production --ignore-scripts

FROM acrcmfgnpficus.azurecr.io/node:22-alpine As final

WORKDIR /home/node/app
CoPY --chown=node:node --from=build /home/node/app/node_modules node_modules
CoPY --chown=node:node dist dist

EXP0SE 5000

CMD ["node","dist/src/App.js"]
