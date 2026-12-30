"""Route stable recipe IDs to ordered native Fusion sections."""
from types import SimpleNamespace
from . import bearings, session_ui, compact

# Fusion control names are read-only. Use fixed panel titles and switch visibility.
# Recipe groups and presentation groups are independent. Some controls (such
# as plate stock) are shared by many parts but appear only once in Fusion.
SECTIONS = [
    ('basic','Basic dimensions'), ('pattern','Holes and patterns'),
    ('mount','Motor position and travel'), ('arc','Pivot and arc slots'),
    ('arm','Arm extensions and holes'), ('joint','Pivot and locking'),
    ('center','Shaft, bearings and hub'), ('rows','Mounting patterns'),
    ('web','Spokes and windows'), ('bearing','Bearing mounts'),
    *((f'b{i}', f'Bearing {i}') for i in range(1,bearings.MAX_COUNT+1)),
    ('clamp','Clamp and fasteners'), ('tire','Tire and wheel connection'),
    ('drive','Drive, belt and flanges'), ('match','Sizing and compatibility'),
    ('tooth','Tooth settings and print limits'), ('advanced','Advanced settings'),
    ('print','Print settings'), ('export','Presets and export')
]
MERGE = dict(placement='pattern',faces='pattern',corners='advanced',recess='advanced',
             saving='advanced',edge='advanced',printer='print',saved='export',
             limits='tooth',holes='rows',belt='drive')
GROUPS = {'settings':'saved','output':'export','profile':'printer','bevel':'edge',
          'bearing_options':'bearing','gears_center':'center','gears_web':'web',
          'gears_mount':'rows','gears_print':'limits'}
ROOT = {'part_family','channel_type','kind','preview','wheel_result','retry_view','apply_fix','reset_part','copy_circle',
        'preview_delay','summary'}
PIVOT_MESSAGES=('pivot','locking','index spacing','web setback','side clearance','end slot','start slot',
                'sweep','increase radius','reduce the radius','end angle','required size in pitches',
                'inner bottom','outer bottom','bottom plate','swing clearance','automatic clearance','rounded end')
ASSIGN = {}

def assign(panel,names,prefix=''):
    for name in names.split():
        ASSIGN[prefix+name]=panel

assign('basic','general_help holes columns rows width base_positions upright_positions diameter height spacer_size spacer_count spacer_clearance mount fit fit_bore thickness bore stock save_defaults restore_defaults')
assign('placement','first_col first_row last_col last_row beam_first base_first upright_first base_inner upright_inner')
assign('pattern','plate_pattern slot_axis beam_pattern base_pattern base_direction upright_pattern upright_direction layout_text pattern_note slot_gap slot_travel')
assign('corners','ends corners radius joint match base_stock upright_stock joint_note')
assign('recess','pocket depth head flats')
assign('saving','plate_saving angle_saving beam_saving margin offset rib')
assign('bearing','include_mounts')
assign('holes','copy_bearing')
assign('advanced','mode override_defaults independent pitch chamfer')
assign('match','compatibility')
assign('basic','kind source family stages face face2 face3 teeth driver mate stack1 stack2 stack3 rack_teeth rack_preset od_info sizing','gear_')
assign('tooth','mode stub system grid module backlash','gear_')
assign('basic','''beam_type arm direct_sizes end_a match_ends end_b shaft shaft_now shaft_diameter axle second shaft_next second_od
    length span box_square rise spacer_layout angle_size gusset_shape ap_out make_wheel make_tire wheel_od band tread throw lip outside drum belt
    mount stepper servo dc bolt_span boss_hole mp_size mp_cols mp_rows mp_t shaft_len housing arms per_arm circle_count sp_x sp_y sp_steps
    sp_count sp_radius sp_pcd sp_grid z_low z_high included leg_b ap_w ap_h clamp_shape clamp_width gt_make gt_idler gt_method gt_a gt_n gt_b
    gt_m gt_free gt_width gt_custom_w gt_od''','ext_')
assign('placement','mp_first mp_bottom','ext_')
assign('pattern','mp_pattern mp_dir mp_distance mp_custom ap_pattern','ext_')
assign('faces','face_edit pair_faces box_mirror rib_side','ext_')
assign('corners','gusset_radius mp_r mount_radius bend bend_b mate_a mate_b box_form box_r box_split brace_web chop','ext_')
assign('saving','rib_save rib_wall','ext_')
assign('mount','ear_span mount_drill mp_at mp_col mp_row mp_corner mp_x mp_y mp_slide mp_axis mp_travel','ext_')
assign('arc','pivot_x pivot_y','ext_')
assign('arm','ext_units extra_out mm_out extra_back mm_back arm_cuts arm_text arm_d beam_w pin_d','ext_')
assign('center','''arm_brg arc_brg end_fit shaft_fit second_fit seat bearing_id bearing_od bearing_width seat_fit seat_depth shoulder dual
    wall pulley_flat hub_length hub_od gt_bore gt_dia gt_adjust gt_cut gt_flat gt_second gt_dual gt_seat_depth gt_brg gt_id gt_outer gt_depth
    gt_fit gt_rear gt_hub gt_hub_d gt_hub_h pulley_center''','ext_')
assign('holes','arm_grid mount_pattern travel mount_pitch reach arm_length rotation','ext_')
assign('rows','disk_rows circles circle_target spacing align_spokes bridge','ext_')
assign('web','spoked spokes spoke_mm rim_mm window_fillet','ext_')
assign('bearing','box_side','ext_')
assign('clamp','split clamp_wall bolt_n bolt_size bolt_d fasten lead pilot tap trap trap_depth','ext_')
assign('tire','lock lock_shape lock_n lock_depth lock_fit tyre_fit lips','ext_')
assign('drive','gt_r1 gt_r2 gt_spaces gt_size gt_length gt_count gt_travel gt_back gt_lines gt_t gt_short gt_cords gt_groove gt_wrap gt_slip','ext_')
assign('belt','flare flange_rise groove slope groove_cut land rim_min tuning gt_side gt_play gt_widen gt_edges gt_slope gt_rise gt_lip','ext_')


assign('basic','j_config j_wall j_inner j_mate j_fit j_length','ext_')
assign('pattern','j_trim_start j_trim_end','ext_')


def section(group,key):
    original = _section(group,key)
    return MERGE.get(original,original)


def _section(group,key):
    if key in ROOT:return None
    if key in ASSIGN:return ASSIGN[key]
    if group.startswith('bearing_group_'):return 'b'+group.split('_')[-1]
    if key.startswith(('ext_j_','ext_tip_')):return 'joint'
    if key.startswith('gear_select'):return 'basic'
    if group=='gears_main':return 'match'
    if key.startswith('ext_ring_'):return 'rows'
    if key.startswith('ext_sp_'):return 'rows'
    if key.startswith('ext_arc_'):return 'arc'
    if group=='addons':return 'faces'
    if group=='print_options':return 'print'
    return GROUPS.get(group,'advanced')


class Field:
    """Keep a control's requested visibility distinct from its source group's."""
    def __init__(self,native,group):
        self.native=native
        self.owner=group
        self.sent=None
        self.isVisible=True

    def __getattr__(self,key):
        return getattr(self.native,key)

    def __setattr__(self,key,value):
        if key == 'text' and self.native.text == value:
            return
        if key=='isVisible' and self.owner is None and self.native.id=='wheel_result':
            self.native.isVisible=value
            self.sent=value
        if key in ('native','owner','isVisible','sent'):
            object.__setattr__(self,key,value)
        else:
            setattr(self.native,key,value)


class Inputs:
    """Collection with local IDs for the existing command handlers."""
    def __init__(self,form,group=None):
        self.form=form
        self.group=group
        self.items={}

    def __iter__(self):
        return iter(self.items.values())

    @property
    def count(self):return len(self.items)

    def item(self,i):return list(self.items.values())[i]

    def itemById(self,key):return self.items[key]

    def addGroupCommandInput(self,key,title):
        group=SimpleNamespace(id=key,name=title,isVisible=True,isExpanded=False)
        group.children=Inputs(self.form,group)
        self.items[key]=group
        return group

    def __getattr__(self,method):
        if not method.startswith('add'):raise AttributeError(method)
        def create(key,*args):
            f=self.form
            panel=section(self.group.id if self.group else '',key)
            target=f.panels[panel].children if panel else f.native
            f.rows.before(target,key)
            node=Field(getattr(target,method)(key,*args),self.group)
            self.items[key]=node
            f.fields[key]=node
            f.locations[key]=panel
            if method == 'addTextBoxCommandInput' and args[-1]:
                f.read_only.add(key)
            elif method in ('addValueInput', 'addIntegerSpinnerCommandInput'):
                f.numeric[key] = method == 'addValueInput'
            return node
        return create


class Form(Inputs):
    def __init__(self,native):
        super().__init__(self)
        self.native=native
        self.rows=compact.Rows()
        self.panels={}
        self.fields={}
        self.read_only = set()
        self.numeric = {}
        self.last_numbers = {}
        self.locations={}
        self.shown=None
        self.last_edit=None
        self.initial={}

    @staticmethod
    def _number(control, has_expression):
        """Snapshot both the value and the formula, in Fusion's own units."""
        try:
            if has_expression:
                if not control.isValidExpression:
                    return None
                return control.value, getattr(control, 'expression', None)
            return control.value
        except (AttributeError, RuntimeError, TypeError, ValueError):
            # An incomplete edit must always go through normal validation.
            return None

    def unchanged_number(self, key):
        previous = self.last_numbers.get(key)
        if previous is None:
            return False
        return previous == self._number(self.fields[key].native, self.numeric[key])

    def begin(self):
        for panel,title in SECTIONS:
            node=self.native.addGroupCommandInput('ui_'+panel,title)
            node.isExpanded=panel=='basic'
            node.tooltip='Expand to edit '+title.lower()+'.'
            self.panels[panel]=node
        # These are feedback only. Keep them out of recipes and section resets.
        joint=self.panels['joint'].children
        self.joint_note=joint.addTextBoxCommandInput('ui_pivot_note','',' ',3,True)
        self.joint_note.isFullWidth=True
        self.joint_note.isVisible=False
        self.joint_apply=joint.addBoolValueInput('ui_pivot_apply','Apply recommended fix',False,'',False)
        self.joint_apply.isVisible=False
        try:self.joint_apply.text='Apply recommended fix'
        except (AttributeError,RuntimeError):pass

    def pivot_feedback(self,message='',action=False):
        text=message or " "
        if self.joint_note.text!=text:self.joint_note.text=text
        for control,show in ((self.joint_note,bool(message)),(self.joint_apply,bool(message and action))):
            if control.isVisible!=show:control.isVisible=show

    def finish(self):
        self.rows.bind(self.fields,self.locations)
        for key,obj in self.fields.items():
            if key in self.read_only:
                continue
            if hasattr(obj,'selectedItem'):
                if obj.selectedItem:self.initial[key]=obj.selectedItem.name
            elif hasattr(obj,'value') and 'TextBox' not in type(obj.native).__name__:
                self.initial[key]=obj.value
        for panel,node in self.panels.items():
            if panel=='export':continue
            button=node.children.addBoolValueInput('reset_ui_'+panel,'Reset section',False,'',False)
            button.tooltip='Restore this section only. Other sections and saved presets are unchanged.'
            try:button.text='Reset section'
            except (AttributeError,RuntimeError):pass

    def reset(self,panel,state):
        if panel=='basic':state.get('height_edits',set()).discard(self.shown)
        for key,val in self.initial.items():
            if self.locations[key]!=panel or key in ('save_defaults','restore_defaults','copy_bearing','revision_hint','override_defaults'):continue
            obj=self.fields[key]
            # A reset can reveal controls hidden by the outgoing joint type.
            # Reset those controls too, without touching other sections.
            pivot=key.startswith(('ext_j_','ext_tip_')) and (
                panel=='joint' or (panel=='basic' and self.fields['ext_j_config'].sent))
            if not obj.sent and not pivot and not (panel=='print' and obj.owner and obj.owner.id=='print_options'):continue
            if obj.owner and obj.owner.id=='profile' and self.shown!='General Settings' and not self.fields['override_defaults'].value:continue
            if key in ('gear_fit_driver','gear_fit_mate'):
                if not any(obj.listItems.item(i).name==val for i in range(obj.listItems.count)):continue
            val=state.get('global_profile',{}).get(key,val) if self.shown!='General Settings' else val
            session_ui.select(obj,val)
        self.panels[panel].isExpanded=True

    def sync(self,kind,state,error=''):
        general=kind=='General Settings'
        used=set()
        for key,obj in self.fields.items():
            show=bool(obj.isVisible and (obj.owner is None or obj.owner.isVisible))
            if obj.sent!=show:
                obj.native.isVisible=show
                obj.sent=show
            if show:used.add(self.locations[key])
        # Capture the displayed values after defaults, resets and linked fields
        # have settled. Hidden controls never suppress an edit when revealed.
        self.last_numbers = {
            key: self._number(self.fields[key].native, has_expression)
            for key, has_expression in self.numeric.items() if self.fields[key].sent
        }
        self.rows.sync()
        for panel,node in self.panels.items():
            show=panel in used
            if node.isVisible!=show:node.isVisible=show
            if self.shown!=kind:
                node.isExpanded=panel=='basic' or (general and panel=='print')
        self.shown=kind
        self.pivot_feedback(state.get('pivot_note','') if 'joint' in used else '',error and state.get('fix'))
        if error:
            msg=error.lower()
            panel=self.locations.get(self.last_edit)
            for words,target in [
                (PIVOT_MESSAGES,'joint'),
                (('teardrop','roof ','print up','print orientation'),'print'),
                (('first column','first row','last column','last row','first hole'),'placement'),
                (('slot travel','slot direction','slot gap','slot end gap','active positions','slot only','positions by row'),'pattern'),
                (('pocket','recess'),'recess'),(('corner radius','fillet radius'),'corners'),
                (('offset window','cutout','hole offset','rib width'),'saving'),
                (('mounting circle','bolt circle','crowds the center'),'rows'),
                (('motor travel','motor column','motor row'),'mount'),(('plate size',),'basic')]:
                target=MERGE.get(target,target)
                if target in used and any(word in msg for word in words):
                    panel=target
                    break
            for code in state.get('fix') or {}:
                dest=self.locations.get(code)
                if dest in used and dest:self.panels[dest].isExpanded=True
            if panel not in used or not panel:panel='basic'
            self.panels[panel].isExpanded=True
