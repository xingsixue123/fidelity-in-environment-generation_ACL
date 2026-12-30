// Reference multi-cycle 16-bit CPU (private Ref_* copies of the provided Control / RF / ALU; no `define macros used).
//
// Cycle structure (one clock = one state):
//   FETCH : readM=1, address=PC; at the edge where inputReady=1 the instruction is captured from `data`
//   EXEC  : readM=0, address=PC (WWD drives output_port=R[rs] only in this cycle).
//           No memory access -> at the next edge: RF write, PC <= nextPC, num_inst++, start of next FETCH.
//           LWD/SWD          -> go to MEM; HLT -> HALT (readM stays 0 forever, nothing else changes).
//   MEM   : address=ALUResult. LWD: readM=1, SWD: readM=0 and data driven with R[rt]; wait for inputReady.
//           Completion edge: SWD -> PC/num_inst update + FETCH; LWD -> (LWB=0) register write + PC/num_inst update + FETCH,
//                                                                  (LWB=1) capture into dataReg, one extra WB cycle
//   The two LWD variants differ only in whether a WB cycle follows (the prompt does not pin that down).
// reset_n is asynchronous: PC, num_inst, readM are 0 while low; readM rises combinationally as soon as reset_n is high.
module Ref_Control(
    input [3:0] opcode,
    input [5:0] func,
    output RegDst,
    output Jump,
    output Branch,
    output MemRead,
    output MemtoReg,
    output reg [3:0] ALUOp,
    output MemWrite,
    output ALUSrc,
    output RegWrite,
    output OpenPort
    );
    assign RegDst = (opcode==4'd15);
    assign Jump = (opcode==4'd9 || opcode==4'd10);
    assign Branch = (opcode==4'd1 || opcode==4'd0 || opcode==4'd2 || opcode==4'd3);
    assign MemRead = (opcode==4'd7 || opcode==4'd8);
    assign MemtoReg = (opcode==4'd7);
    assign MemWrite = (opcode==4'd8);
    assign ALUSrc = !(opcode==4'd15 || opcode==4'd1 || opcode==4'd0);
    assign RegWrite = !(opcode==4'd8 || opcode==4'd1 || opcode==4'd0 || opcode==4'd2 || opcode==4'd3 || opcode==4'd9 || func==6'd28);
    assign OpenPort = (opcode==4'd15 & func==6'd28);
    always @(*) begin
        if (opcode==4'd15 & func<8) ALUOp = func[3:0];
        else if (opcode==4'd4 || opcode==4'd7 || opcode==4'd8) ALUOp = 0;
        else if (opcode==4'd5) ALUOp = 3;
        else if (opcode==4'd6) ALUOp = 8;
        else if (opcode==4'd0) ALUOp = 9;
        else if (opcode==4'd1) ALUOp = 10;
        else if (opcode==4'd2) ALUOp = 11;
        else if (opcode==4'd3) ALUOp = 12;
        else ALUOp = 15;
    end
endmodule

module Ref_RF(
    input write,
    input clk,
    input reset_n,
    input [1:0] addr1,
    input [1:0] addr2,
    input [1:0] addr3,
    output [15:0] data1,
    output [15:0] data2,
    input [15:0] data3
    );
    reg [63:0] register;
    always @(posedge clk, negedge reset_n) begin
        if (!reset_n) register <= 64'b0;
        else if (write) register[16*addr3+: 16] <= data3;
    end
    assign data1 = register[16*addr1+: 16];
    assign data2 = register[16*addr2+: 16];
endmodule

module Ref_ALU(
    input signed [15:0] A,
    input signed [15:0] B,
    input [3:0] OP,
    output reg [15:0] C,
    output bcond
    );
    always @(*) begin
        case (OP)
            0:  C = A + B;
            1:  C = A - B;
            2:  C = A & B;
            3:  C = A | B;
            4:  C = ~A;
            5:  C = ~A + 1'b1;
            6:  C = A << 1;
            7:  C = A >>> 1;
            8:  C = {B[7:0], 8'b0};
            9:  C = A - B;
            10: C = A - B;
            11: C = A;
            12: C = A;
            default: C = 16'bz;
        endcase
    end
    assign bcond = OP==9  ? (C!=0) :
                   OP==10 ? (C==0) :
                   OP==11 ? (C>0)  :
                   OP==12 ? (C<0)  : 0;
endmodule

module RefModule #(parameter LWB = 0) (
    output        readM,
    output [15:0] address,
    inout  [15:0] data,
    input         inputReady,
    input         reset_n,
    input         clk,
    output reg [15:0] num_inst,
    output [15:0] output_port
);
    localparam [2:0] S_FETCH = 3'd0, S_EXEC = 3'd1, S_MEM = 3'd2, S_WB = 3'd3, S_HALT = 3'd4;

    reg [2:0]  state;
    reg [15:0] PC;
    reg [15:0] IR;
    reg [15:0] dataReg;
    reg        halted;          // visible to the testbench (hierarchically): set once HLT has executed

    wire [3:0]  opcode = IR[15:12];
    wire [5:0]  func   = IR[5:0];
    wire [1:0]  rs     = IR[11:10];
    wire [1:0]  rt     = IR[9:8];
    wire [1:0]  rd     = IR[7:6];
    wire [15:0] imm_se = {{8{IR[7]}}, IR[7:0]};

    wire       RegDst, Jump, Branch, MemRead, MemtoReg, MemWrite, ALUSrc, RegWrite, OpenPort;
    wire [3:0] ALUOp;
    Ref_Control u_ctrl(
        .opcode(opcode), .func(func),
        .RegDst(RegDst), .Jump(Jump), .Branch(Branch), .MemRead(MemRead),
        .MemtoReg(MemtoReg), .ALUOp(ALUOp), .MemWrite(MemWrite),
        .ALUSrc(ALUSrc), .RegWrite(RegWrite), .OpenPort(OpenPort)
    );

    wire [15:0] rd1, rd2, alu_c, wb_data, alu_b;
    wire        bcond, rf_we;
    wire [1:0]  wb_addr;

    assign alu_b = ALUSrc ? imm_se : rd2;

    Ref_RF u_rf(
        .write(rf_we), .clk(clk), .reset_n(reset_n),
        .addr1(rs), .addr2(rt), .addr3(wb_addr),
        .data1(rd1), .data2(rd2), .data3(wb_data)
    );

    Ref_ALU u_alu(.A(rd1), .B(alu_b), .OP(ALUOp), .C(alu_c), .bcond(bcond));

    wire isR    = (opcode == 4'd15);
    wire is_jpr = isR & (func == 6'd25);
    wire is_jrl = isR & (func == 6'd26);
    wire is_hlt = isR & (func == 6'd29);
    wire is_lwd = (opcode == 4'd7);
    wire is_swd = (opcode == 4'd8);
    wire is_jal = (opcode == 4'd10);
    wire is_mem = is_lwd | is_swd;

    wire [15:0] pc_plus1 = PC + 16'd1;
    wire [15:0] br_tgt   = PC + imm_se;
    wire [15:0] next_pc  = Jump ? {PC[15:12], IR[11:0]} :
                           (is_jpr | is_jrl) ? rd1 :
                           (Branch & bcond) ? br_tgt : pc_plus1;

    // register write enable per instruction (own decode, independent of Control.RegWrite)
    wire wb_en = (isR & ((func <= 6'd7) | is_jrl)) |
                 (opcode == 4'd4) | (opcode == 4'd5) | (opcode == 4'd6) | is_lwd | is_jal;

    wire exec_direct = (state == S_EXEC) & ~is_mem & ~is_hlt;
    wire lwd_fused   = (state == S_MEM) & inputReady & is_lwd & (LWB == 0);
    assign rf_we   = wb_en & (exec_direct | lwd_fused | (state == S_WB));
    assign wb_addr = is_jal ? 2'd3 : (RegDst ? rd : rt);
    assign wb_data = is_lwd ? ((state == S_MEM) ? data : dataReg) :
                     (is_jal | is_jrl) ? pc_plus1 : alu_c;

    assign readM       = reset_n & ((state == S_FETCH) | ((state == S_MEM) & is_lwd));
    assign address     = (state == S_MEM) ? alu_c : PC;
    assign data        = ((state == S_MEM) & is_swd) ? rd2 : 16'bz;
    assign output_port = ((state == S_EXEC) & OpenPort) ? rd1 : 16'bz;

    always @(posedge clk or negedge reset_n) begin
        if (!reset_n) begin
            state    <= S_FETCH;
            PC       <= 16'd0;
            num_inst <= 16'd0;
            IR       <= 16'd0;
            dataReg  <= 16'd0;
            halted   <= 1'b0;
        end else begin
            case (state)
                S_FETCH: begin
                    if (inputReady) begin
                        IR    <= data;
                        state <= S_EXEC;
                    end
                end
                S_EXEC: begin
                    if (is_hlt) begin
                        state  <= S_HALT;
                        halted <= 1'b1;
                    end else if (is_mem) begin
                        state <= S_MEM;
                    end else begin
                        PC       <= next_pc;
                        num_inst <= num_inst + 16'd1;
                        state    <= S_FETCH;
                    end
                end
                S_MEM: begin
                    if (inputReady) begin
                        if (is_lwd && LWB != 0) begin
                            dataReg <= data;
                            state   <= S_WB;
                        end else begin
                            PC       <= next_pc;
                            num_inst <= num_inst + 16'd1;
                            state    <= S_FETCH;
                        end
                    end
                end
                S_WB: begin
                    PC       <= next_pc;
                    num_inst <= num_inst + 16'd1;
                    state    <= S_FETCH;
                end
                default: state <= S_HALT;
            endcase
        end
    end
endmodule
