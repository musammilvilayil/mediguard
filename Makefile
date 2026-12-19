.PHONY: setup dev test test-mysql lint train build

setup:
	npm run setup
dev:
	npm run dev
test:
	npm test
test-mysql:
	npm run test:mysql
lint:
	npm run lint
train:
	npm run train
build:
	npm run build
