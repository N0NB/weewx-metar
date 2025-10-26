# -*- coding: UTF-8 -*-
#
# Copyright (c) 2017-2018  Daniel Macías Perea <dani.macias.perea@gmail.com>
#
# Distributed under the terms of the GNU GENERAL PUBLIC LICENSE
#
# Modified by Michael Bruski (AJ9X) to run under Python3 for WeeWx v4
#
"""Extends the Cheetah generator search list to add metar data tables.
To use it, add this generator to search_list_extensions in skin.conf:

[CheetahGenerator]
    search_list_extensions = user.metargenerator.MyMetarSearch

############################################################################################
#
# HTML Metar obtained from aviationweather.gov
#
[MetarReport]
    
    # Metar Airports to generate
    refresh_interval = 5

    [[lemd]]                           # Create a new Cheetah tag which will have a _metar suffix: $lemd_metar
    [[eddg]] 

"""

from weewx.cheetahgenerator import SearchList
from weewx.tags import TimespanBinder
from datetime import datetime
import time
import os.path
import logging
import weeutil.weeutil
import weeutil.logger

log = logging.getLogger(__name__)

class MyMetarSearch(SearchList):
    def __init__(self, generator):
        
        SearchList.__init__(self, generator)
        self.metar_dict = generator.skin_dict['MetarReport']
        
        self.refresh_interval = int(self.metar_dict.get('refresh_interval', 5))
        self.cache_time = 0      

        self.search_list_extension = {}        

    def get_extension_list(self, valid_timespan, db_lookup):
        """For weewx V3.x extensions. Should return a list
        of objects whose attributes or keys define the extension.

        valid_timespan:  An instance of weeutil.weeutil.TimeSpan. This will hold the
        start and stop times of the domain of valid times.

        db_lookup: A function with call signature db_lookup(data_binding), which
        returns a database manager and where data_binding is an optional binding
        name. If not given, then a default binding will be used.
        """	
        # Time to recalculate?
        if (time.time() - (self.refresh_interval * 60)) > self.cache_time:
            self.cache_time = time.time()
            
            t1 = time.time()
            ngen = 0
            for airport in self.metar_dict.sections:
                metar_name = airport + '_metar'              
                
                try:
                    self.search_list_extension[metar_name] = self.statsHTMLTable(airport)
                    ngen += 1
                except:
                    log.warn(f"Cannot get METAR Report {metar_name}. Recovering the last file saved.")
                    # try to get last metar file saved
                    try:
                        with open("/tmp/" + airport + ".metar", 'r') as f:
                            self.search_list_extension[metar_name] = f.read()
                    except:
                        log.warn("An older METAR Report could not be found. Skipping!")
                        self.search_list_extension[metar_name] = "Error - No METAR available"
                    
            t2 = time.time()

            log.info("Generated %d METAR tables in %.2f seconds" % (ngen, t2 - t1))

        return [self.search_list_extension]

    def statsHTMLTable(self, airport):
        """
        airport: ICAO Code of Airport to generate METAR

        Lines returned by this URL are plain text of the form (Kansas City International shown):
        METAR KMCI 261553Z 10018G25KT 10SM BKN017 OVC031 12/09 A3011 RMK AO2 PK WND 10027/1535 DZB41E52 SLP194 P0000 T01220089 $
        and are stored as received with no further processing.
        """
        url = f"https://aviationweather.gov/api/data/metar?ids={airport}&format=raw&hours=0"
        log.debug(f"Request URL: {url}")

        import random
        import requests
        attempts = 0
        success  = False
        while attempts < 3 and not success:
            try:
                rq = requests.get(url, timeout=5.0)
                rq.raise_for_status()
                if rq.status_code == requests.codes.ok:
                    log.debug(f"URL request for {airport} succeeded.")
                    success = True
            except:
                attempts = attempts + 1
                time.sleep(random.uniform(3,60))

        if attempts == 3:
            log.error(f"URL request for {airport} failed.")

        metar_file = "/tmp/" + airport + ".metar"
        with open(metar_file, 'w') as f:
            f.write(rq.text)
            log.debug(f"METAR text written to {metar_file}")

        log.debug(f"Return - {rq.text}")
        return rq.text
