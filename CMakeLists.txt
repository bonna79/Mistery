cmake_minimum_required(VERSION 3.10)

project(Mistral VERSION 1.0)

set(CMAKE_CXX_STANDARD 14)
set(CMAKE_CXX_STANDARD_REQUIRED True)
add_compile_options(-Wall)
if(APPLE)
  add_compile_options(-Wno-deprecated-declarations)   # sprintf warnings from the macOS SDK
endif()

add_subdirectory(tools)
add_subdirectory(generator)
add_subdirectory(libmistral)
add_subdirectory(mistral-cv)
