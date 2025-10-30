file(REMOVE_RECURSE
  "lib/libstreampu.a"
  "lib/libstreampu.pdb"
)

# Per-language clean rules from dependency scanning.
foreach(lang CXX)
  include(CMakeFiles/spu-static-lib.dir/cmake_clean_${lang}.cmake OPTIONAL)
endforeach()
