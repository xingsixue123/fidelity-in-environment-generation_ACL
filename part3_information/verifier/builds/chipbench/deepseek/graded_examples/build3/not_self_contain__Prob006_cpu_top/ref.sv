module Ref_Control(
  input [3:0] opcode, input [5:0] func,
  output RegDst, output Jump, output Branch, output MemRead, output MemtoReg,
  output reg [3:0] ALUOp, output MemWrite, output ALUSrc, output RegWrite, output OpenPort);
  assign RegDst = (opcode == 4'd15);
  assign Jump = (opcode == 4'd9 || opcode == 4'd10);
  assign Branch = (opcode == 4'd0 || opcode == 4'd1 || opcode == 4'd2 || opcode == 4'd3);
  assign MemRead = (opcode == 4'd7 || opcode == 4'd8);
  assign MemtoReg = (opcode == 4'd7);
  assign MemWrite = (opcode == 4'd8);
  assign ALUSrc = !(opcode == 4'd15 || opcode == 4'd0 || opcode == 4'd1);
  assign RegWrite = !(opcode == 4'd8 || opcode == 4'd0 || opcode == 4'd1 ||
                      opcode == 4'd2 || opcode == 4'd3 || opcode == 4'd9 || func == 6'd28);
  assign OpenPort = (opcode == 4'd15 && func == 6'd28);
  always @(*) begin
    if (opcode == 4'd15 && func < 6'd8) ALUOp = func[3:0];
    else if (opcode == 4'd4 || opcode == 4'd7 || opcode == 4'd8) ALUOp = 4'd0;
    else if (opcode == 4'd5) ALUOp = 4'd3;
    else if (opcode == 4'd6) ALUOp = 4'd8;
    else if (opcode == 4'd0) ALUOp = 4'd9;
    else if (opcode == 4'd1) ALUOp = 4'd10;
    else if (opcode == 4'd2) ALUOp = 4'd11;
    else if (opcode == 4'd3) ALUOp = 4'd12;
    else ALUOp = 4'd15;
  end
endmodule

module Ref_RF(
  input write, input clk, input reset_n,
  input [1:0] addr1, addr2, addr3,
  output [15:0] data1, data2, input [15:0] data3);
  reg [63:0] register;
  always @(posedge clk or negedge reset_n) begin
    if (!reset_n) register <= 64'b0;
    else if (write) register[16*addr3 +: 16] <= data3;
  end
  assign data1 = register[16*addr1 +: 16];
  assign data2 = register[16*addr2 +: 16];
endmodule

module Ref_ALU(
  input signed [15:0] A, input signed [15:0] B, input [3:0] OP,
  output reg [15:0] C, output bcond);
  always @(*) begin
    case (OP)
      4'd0: C = A + B;
      4'd1: C = A - B;
      4'd2: C = A & B;
      4'd3: C = A | B;
      4'd4: C = ~A;
      4'd5: C = ~A + 16'd1;
      4'd6: C = A << 1;
      4'd7: C = A >>> 1;
      4'd8: C = {B[7:0], 8'b0};
      4'd9: C = A - B;
      4'd10: C = A - B;
      4'd11: C = A;
      4'd12: C = A;
      default: C = 16'bz;
    endcase
  end
  assign bcond = OP == 4'd9  ? (C != 0) :
                 OP == 4'd10 ? (C == 0) :
                 OP == 4'd11 ? (C > 0)  :
                 OP == 4'd12 ? (C < 0)  : 1'b0;
endmodule

module RefModule(
  output readM, output [15:0] address, inout [15:0] data,
  input inputReady, input reset_n, input clk,
  output reg [15:0] num_inst, output [15:0] output_port);
  localparam [2:0] S_FETCH = 3'd0, S_EXEC = 3'd1, S_MEM = 3'd2, S_WB = 3'd3, S_HALT = 3'd4;
  localparam [3:0] OP_R = 4'd15, OP_ADI = 4'd4, OP_ORI = 4'd5, OP_LHI = 4'd6;
  localparam [3:0] OP_LWD = 4'd7, OP_SWD = 4'd8, OP_BNE = 4'd0, OP_BEQ = 4'd1;
  localparam [3:0] OP_BGZ = 4'd2, OP_BLZ = 4'd3, OP_JMP = 4'd9, OP_JAL = 4'd10;
  localparam [5:0] FN_JPR = 6'd25, FN_JRL = 6'd26, FN_RWD = 6'd27, FN_WWD = 6'd28, FN_HLT = 6'd29;

  reg [2:0] state;
  reg [15:0] PC, IR, dataReg;
  wire [3:0] opcode = IR[15:12];
  wire [5:0] func = IR[5:0];
  wire [1:0] rs = IR[11:10];
  wire [1:0] rt = IR[9:8];
  wire [1:0] rd = IR[7:6];
  wire [15:0] imm_se = {{8{IR[7]}}, IR[7:0]};

  wire RegDst, Jump, Branch, MemRead, MemtoReg, MemWrite, ALUSrc, RegWrite, OpenPort;
  wire [3:0] ALUOp;
  Ref_Control u_ctrl(.opcode(opcode), .func(func), .RegDst(RegDst), .Jump(Jump), .Branch(Branch),
    .MemRead(MemRead), .MemtoReg(MemtoReg), .ALUOp(ALUOp), .MemWrite(MemWrite),
    .ALUSrc(ALUSrc), .RegWrite(RegWrite), .OpenPort(OpenPort));

  wire [15:0] rd1, rd2, alu_c, wb_data, alu_b;
  wire bcond, rf_we;
  wire [1:0] wb_addr;
  assign alu_b = ALUSrc ? imm_se : rd2;
  Ref_RF u_rf(.write(rf_we), .clk(clk), .reset_n(reset_n), .addr1(rs), .addr2(rt),
    .addr3(wb_addr), .data1(rd1), .data2(rd2), .data3(wb_data));
  Ref_ALU u_alu(.A(rd1), .B(alu_b), .OP(ALUOp), .C(alu_c), .bcond(bcond));

  wire isR = (opcode == OP_R);
  wire is_jpr = isR && (func == FN_JPR);
  wire is_jrl = isR && (func == FN_JRL);
  wire is_rwd = isR && (func == FN_RWD);
  wire is_hlt = isR && (func == FN_HLT);
  wire is_lwd = (opcode == OP_LWD);
  wire is_swd = (opcode == OP_SWD);
  wire is_jal = (opcode == OP_JAL);
  wire is_mem = is_lwd | is_swd;
  wire is_read_mem = is_lwd | is_rwd;

  wire [15:0] pc_plus1 = PC + 16'd1;
  wire [15:0] br_tgt = PC + imm_se;
  wire [15:0] next_pc = Jump ? {PC[15:12], IR[11:0]} :
                        (is_jpr | is_jrl) ? rd1 :
                        (Branch & bcond) ? br_tgt : pc_plus1;

  wire wb_en = (isR & ((func <= 6'd7) | is_jrl | is_rwd)) |
               (opcode == OP_ADI) | (opcode == OP_ORI) |
               (opcode == OP_LHI) | is_lwd | is_jal;
  wire exec_direct = (state == S_EXEC) & ~is_mem & ~is_rwd;
  assign rf_we = wb_en & ((state == S_WB) | exec_direct);
  assign wb_addr = is_jal ? 2'd3 : (RegDst ? rd : rt);
  assign wb_data = (is_lwd | is_rwd) ? dataReg :
                   (is_jal | is_jrl) ? pc_plus1 : alu_c;

  assign readM = reset_n & ((state == S_FETCH) | ((state == S_MEM) & is_read_mem));
  assign address = ((state == S_MEM) & is_mem) ? alu_c : PC;
  assign data = ((state == S_MEM) & is_swd) ? rd2 : 16'bz;
  assign output_port = ((state == S_EXEC) & OpenPort) ? rd1 : 16'bz;

  always @(posedge clk or negedge reset_n) begin
    if (!reset_n) begin
      state <= S_FETCH;
      PC <= 16'd0;
      num_inst <= 16'd0;
      IR <= 16'd0;
      dataReg <= 16'd0;
    end else begin
      case (state)
        S_FETCH: if (inputReady) begin
          IR <= data;
          state <= S_EXEC;
        end
        S_EXEC: begin
          if (is_hlt) state <= S_HALT;
          else if (is_mem | is_rwd) state <= S_MEM;
          else begin
            PC <= next_pc;
            num_inst <= num_inst + 16'd1;
            state <= S_FETCH;
          end
        end
        S_MEM: if (inputReady) begin
          if (is_read_mem) begin
            dataReg <= data;
            state <= S_WB;
          end else begin
            PC <= next_pc;
            num_inst <= num_inst + 16'd1;
            state <= S_FETCH;
          end
        end
        S_WB: begin
          PC <= next_pc;
          num_inst <= num_inst + 16'd1;
          state <= S_FETCH;
        end
        default: state <= S_HALT;
      endcase
    end
  end
endmodule
