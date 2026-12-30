module RefModule (
  output readM,
  output [15:0] address,
  inout  [15:0] data,
  input  inputReady,
  input  reset_n,
  input  clk,
  output reg [15:0] num_inst,
  output reg [15:0] output_port
);
  localparam [3:0] OP_BNE = 4'd0;
  localparam [3:0] OP_BEQ = 4'd1;
  localparam [3:0] OP_BGZ = 4'd2;
  localparam [3:0] OP_BLZ = 4'd3;
  localparam [3:0] OP_ADI = 4'd4;
  localparam [3:0] OP_ORI = 4'd5;
  localparam [3:0] OP_LHI = 4'd6;
  localparam [3:0] OP_LWD = 4'd7;
  localparam [3:0] OP_SWD = 4'd8;
  localparam [3:0] OP_JMP = 4'd9;
  localparam [3:0] OP_JAL = 4'd10;
  localparam [3:0] OP_R   = 4'd15;

  localparam [5:0] FN_ADD=6'd0, FN_SUB=6'd1, FN_AND=6'd2, FN_ORR=6'd3;
  localparam [5:0] FN_NOT=6'd4, FN_TCP=6'd5, FN_SHL=6'd6, FN_SHR=6'd7;
  localparam [5:0] FN_JPR=6'd25, FN_JRL=6'd26, FN_RWD=6'd27, FN_WWD=6'd28;
  localparam [5:0] FN_HLT=6'd29, FN_ENI=6'd30, FN_DSI=6'd31;

  localparam [1:0] ST_FETCH=2'd0, ST_EXEC=2'd1, ST_MEM=2'd2, ST_HALT=2'd3;

  reg [15:0] rf [0:3];
  reg [15:0] pc;
  reg [15:0] instr;
  reg [15:0] mem_addr;
  reg [1:0] state;
  integer i;

  wire [3:0] opcode = instr[15:12];
  wire [1:0] rs = instr[11:10];
  wire [1:0] rt = instr[9:8];
  wire [1:0] rd = instr[7:6];
  wire [7:0] imm = instr[7:0];
  wire [5:0] func = instr[5:0];
  wire signed [15:0] simm = {{8{imm[7]}}, imm};

  wire [15:0] rs_val = rf[rs];
  wire [15:0] rt_val = rf[rt];
  wire [15:0] pc_plus1 = pc + 16'd1;
  wire [15:0] branch_target = pc + simm;
  wire [15:0] jump_target = {pc[15:12], instr[11:0]};

  wire is_branch = (opcode == OP_BNE) || (opcode == OP_BEQ) ||
                   (opcode == OP_BGZ) || (opcode == OP_BLZ);
  wire is_jump = (opcode == OP_JMP) || (opcode == OP_JAL);
  wire is_load = (opcode == OP_LWD);
  wire is_store = (opcode == OP_SWD);
  wire is_mem = is_load || is_store;
  wire is_rtype = (opcode == OP_R);
  wire is_jal = (opcode == OP_JAL);
  wire is_jpr = is_rtype && (func == FN_JPR);
  wire is_jrl = is_rtype && (func == FN_JRL);
  wire is_rwd = is_rtype && (func == FN_RWD);
  wire is_wwd = is_rtype && (func == FN_WWD);
  wire is_hlt = is_rtype && (func == FN_HLT);
  wire is_eni = is_rtype && (func == FN_ENI);
  wire is_dsi = is_rtype && (func == FN_DSI);

  wire regdst = is_rtype;
  wire alusrc = !(is_rtype || (opcode == OP_BEQ) || (opcode == OP_BNE));

  reg [3:0] aluop;
  always @(*) begin
    if (is_rtype && (func < 6'd8)) aluop = func[3:0];
    else if ((opcode == OP_ADI) || is_load || is_store) aluop = 4'd0;
    else if (opcode == OP_ORI) aluop = 4'd3;
    else if (opcode == OP_LHI) aluop = 4'd8;
    else if (opcode == OP_BNE) aluop = 4'd9;
    else if (opcode == OP_BEQ) aluop = 4'd10;
    else if (opcode == OP_BGZ) aluop = 4'd11;
    else if (opcode == OP_BLZ) aluop = 4'd12;
    else aluop = 4'd15;
  end

  wire signed [15:0] alu_a = rs_val;
  wire signed [15:0] alu_b = alusrc ? simm : rt_val;
  reg [15:0] alu_c;
  always @(*) begin
    case (aluop)
      4'd0:  alu_c = alu_a + alu_b;
      4'd1:  alu_c = alu_a - alu_b;
      4'd2:  alu_c = alu_a & alu_b;
      4'd3:  alu_c = alu_a | alu_b;
      4'd4:  alu_c = ~alu_a;
      4'd5:  alu_c = ~alu_a + 16'd1;
      4'd6:  alu_c = alu_a << 1;
      4'd7:  alu_c = alu_a >>> 1;
      4'd8:  alu_c = {alu_b[7:0], 8'b0};
      4'd9:  alu_c = alu_a - alu_b;
      4'd10: alu_c = alu_a - alu_b;
      4'd11: alu_c = alu_a;
      4'd12: alu_c = alu_a;
      default: alu_c = 16'bz;
    endcase
  end
  wire signed [15:0] alu_signed = alu_c;
  wire bcond = (aluop == 4'd9)  ? (alu_c != 16'd0) :
               (aluop == 4'd10) ? (alu_c == 16'd0) :
               (aluop == 4'd11) ? (alu_signed > 0) :
               (aluop == 4'd12) ? (alu_signed < 0) : 1'b0;

  wire is_alu_r = is_rtype && !is_jpr && !is_jrl && !is_rwd && !is_wwd && !is_hlt && !is_eni && !is_dsi;
  wire is_imm_w = (opcode == OP_ADI) || (opcode == OP_ORI) || (opcode == OP_LHI);
  wire do_regwrite = is_imm_w || is_alu_r || is_jal || is_jrl || is_rwd;
  wire [1:0] waddr = is_jal ? 2'd3 : (regdst ? rd : rt);
  wire [15:0] wdata = (is_jal || is_jrl) ? pc_plus1 : (is_rwd ? data : alu_c);

  wire [15:0] next_pc = (is_jpr || is_jrl) ? rs_val :
                        (is_jump ? jump_target :
                         ((is_branch && bcond) ? branch_target : pc_plus1));

  assign readM = reset_n && ((state == ST_FETCH) || (state == ST_MEM));
  assign address = (state == ST_MEM) ? mem_addr : pc;
  assign data = ((state == ST_MEM) && is_store) ? rt_val : 16'bz;

  always @(*) begin
    if ((state == ST_EXEC) && is_wwd) output_port = rs_val;
    else output_port = 16'bz;
  end

  always @(posedge clk or negedge reset_n) begin
    if (!reset_n) begin
      pc       <= 16'd0;
      instr    <= 16'd0;
      mem_addr <= 16'd0;
      num_inst <= 16'd0;
      state    <= ST_FETCH;
      for (i = 0; i < 4; i = i + 1)
        rf[i] <= 16'd0;
    end else begin
      case (state)
        ST_FETCH: begin
          if (inputReady) begin
            instr <= data;
            state <= ST_EXEC;
          end
        end
        ST_EXEC: begin
          if (is_hlt) begin
            num_inst <= num_inst + 16'd1;
            state <= ST_HALT;
          end else if (is_mem) begin
            mem_addr <= alu_c;
            state <= ST_MEM;
          end else begin
            if (do_regwrite)
              rf[waddr] <= wdata;
            pc <= next_pc;
            num_inst <= num_inst + 16'd1;
            state <= ST_FETCH;
          end
        end
        ST_MEM: begin
          if (inputReady) begin
            if (is_load)
              rf[rt] <= data;
            pc <= next_pc;
            num_inst <= num_inst + 16'd1;
            state <= ST_FETCH;
          end
        end
        ST_HALT: begin
          state <= ST_HALT;
        end
        default: state <= ST_FETCH;
      endcase
    end
  end
endmodule
