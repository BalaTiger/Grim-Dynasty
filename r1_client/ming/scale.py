"""Art scale for the Ming runtime, in R1 world units. No change to the map grid."""
METRES_PER_UNIT = .70
SOLE = -.009
CHIN = 2.212
CROWN = 2.538
EYES = 2.369
HEADS = (CROWN-SOLE)/(CROWN-CHIN)
PLINTH = .45
RAIL_TOP = 1.36
POST_TOP = 1.51


def facade(style, width):
    """Height under roof, clear opening above threshold, double-leaf width."""
    if style=='capital':
        return 5.46,3.82,min(3.08,width*.237)
    if style=='pavilion':
        return 4.55,0.,0.
    return (4.62 if style=='fort' else 4.42),3.05,min(2.25,max(1.66,width*.208))
