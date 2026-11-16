# Port-group experiment (offline, Sunghyun)
Results: PORT_GROUP_RESULTS.md. Not part of the team release; reads the pilot archive offline only.

Train one seed (CPU, ~20 min):  python sunghyun_lab/port_group/train_portclass.py --seed 44 --out runs/sunghyun/portgroup_seed44
Compare:  python sunghyun_lab/port_group/evaluate.py examples/development_evaluation/native_nonprivate_seed42.csv runs/sunghyun/portgroup_seed44/synthetic.csv
To view in Studio: copy synthetic.csv to runs/studio_models/<name>/synthetic.csv and pick <name> in the sidebar.
