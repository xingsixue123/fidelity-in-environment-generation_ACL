// Reference: simplified 16-bit multi-cycle CPU.
//   FETCH : readM=1, address=PC, wait for inputReady, capture instruction at the edge where inputReady=1.
//   EXEC  : one cycle (readM=0, address=PC). Non-memory instructions: at the end of this cycle the register file
//           is written, PC and num_inst are updated and the next fetch starts.  WWD drives output_port here.
//   MEM   : LWD: readM=1, address=ALUResult, wait inputReady, dataReg <= data.  SWD: readM=0, address=ALUResult,
//           data driven with ReadData2, wait inputReady.
//   WB    : (LWD only) register write, PC and num_inst update, back to FETCH.  SWD finishes at the MEM edge.
// The provided Control / RF / ALU are included as private copies (Ref_ prefix, macros replaced by literals).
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
    localparam [5:0] F_WWD = 6'd28;
    localparam [3:0] O_ADI = 4'd4, O_ORI = 4'd5, O_LHI = 4'd6, O_LWD = 4'd7, O_SWD = 4'd8,
                     O_BNE = 4'd0, O_BEQ = 4'd1, O_BGZ = 4'd2, O_BLZ = 4'd3, O_JMP = 4'd9, O_JAL = 4'd10, O_R = 4'd15;
    assign RegDst = (opcode==O_R);
    assign Jump = (opcode==O_JMP || opcode==O_JAL);
    assign Branch = (opcode==O_BEQ || opcode==O_BNE || opcode==O_BGZ || opcode==O_BLZ);
    assign MemRead = (opcode==O_LWD || opcode==O_SWD);
    assign MemtoReg = (opcode==O_LWD);
    assign MemWrite = (opcode==O_SWD);
    assign ALUSrc = !(opcode==O_R || opcode==O_BEQ || opcode==O_BNE);
    assign RegWrite = !(opcode==O_SWD || opcode==O_BEQ || opcode==O_BNE || opcode==O_BGZ || opcode==O_BLZ || opcode==O_JMP || func==F_WWD);
    assign OpenPort = (opcode==O_R & func==F_WWD);

    always @(*) begin
        if (opcode==O_R & func<8) ALUOp = func[3:0];
        else if (opcode==O_ADI || opcode==O_LWD || opcode==O_SWD) ALUOp = 0;
        else if (opcode==O_ORI) ALUOp = 3;
        else if (opcode==O_LHI) ALUOp = 8;
        else if (opcode==O_BNE) ALUOp = 9;
        else if (opcode==O_BEQ) ALUOp = 10;
        else if (opcode==O_BGZ) ALUOp = 11;
        else if (opcode==O_BLZ) ALUOp = 12;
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

module RefModule (
    output        readM,
    output [15:0] address,
    inout  [15:0] data,
    input         inputReady,
    input         reset_n,
    input         clk,
    output [15:0] num_inst,
    output [15:0] output_port
);
    localparam [1:0] S_FETCH = 2'd0, S_EXEC = 2'd1, S_MEM = 2'd2, S_WB = 2'd3;

    reg [1:0]  state;
    reg [15:0] pc, ir, dreg, ninst;

    wire [3:0]  opcode = ir[15:12];
    wire [1:0]  rs = ir[11:10], rt = ir[9:8], rd = ir[7:6];
    wire [5:0]  func = ir[5:0];
    wire [7:0]  imm = ir[7:0];
    wire [15:0] imm_se = {{8{imm[7]}}, imm};

    wire RegDst, Jump, Branch, MemRead, MemtoReg, MemWrite, ALUSrc, RegWrite, OpenPort;
    wire [3:0] ALUOp;
    Ref_Control u_ctl (.opcode(opcode), .func(func), .RegDst(RegDst), .Jump(Jump), .Branch(Branch),
                       .MemRead(MemRead), .MemtoReg(MemtoReg), .ALUOp(ALUOp), .MemWrite(MemWrite),
                       .ALUSrc(ALUSrc), .RegWrite(RegWrite), .OpenPort(OpenPort));

    wire is_jal = (opcode == 4'd10);
    wire is_swd = MemWrite;
    wire is_lwd = MemRead & ~MemWrite;

    wire [15:0] rd1, rd2, alu_c;
    wire        bcond;
    Ref_ALU u_alu (.A(rd1), .B(ALUSrc ? imm_se : rd2), .OP(ALUOp), .C(alu_c), .bcond(bcond));

    wire [1:0]  wa = is_jal ? 2'd3 : (RegDst ? rd : rt);
    wire [15:0] wd = is_jal ? (pc + 16'd1) : (MemtoReg ? dreg : alu_c);
    wire        rf_we = reset_n & RegWrite & (((state == S_EXEC) & ~MemRead) | (state == S_WB));
    Ref_RF u_rf (.write(rf_we), .clk(clk), .reset_n(reset_n), .addr1(rs), .addr2(rt), .addr3(wa),
                 .data1(rd1), .data2(rd2), .data3(wd));

    wire [15:0] nextpc = Jump ? {pc[15:12], ir[11:0]} :
                         (Branch & bcond) ? (pc + imm_se) : (pc + 16'd1);

    always @(posedge clk or negedge reset_n) begin
        if (!reset_n) begin
            state <= S_FETCH;
            pc    <= 16'd0;
            ir    <= 16'd0;
            dreg  <= 16'd0;
            ninst <= 16'd0;
        end else begin
            case (state)
                S_FETCH: if (inputReady) begin
                    ir    <= data;
                    state <= S_EXEC;
                end
                S_EXEC: begin
                    if (MemRead) state <= S_MEM;
                    else begin
                        pc    <= nextpc;
                        ninst <= ninst + 16'd1;
                        state <= S_FETCH;
                    end
                end
                S_MEM: if (inputReady) begin
                    if (is_lwd) begin
                        dreg  <= data;
                        state <= S_WB;
                    end else begin
                        pc    <= nextpc;
                        ninst <= ninst + 16'd1;
                        state <= S_FETCH;
                    end
                end
                default: begin   // S_WB
                    pc    <= nextpc;
                    ninst <= ninst + 16'd1;
                    state <= S_FETCH;
                end
            endcase
        end
    end

    assign readM       = reset_n & ((state == S_FETCH) | ((state == S_MEM) & is_lwd));
    assign address     = (state == S_MEM) ? alu_c : pc;
    assign data        = (reset_n & (state == S_MEM) & is_swd) ? rd2 : 16'bz;
    assign num_inst    = ninst;
    assign output_port = (reset_n & (state == S_EXEC) & OpenPort) ? rd1 : 16'bz;
endmodule
