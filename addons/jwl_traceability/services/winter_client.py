# -*- coding: utf-8 -*-

import logging
import requests
from odoo import models, api, _
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)


class WinterClient(models.AbstractModel):
    _name = 'jwl.winter.client'
    _description = 'Winter Backend API Client'

    def _get_config(self):
        """Get Winter configuration from settings"""
        ICP = self.env['ir.config_parameter'].sudo()
        base_url = ICP.get_param('jwl_traceability.winter_api_base_url', '')
        api_key = ICP.get_param('jwl_traceability.winter_api_key', '')
        timeout = int(ICP.get_param('jwl_traceability.winter_timeout_seconds', 30))
        recreate_endpoint = ICP.get_param(
            'jwl_traceability.winter_recreate_endpoint',
            '/palmyra/recreateCommodity'
        )
        
        if not base_url:
            raise UserError(_('Winter API Base URL is not configured. Please set it in Settings.'))
        if not api_key:
            raise UserError(_('Winter API Key is not configured. Please set it in Settings.'))
        
        return {
            'base_url': base_url.rstrip('/'),
            'api_key': api_key,
            'timeout': timeout,
            'recreate_endpoint': recreate_endpoint,
        }

    def upload_ipfs(self, payload_json):
        """
        Upload payload to IPFS via Winter backend.
        Returns IPFS CID.
        """
        config = self._get_config()
        url = f"{config['base_url']}/ipfs/upload"
        
        headers = {
            'Authorization': f"Bearer {config['api_key']}",
            'Content-Type': 'application/json',
        }
        
        try:
            response = requests.post(
                url,
                json={'data': payload_json},
                headers=headers,
                timeout=config['timeout'],
            )
            response.raise_for_status()
            result = response.json()
            return result.get('cid')
        except requests.exceptions.RequestException as e:
            _logger.error('Winter IPFS upload failed: %s', e)
            raise UserError(_('Failed to upload to IPFS: %s') % str(e))

    def tokenize_commodity(self, token_name, cid):
        """
        Mint/tokenize a commodity on Winter blockchain.
        Returns job_id.
        """
        config = self._get_config()
        url = f"{config['base_url']}/palmyra/tokenizeCommodity"
        
        headers = {
            'Authorization': f"Bearer {config['api_key']}",
            'Content-Type': 'application/json',
        }
        
        payload = {
            'tokenName': token_name,
            'ipfsCid': cid,
        }
        
        try:
            response = requests.post(
                url,
                json=payload,
                headers=headers,
                timeout=config['timeout'],
            )
            response.raise_for_status()
            result = response.json()
            return result.get('jobId')
        except requests.exceptions.RequestException as e:
            _logger.error('Winter tokenize failed: %s', e)
            raise UserError(_('Failed to tokenize commodity: %s') % str(e))

    def recreate_commodity(self, token_ref, cid):
        """
        Recreate/update a commodity on Winter blockchain.
        Returns job_id.
        """
        config = self._get_config()
        url = f"{config['base_url']}{config['recreate_endpoint']}"
        
        headers = {
            'Authorization': f"Bearer {config['api_key']}",
            'Content-Type': 'application/json',
        }
        
        payload = {
            'tokenRef': token_ref,
            'ipfsCid': cid,
        }
        
        try:
            response = requests.post(
                url,
                json=payload,
                headers=headers,
                timeout=config['timeout'],
            )
            response.raise_for_status()
            result = response.json()
            return result.get('jobId')
        except requests.exceptions.RequestException as e:
            _logger.error('Winter recreate failed: %s', e)
            raise UserError(_('Failed to recreate commodity: %s') % str(e))

    def check_job(self, job_id):
        """
        Check status of a Winter backend job.
        Returns dict with keys: status, tx_hash, error
        """
        config = self._get_config()
        url = f"{config['base_url']}/check/{job_id}"
        
        headers = {
            'Authorization': f"Bearer {config['api_key']}",
        }
        
        try:
            response = requests.get(
                url,
                headers=headers,
                timeout=config['timeout'],
            )
            response.raise_for_status()
            result = response.json()
            return {
                'status': result.get('status', 'unknown'),
                'tx_hash': result.get('txHash'),
                'error': result.get('error'),
            }
        except requests.exceptions.RequestException as e:
            _logger.error('Winter job check failed: %s', e)
            return {
                'status': 'error',
                'tx_hash': None,
                'error': str(e),
            }

