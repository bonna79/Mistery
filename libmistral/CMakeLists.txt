set(COMPRESSION_LEVEL 6 CACHE STRING "Internal data compression level (0=no compression, 1=good, 6=smaller but slow)")

list(APPEND mistral_SOURCES
    cv-bmux-data.cc
    cv-bmux.cc
    cv-files.cc
    cv-inv.cc
    cv-opt.cc
    cv-pkg.cc
    cv-rmux.cc
    cv-rpats.cc
    cyclonev.cc

    bdz-ph.cc
    mistral-analogsim.cc
)

set(TOOLS ${CMAKE_CURRENT_SOURCE_DIR}/../tools)
set(DATA ${CMAKE_CURRENT_SOURCE_DIR}/../data)

find_package(PythonInterp 3.5 REQUIRED)

# Embedding a binary blob as _binary_<name>_bin_start/_end. GNU ld does it with "ld -r -b binary"; Apple's
# ld has no such mode, so there (or with -DMISTRAL_INCBIN=ON) an assembler file with .incbin is used instead.
if(APPLE)
  set(MISTRAL_INCBIN_DEFAULT ON)
else()
  set(MISTRAL_INCBIN_DEFAULT OFF)
endif()
option(MISTRAL_INCBIN "Embed binary data with .incbin instead of ld -r -b binary" ${MISTRAL_INCBIN_DEFAULT})
if(MISTRAL_INCBIN)
  enable_language(ASM)
endif()

function(mistral_embed bin obj sym)
  if(MISTRAL_INCBIN)
    set(asm ${CMAKE_CURRENT_BINARY_DIR}/${obj}.S)
    file(WRITE ${asm} "#ifdef __APPLE__
#define SYM(x) _##x
  .section __TEXT,__const
#else
#define SYM(x) x
  .section .note.GNU-stack,\"\",@progbits
  .section .rodata
#endif
  .globl SYM(_binary_${sym}_start)
  .globl SYM(_binary_${sym}_end)
  .p2align 4
SYM(_binary_${sym}_start):
  .incbin \"${CMAKE_CURRENT_BINARY_DIR}/${bin}\"
SYM(_binary_${sym}_end):
  .byte 0
")
    set_source_files_properties(${asm} PROPERTIES OBJECT_DEPENDS ${CMAKE_CURRENT_BINARY_DIR}/${bin})
    set(mistral_SOURCES ${mistral_SOURCES} ${asm} PARENT_SCOPE)
  else()
    add_custom_command(
       OUTPUT ${CMAKE_CURRENT_BINARY_DIR}/${obj}
       WORKING_DIRECTORY ${CMAKE_CURRENT_BINARY_DIR}
       COMMAND ld -r -b binary -o ${obj} ${bin}
       DEPENDS ${CMAKE_CURRENT_BINARY_DIR}/${bin}
    )
    set(mistral_SOURCES ${mistral_SOURCES} ${CMAKE_CURRENT_BINARY_DIR}/${obj} PARENT_SCOPE)
  endif()
endfunction()

# Block muxes data

add_custom_command(
   OUTPUT ${CMAKE_CURRENT_BINARY_DIR}/cv-bmux-data.cc
   COMMAND ${PYTHON_EXECUTABLE} ${TOOLS}/mux_to_source.py mux ${DATA} > ${CMAKE_CURRENT_BINARY_DIR}/cv-bmux-data.cc
   DEPENDS ${TOOLS}/mux_to_source.py ${DATA}/cbuf-mux.txt ${DATA}/cmuxc-mux.txt ${DATA}/cmuxh-mux.txt ${DATA}/cmuxv-mux.txt ${DATA}/dll-mux.txt ${DATA}/dqs16-mux.txt ${DATA}/dsp-mux.txt ${DATA}/fpll-mux.txt ${DATA}/gpio-mux.txt ${DATA}/hip-mux.txt ${DATA}/hmc-mux.txt ${DATA}/hps_clocks-mux.txt ${DATA}/hssi-mux.txt ${DATA}/lab-mux.txt ${DATA}/lvl-mux.txt ${DATA}/m10k-mux.txt ${DATA}/mlab-mux.txt ${DATA}/opt-mux.txt ${DATA}/pma3-c-mux.txt ${DATA}/pma3-mux.txt ${DATA}/serpar-mux.txt ${DATA}/term-mux.txt
)
list(APPEND mistral_SOURCES ${CMAKE_CURRENT_BINARY_DIR}/cv-bmux-data.cc)

# Models generation

add_custom_command(
   OUTPUT ${CMAKE_CURRENT_BINARY_DIR}/cv-models.cc
   COMMAND ${PYTHON_EXECUTABLE} ${TOOLS}/models_to_source.py ${DATA} > ${CMAKE_CURRENT_BINARY_DIR}/cv-models.cc
   DEPENDS ${TOOLS}/models_to_source.py ${DATA}/models.txt
)
list(APPEND mistral_SOURCES ${CMAKE_CURRENT_BINARY_DIR}/cv-models.cc)


# C++ source generation/inclusion
foreach(die e50f gx25f gt75f gt150f gt300f sx50f sx120f)

    # per-die hand-made information

    list(APPEND mistral_SOURCES cvd-${die}.cc)


    # packages information

    add_custom_command(
       OUTPUT ${CMAKE_CURRENT_BINARY_DIR}/cvd-${die}-pkg.cc
       COMMAND ${PYTHON_EXECUTABLE} ${TOOLS}/pkg_to_source.py ${DATA} ${die} > ${CMAKE_CURRENT_BINARY_DIR}/cvd-${die}-pkg.cc
       DEPENDS ${TOOLS}/pkg_to_source.py ${DATA}/${die}-pkg.txt
    )
    list(APPEND mistral_SOURCES ${CMAKE_CURRENT_BINARY_DIR}/cvd-${die}-pkg.cc)

endforeach()


# Binary routing/timing information generation
# Mistery targets MiSTer only (5CSEBA6U23I7 = die sx120f): only that die's routing database (the bulk
# of the binary) is built in. The other dies get an empty blob so everything links; they cannot be loaded.

foreach(die e50f gx25f gt75f gt150f gt300f sx50f sx120f)
  if(die STREQUAL "sx120f")
    add_custom_command(
       OUTPUT ${CMAKE_CURRENT_BINARY_DIR}/${die}-r.bin
       COMMAND ${CMAKE_CURRENT_BINARY_DIR}/../generator/generator ${DATA} ${die} ${CMAKE_CURRENT_BINARY_DIR} ${COMPRESSION_LEVEL}
       DEPENDS ${CMAKE_CURRENT_BINARY_DIR}/../generator/generator ${DATA}/${die}-r.txt.xz ${DATA}/${die}-l.txt.xz ${DATA}/${die}-d.txt.xz ${DATA}/${die}-p2r.txt ${DATA}/${die}-p2p.txt ${DATA}/${die}-inv.txt
    )
  else()
    add_custom_command(
       OUTPUT ${CMAKE_CURRENT_BINARY_DIR}/${die}-r.bin
       COMMAND ${CMAKE_COMMAND} -E touch ${CMAKE_CURRENT_BINARY_DIR}/${die}-r.bin
    )
  endif()

    mistral_embed(${die}-r.bin cvd-${die}-r.o ${die}_r_bin)

endforeach()


# Binary global information generation

add_custom_command(
   OUTPUT ${CMAKE_CURRENT_BINARY_DIR}/global.bin
   COMMAND ${CMAKE_CURRENT_BINARY_DIR}/../generator/generator ${DATA} - ${CMAKE_CURRENT_BINARY_DIR} ${COMPRESSION_LEVEL}
   DEPENDS ${CMAKE_CURRENT_BINARY_DIR}/../generator/generator ${DATA}/driver-models.txt.xz
)

mistral_embed(global.bin cv-global.o global_bin)


add_library(mistral ${mistral_SOURCES})
find_package(LibLZMA REQUIRED)
target_link_libraries(mistral PUBLIC LibLZMA::LibLZMA)
add_dependencies(mistral tools)
add_dependencies(mistral generator)
target_include_directories(mistral PUBLIC ${CMAKE_CURRENT_BINARY_DIR} ${CMAKE_CURRENT_BINARY_DIR}/../tools ${CMAKE_CURRENT_SOURCE_DIR} /toto)


if(NOT MISTRAL_DONT_INSTALL)

install(TARGETS mistral DESTINATION lib)

install(FILES cyclonev.h DESTINATION include)
install(FILES mistral-analogsim.h DESTINATION include)
install(FILES cv-blocktypes.ipp DESTINATION include)
install(FILES cv-rnodetypes.ipp DESTINATION include)

endif()
