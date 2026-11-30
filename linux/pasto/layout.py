"""Panel geometry in logical screen coordinates (including multi-monitor offsets)."""
def panel_geometry(x, y, width, height, edge):
    margin=8
    if edge == 'bottom':
        w=max(1,width-2*margin);h=min(340,max(1,height-2*margin))
        return x+margin,y+height-h-margin,w,h
    w=min(360,max(1,width-2*margin));h=max(1,height-2*margin)
    return (x+margin if edge=='left' else x+width-w-margin),y+margin,w,h
