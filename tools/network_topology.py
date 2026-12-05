import argparse
import os
import math
import rasterio
import geopandas as gpd
from shapely.geometry import Point
from rasterstats import zonal_stats


def network_topology(in_network: str, first_feature: int, dem:str, in_lyr: str = None):
    """

    :param in_network: path to a segmented drainage network layer
    :param first_feature: the feature ID (e.g., fid) to start with (upstream-most feature)
    :param dem: path to a dem
    :return:
    """

    features = {}
    topochains = {}

    with rasterio.open(dem) as src:
        if not src.crs.is_projected:
            raise Exception('DEM does not have a projected coordinate system')
        resolution = abs(src.transform[0])

    if in_lyr is None:
        dn = gpd.read_file(in_network)
    else:
        dn = gpd.read_file(in_network, layer=in_lyr)
        first_feature = first_feature - 1
    count = 1
    for i in dn.index:
        print(f'Adding feature {count} of {len(dn)} to dictionary')
        geom = dn.loc[i].geometry
        s_coords = [geom.coords.xy[0][0], geom.coords.xy[1][0]]
        e_coords = [geom.coords.xy[0][-1], geom.coords.xy[1][-1]]
        spt = Point(s_coords[0], s_coords[1]).buffer(resolution*4)
        ept = Point(e_coords[0], e_coords[1]).buffer(resolution*4)
        s_elev = zonal_stats(spt, dem)[0].get('min')
        e_elev = zonal_stats(ept, dem)[0].get('min')

        if s_elev > e_elev:
            features[i] = {
                'start_coords': s_coords,
                'end_coords': e_coords,
                'start_elev': s_elev,
                'end_elev': e_elev,
                'length': geom.length
            }
        else:
            features[i] = {
                'start_coords': e_coords,
                'end_coords': s_coords,
                'start_elev': e_elev,
                'end_elev': s_elev,
                'length': geom.length
            }
        count += 1

    # get a list of all network chain start segments
    startcoords = [attrs['start_coords'] for seg, attrs in features.items()]
    endcoords = [attrs['end_coords'] for seg, attrs in features.items()]
    allcoords = startcoords + endcoords
    ff_coords = [x for x in allcoords if allcoords.count(x) == 1]
    s_ff_segs = [seg for seg, attrs in features.items() if attrs['start_coords'] in ff_coords]
    e_ff_segs = [seg for seg, attrs in features.items() if attrs['end_coords'] in ff_coords]
    minel = 1000000
    minseg = None
    for seg in e_ff_segs:
        if features[seg]['end_elev'] < minel:
            minel = features[seg]['end_elev']
            minseg = seg
    sminel = 1000000
    sminseg = None
    for seg in s_ff_segs:
        if features[seg]['start_elev'] < sminel:
            sminel = features[seg]['start_elev']
            sminseg = seg
    if features[minseg]['end_elev'] < features[sminseg]['start_elev']:
        e_ff_segs.remove(minseg)
    else:
        s_ff_segs.remove(sminseg)
    starting_segs = s_ff_segs+e_ff_segs
    starting_segs.remove(first_feature)

    ff = first_feature
    tot_links = [ff]

    # find links in each chain
    chain = 1
    while chain:
        chain_len = features[ff]['length']
        links = [ff]
        seg = features[ff]
        while seg:
            dsseg = None
            candidates = []
            for segid, attrs in features.items():
                if attrs['start_coords'] == seg['end_coords']:
                    # put list of possible segs then preferentially choose the one that end elev < start elev.
                    if segid not in tot_links:
                        candidates.append([segid, 0])

                if attrs['end_coords'] == seg['end_coords']:
                    # if attrs['end_elev']+(.01*dn.loc[segid].geometry.length) > attrs['start_elev']:  # janky fix to flatter reaches
                    if segid not in tot_links:
                        candidates.append([segid, 1])

            if len(candidates) == 1:  # if there's only one option for downstream segments
                if candidates[0][0] not in tot_links:
                    links.append(candidates[0][0])
                    chain_len += features[candidates[0][0]]['length']
                    tot_links.append(candidates[0][0])
                    print(f'Adding segment {candidates[0][0]} to chain')
                    if candidates[0][1] == 1:
                        tmp_st = features[candidates[0][0]]['end_coords']
                        tmp_end = features[candidates[0][0]]['start_coords']
                        features[candidates[0][0]]['start_coords'] = tmp_st
                        features[candidates[0][0]]['end_coords'] = tmp_end
                    seg = features[candidates[0][0]]
                    dsseg = seg
            if len(candidates) > 1:  # if there's more than one option for downstream segments
                minel = 100000
                candid = None
                for id, status in candidates:
                    if min(features[id]['start_elev'], features[id]['end_elev']) < minel:
                        minel = min(features[id]['start_elev'], features[id]['end_elev'])
                        candid = id
                        stat = status
                if candid is not None:
                    if stat == 1:
                        tmp_st = features[candid]['end_coords']
                        tmp_end = features[candid]['start_coords']
                        tmp_st_elev = features[candid]['end_elev']
                        tmp_end_elev = features[candid]['start_elev']
                        features[candid]['start_coords'] = tmp_st
                        features[candid]['end_coords'] = tmp_end
                        features[candid]['start_elev'] = tmp_st_elev
                        features[candid]['end_elev'] = tmp_end_elev
                    links.append(candid)
                    tot_links.append(candid)
                    print(f'Adding segment {candid} to chain')
                    seg = features[candid]
                    dsseg = seg
                    
            if dsseg is None:
                # check that the end point isn't actually the start
                for segid, attrs in features.items():
                    if attrs['end_coords'] == seg['start_coords']:
                        if segid not in tot_links:
                            links.append(segid)
                            chain_len += attrs['length']
                            tot_links.append(segid)
                            print(f'Adding segment {segid} to chain')
                            tmp_st = attrs['end_coords']
                            tmp_end = attrs['start_coords']
                            tmp_st_elev = attrs['end_elev']
                            tmp_end_elev = attrs['start_elev']
                            features[segid]['start_coords'] = tmp_st
                            features[segid]['end_coords'] = tmp_end
                            features[segid]['start_elev'] = tmp_st_elev
                            features[segid]['end_elev'] = tmp_end_elev
                            seg = features[segid]
                            dsseg = seg
            if dsseg is None:
                seg = None
                topochains[chain] = {'segids': links, 'length': chain_len}
                if len(starting_segs) > 0:
                    chain += 1
                    ff = starting_segs[0]
                    starting_segs.remove(ff)
                    tot_links.append(ff)
                else:
                    chain = None

    # get the attributes for each network segment
    maxlen = 0
    chain_sel = None
    chain_lab = 1
    for chainid, att in topochains.items():
        if att['length'] > maxlen:
            maxlen = att['length']
            chain_sel = chainid
    while chain_sel:
        # denom = 10**(magnitude_order(len(topochains[chain_sel]['segids']))+1)
        # if len(topochains[chain_sel]['segids']) == 1:
        #     for i, id in enumerate(topochains[chain_sel]['segids']):
        #         features[id].update({
        #             'riverscape_id': chain_lab,
        #             'rs_sequence': 1,
        #             'rid_ds': None,
        #             'rid_us': None,
        #             'rid_us2': None
        #         })
        # elif len(topochains[chain_sel]['segids']) == 2:
        #     for i, id in enumerate(topochains[chain_sel]['segids']):
        #         if i == 0:
        #             features[id].update({
        #                 'rid': chain_lab + (1 / denom),
        #                 'rid_ds': chain_lab + (2 / denom),
        #                 'rid_us': None,
        #                 'rid_us2': None
        #             })
        #         else:
        #             features[id].update({
        #                 'rid': chain_lab + (2 / denom),
        #                 'rid_ds': None,
        #                 'rid_us': chain_lab + (1 / denom),
        #                 'rid_us2': None
        #             })
        # else:
        
        for i, id in enumerate(topochains[chain_sel]['segids']):
            features[id].update({
                'riverscape_id': chain_lab,
                'rs_sequence': i+1,
                'ds_riverscape': None,
                'ds_sequence': None,
                'us_riverscape': None
            })
  
        del topochains[chain_sel]
        if len(topochains) > 0:
            maxlen = 0
            chain_sel = None
            for chainid, att in topochains.items():
                if att['length'] > maxlen:
                    maxlen = att['length']
                    chain_sel = chainid
            chain_lab += 1
        else:
            chain_sel = None

    # now deal with confluences
    for segid, atts in features.items():
        if atts['ds_riverscape'] is None:
            ds_segs = []
            for s, a in features.items():
                if atts['end_coords'] == a['start_coords']:
                    ds_segs.append(s)
            if len(ds_segs) > 1:
                print(f'warning: there are two reaches downstream of segment {segid}')
            if len(ds_segs) != 0:  # if it's not the last segment
                features[segid]['ds_riverscape'] = features[ds_segs[0]]['riverscape_id']
                features[segid]['ds_sequence'] = features[ds_segs[0]]['rs_sequence']
        us_segs = []
        for s, a in features.items():
            if atts['start_coords'] == a['end_coords'] and atts['riverscape_id'] != a['riverscape_id']:
                us_segs.append(s)
        if len(us_segs) > 1:
            print(f'warning: there are more than two reaches upstream of segment {segid}')
        if len(us_segs) == 1:
            if features[segid]['us_riverscape'] is None:
                features[segid]['us_riverscape'] = features[us_segs[0]]['riverscape_id']

    for i in dn.index:
        dn.loc[i, 'riverscape_id'] = features[i]['riverscape_id']
        dn.loc[i, 'rs_sequence'] = features[i]['rs_sequence']
        dn.loc[i, 'ds_riverscape'] = features[i]['ds_riverscape']
        dn.loc[i, 'ds_sequence'] = features[i]['ds_sequence']
        dn.loc[i, 'us_riverscape'] = features[i]['us_riverscape']

    if in_lyr is None:
        dn.to_file(os.path.join(os.path.dirname(in_network), 'topology.shp'))
    else:
        dn.to_file(in_network, layer='topology', driver='GPKG')


def magnitude_order(num):
    if num == 0:
        return 0

    absnum = abs(num)
    order = math.log10(absnum)
    res = math.floor(order)

    return res


# def main():
#     parser = argparse.ArgumentParser()
#     parser.add_argument('network', help='Path to a segmented stream network layer.', type=str)
#     parser.add_argument('first_feature', help='The feature ID of the reach topology should start with.', type=int)
#     parser.add_argument('dem', help='Path to a DEM.', type=str)
#     parser.add_argument('--in_lyr', help='Input layer name if reading from a multi-layer file.', type=str)
#     args = parser.parse_args()

#     network_topology(args.network, args.first_feature, args.dem, in_lyr=args.in_lyr)


# if __name__ == '__main__':
#     main()

nw = '/mnt/c/Users/jtgil/Bitterroot/Woods/Networks/woods_networks.gpkg'
ff = 166
dem_in = '/mnt/c/Users/jtgil/Bitterroot/DEMs/Woods/Woods_DEM_3m.tif'
in_lyr = 'segmented'

network_topology(nw, ff, dem_in, in_lyr=in_lyr)