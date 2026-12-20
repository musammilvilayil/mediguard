.PHONY: setup dev test test-mysql lint datasets train evaluate build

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
# make datasets ARGS="download", make train ARGS="cnn --install", make evaluate ARGS="text"
datasets:
	npm run datasets -- $(ARGS)
train:
	npm run train -- $(ARGS)
evaluate:
	npm run evaluate -- $(ARGS)
build:
	npm run build
