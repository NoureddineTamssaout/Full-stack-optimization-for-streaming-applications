//-----------------------------------------------------------------------------
// Copyright 2025 IFPEN (www.ifpenergiesnouvelles.com) Inria (inria.fr)
// See the top-level LICENSE file for details.
//-----------------------------------------------------------------------------

/*
 * CapillaryPressureLaw.cc
 *  Lois Physiques
 */

//-----------------------------------------------------------
// Loi de la pression capillaire
// Pc = Pe (Sw)^(-1/lambda)
//-----------------------------------------------------------

#include "CapillaryPressureLaw.h"

//=====================================================

template class CapillaryPressureLaw<float, float>;
template class CapillaryPressureLaw<float, double>;
template class CapillaryPressureLaw<double, double>;
