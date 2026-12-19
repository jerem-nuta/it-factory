// 2.5a: the start order after a power cut, on the lab of Jerem's picture of 18 December 15:15. node --test test/startplan.test.mjs
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { load } from './load.mjs';
const { startPlan, stageOf } = await load('../src/startplan.ts');

// the part of map.js that orders what depends on each other: the longest way down (map.js draws, so it is not read here)
const order = (list, links) => {
  const ids = new Set(list.map((c) => c.id)),
    lv = (id, seen = []) => (seen.includes(id) ? 0 : Math.max(-1, ...links.filter((l) => l.a === id && ids.has(l.b)).map((l) => lv(l.b, seen.concat(id)))) + 1),
    steps = [];
  list.forEach((c) => (steps[lv(c.id)] = steps[lv(c.id)] || []).push(c.id));
  return { steps: steps.filter(Boolean) };
};
const c = (id, kind, o = {}) => ({ id, kind, name: id, ips: [], fqdns: [], ...o });
const needs = (a, b, k = 'stop') => ({ a, b, k });

test('power, network, storage, nodes, CVMs, clusters, names, management, databases, Kubernetes, the rest', () => {
  const list = [
    c('pc-anna', 'Prism Central'),
    c('vcenter', 'vCenter'),
    c('angharad01-1', 'Node'), // no switch known: until 2.4f it started with the switches
    c('angharad01-1-cvm', 'CVM'),
    c('angharad', 'Nutanix ESXi cluster'),
    c('anna-1', 'Node'),
    c('anna-1-cvm', 'CVM'),
    c('anna', 'AHV cluster'),
    c('esx01', 'ESXi host'),
    c('vsphere', 'VMware cluster'),
    c('tor-sw1', 'Switch'),
    c('core', 'Switch'),
    c('ups-1', 'UPS'),
    c('array-1', 'Storage'),
    c('dns', 'DNS service', { all: 'stop' }),
    c('ndb', 'Database service'),
    c('hrdb', 'Oracle RAC'),
    c('shopdb', 'PostgreSQL'),
    c('shop', 'Application'),
    c('k8s', 'Kubernetes'),
    c('backup01', 'Server'),
    c('web-01', 'Server'),
  ];
  const links = [
    needs('anna-1', 'tor-sw1'),
    needs('tor-sw1', 'core'),
    needs('anna-1-cvm', 'anna-1'),
    needs('angharad01-1-cvm', 'angharad01-1'),
    needs('anna', 'anna-1-cvm'),
    needs('anna', 'pc-anna', 'limit'),
    needs('shop', 'k8s'),
    { ...needs('anna', 'dns'), all: true },
  ];
  const { steps, late } = startPlan(list, links, { 'web-01': { as: 'vm', id: 'anna' } }, order);
  assert.deepEqual(
    steps.map((s) => [s.title, s.ids.slice().sort()]),
    [
      ['Power', ['ups-1']],
      ['Network, 1 of 2', ['core']],
      ['Network, 2 of 2', ['tor-sw1']],
      ['Storage arrays', ['array-1']],
      ['Nodes and hosts', ['angharad01-1', 'anna-1', 'backup01', 'esx01']],
      ['CVMs', ['angharad01-1-cvm', 'anna-1-cvm']],
      ['Clusters', ['angharad', 'anna', 'vsphere']],
      ['DNS and directories', ['dns']],
      ['Prism Central, vCenter and NDB', ['ndb', 'pc-anna', 'vcenter']],
      ['Databases', ['hrdb', 'shopdb']],
      ['Kubernetes clusters', ['k8s']], // 2.5e: before the applications that run in them
      ['Applications and the other VMs', ['shop', 'web-01']],
    ],
  );
  assert.deepEqual(late, []);
});

test('a stage with nothing in it is not there, and a dependency the order cannot follow is said', () => {
  const list = [c('n1', 'Node'), c('cl', 'Proxmox cluster'), c('ad', 'Directory')],
    { steps, late } = startPlan(list, [needs('cl', 'ad')], null, order);
  assert.deepEqual(
    steps.map((s) => s.key),
    ['host', 'cl', 'dns'],
  );
  assert.deepEqual(late, [needs('cl', 'ad')]);
});

test('a firewall or a server that is a VM starts with the VMs', () => {
  assert.equal(stageOf(c('fw', 'Firewall'), { as: 'vm' }), 'app');
  assert.equal(stageOf(c('fw', 'Firewall'), { as: 'device' }), 'net');
  assert.equal(stageOf(c('s', 'Server'), null, true), 'app'); // it depends on a cluster
  assert.equal(stageOf(c('s', 'Server', { meta: { vnics: [{}] } })), 'app');
  assert.equal(stageOf(c('r', 'Edge router')), 'net');
  assert.equal(stageOf(c('x', 'RAC node')), 'db');
});
