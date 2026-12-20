#
# SPDX-FileCopyrightText: NVIDIA CORPORATION & AFFILIATES
# Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# Apache-2.0
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
# http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
#

import threading
import time
from sonic_py_common.logger import Logger

logger = Logger()


class WaitSfpReadyTask(threading.Thread):
    """When bring a module from powered off to powered on, it takes 3 seconds
    for module to load its firmware. This class is designed to perform a wait for
    those modules who are loading firmware.
    """
    WAIT_TIME = 3
    
    def __init__(self):
        # Set daemon to True so that the thread will be destroyed when daemon exits.
        super().__init__(daemon=True)
        self._stopping = False
        
        # protect this thread from starting more than 1 time
        self.start_lock = threading.Lock()
        self.started_once = False

        # Lock to protect the wait list 
        self.lock = threading.Lock()
        self._ready_changed = threading.Condition(self.lock)
        
        # A list of SFP to be waited. Key is SFP index, value is the expire time.
        self._wait_dict = {}
        
        # The queue to store those SFPs who finish loading firmware.
        self._ready_set = set()
        
    def start_once(self):
        with self.start_lock:
            if not self.started_once:
                super().start()
                self.started_once = True

    def stop(self):
        """Wake the worker even if there are no pending resets."""
        with self._ready_changed:
            self._stopping = True
            self._ready_changed.notify_all()

    def schedule_wait(self, sfp_index):
        """Start a new reset interval for this module."""
        logger.log_debug(f'SFP {sfp_index} is scheduled for waiting reset done')
        with self._ready_changed:
            self._ready_set.discard(sfp_index)
            self._wait_dict[sfp_index] = time.monotonic() + self.WAIT_TIME
            self._ready_changed.notify_all()

    def cancel_wait(self, sfp_index):
        """Cancel a SFP from the wait list

        Args:
            sfp_index (int): the index of the SFP object
        """
        logger.log_debug(f'SFP {sfp_index} is canceled for waiting reset done')
        with self._ready_changed:
            self._wait_dict.pop(sfp_index, None)
            self._ready_set.discard(sfp_index)
            self._ready_changed.notify_all()
                
    def get_ready_set(self, sfp_indexes=None):
        """Take matching completions, leaving other modules for their callers."""
        with self.lock:
            if sfp_indexes is None:
                ready_set, self._ready_set = self._ready_set, set()
            else:
                ready_set = self._ready_set.intersection(sfp_indexes)
                self._ready_set.difference_update(ready_set)
        return ready_set

    def has_ready(self):
        """Check for completed resets without consuming them."""
        with self.lock:
            return bool(self._ready_set)

    def wait_for_ready(self, sfp_indexes, timeout):
        """Wait for a readiness update. Return False when no matching work remains."""
        with self._ready_changed:
            if self._ready_set.isdisjoint(sfp_indexes):
                if self._wait_dict.keys().isdisjoint(sfp_indexes):
                    return False
                self._ready_changed.wait(timeout)
            return True
            
    def empty(self):
        """Indicate if wait_dict is empty

        Returns:
            bool: True if wait_dict is empty
        """
        with self.lock:
            return len(self._wait_dict) == 0

    def run(self):
        """Publish completed resets at their deadlines, including staggered resets."""
        with self._ready_changed:
            while not self._stopping:
                if not self._wait_dict:
                    self._ready_changed.wait()
                    continue

                now = time.monotonic()
                remaining = min(self._wait_dict.values()) - now
                if remaining > 0:
                    self._ready_changed.wait(remaining)
                    continue

                expired = [index for index, deadline in self._wait_dict.items() if deadline <= now]
                for index in expired:
                    del self._wait_dict[index]
                self._ready_set.update(expired)
                self._ready_changed.notify_all()
