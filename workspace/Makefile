CC = clang
CFLAGS = -Wall -Wextra -Werror -std=c11

test: build
	./build/test_cpu

build:
	mkdir -p build
	$(CC) $(CFLAGS) src/cpu.c tests/test_cpu.c -o build/test_cpu

clean:
	rm -rf build
