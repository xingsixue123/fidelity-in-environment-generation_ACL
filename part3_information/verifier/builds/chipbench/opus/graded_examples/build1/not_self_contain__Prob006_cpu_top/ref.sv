// Reference: multi-cycle CPU built from copies of the provided Control / RF / ALU modules
// (renamed Ref_*; the candidate must define Control/RF/ALU itself).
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
    localparam [5:0] F_JPR = 6'd25, F_JRL = 6'd26, F_RWD = 6'd27, F_HLT = 6'd29;
    localparam [3:0] OP_ADI = 4'd4, OP_ORI = 4'd5, OP_LHI = 4'd6, OP_LWD = 4'd7, OP_SWD = 4'd8,
                     OP_JAL = 4'd10, OP_R = 4'd15;
    localparam [2:0] S_FETCH = 3'd0, S_EXEC = 3'd1, S_MEM = 3'd2, S_WB = 3'd3, S_HALT = 3'd4;

    reg [2:0]  state;
    reg [15:0] PC, IR, dataReg, ninst;

    wire [3:0]  opcode = IR[15:12];
    wire [5:0]  func   = IR[5:0];
    wire [1:0]  rs = IR[11:10], rt = IR[9:8], rd = IR[7:6];
    wire [15:0] imm_se = {{8{IR[7]}}, IR[7:0]};

    wire RegDst, Jump, Branch, MemRead, MemtoReg, MemWrite, ALUSrc, RegWrite, OpenPort;
    wire [3:0] ALUOp;
    Ref_Control u_ctrl (.opcode(opcode), .func(func), .RegDst(RegDst), .Jump(Jump), .Branch(Branch),
                        .MemRead(MemRead), .MemtoReg(MemtoReg), .ALUOp(ALUOp), .MemWrite(MemWrite),
                        .ALUSrc(ALUSrc), .RegWrite(RegWrite), .OpenPort(OpenPort));

    wire [15:0] rd1, rd2, alu_c;
    wire        bcond;
    wire        rf_we;
    wire [1:0]  rf_waddr;
    wire [15:0] rf_wdata;
    Ref_RF  u_rf  (.write(rf_we), .clk(clk), .reset_n(reset_n), .addr1(rs), .addr2(rt), .addr3(rf_waddr),
                   .data1(rd1), .data2(rd2), .data3(rf_wdata));
    Ref_ALU u_alu (.A(rd1), .B(ALUSrc ? imm_se : rd2), .OP(ALUOp), .C(alu_c), .bcond(bcond));

    wire isR    = (opcode == OP_R);
    wire is_jpr = isR && (func == F_JPR);
    wire is_jrl = isR && (func == F_JRL);
    wire is_hlt = isR && (func == F_HLT);
    wire is_jal = (opcode == OP_JAL);
    wire is_lwd = (opcode == OP_LWD);
    wire is_swd = (opcode == OP_SWD);

    wire [15:0] pc_plus1 = PC + 16'd1;
    wire [15:0] next_pc  = Jump              ? {PC[15:12], IR[11:0]} :
                           (is_jpr || is_jrl) ? rd1 :
                           (Branch && bcond)  ? PC + imm_se : pc_plus1;

    // register write-back per the instruction set (ADD..SHR, JRL, ADI, ORI, LHI, JAL; LWD in WB)
    wire wb_alu = (isR && (func <= 6'd7)) || (opcode == OP_ADI) || (opcode == OP_ORI) || (opcode == OP_LHI);
    assign rf_we    = ((state == S_EXEC) && (wb_alu || is_jrl || is_jal)) || (state == S_WB);
    assign rf_waddr = is_jal ? 2'd3 : (RegDst ? rd : rt);
    assign rf_wdata = (state == S_WB) ? dataReg : ((is_jal || is_jrl) ? pc_plus1 : alu_c);

    assign readM       = reset_n && ((state == S_FETCH) || ((state == S_MEM) && is_lwd));
    assign address     = (state == S_MEM) ? alu_c : PC;
    assign data        = ((state == S_MEM) && is_swd) ? rd2 : 16'bz;
    assign output_port = ((state == S_EXEC) && OpenPort) ? rd1 : 16'bz;
    assign num_inst    = ninst;

    always @(posedge clk or negedge reset_n) begin
        if (!reset_n) begin
            state   <= S_FETCH;
            PC      <= 16'd0;
            IR      <= 16'd0;
            dataReg <= 16'd0;
            ninst   <= 16'd0;
        end else begin
            case (state)
                S_FETCH: if (inputReady) begin IR <= data; state <= S_EXEC; end
                S_EXEC: begin
                    if (is_hlt)                   state <= S_HALT;
                    else if (is_lwd || is_swd)    state <= S_MEM;
                    else begin PC <= next_pc; ninst <= ninst + 16'd1; state <= S_FETCH; end
                end
                S_MEM: if (inputReady) begin
                    if (is_lwd) begin dataReg <= data; state <= S_WB; end
                    else begin PC <= next_pc; ninst <= ninst + 16'd1; state <= S_FETCH; end
                end
                S_WB: begin PC <= next_pc; ninst <= ninst + 16'd1; state <= S_FETCH; end
                default: state <= S_HALT;
            endcase
        end
    end
endmodule

module Ref_Control (
    input  [3:0] opcode,
    input  [5:0] func,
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
    localparam [3:0] OP_ADI = 4'd4, OP_ORI = 4'd5, OP_LHI = 4'd6, OP_LWD = 4'd7, OP_SWD = 4'd8,
                     OP_BNE = 4'd0, OP_BEQ = 4'd1, OP_BGZ = 4'd2, OP_BLZ = 4'd3,
                     OP_JMP = 4'd9, OP_JAL = 4'd10, OP_R = 4'd15;
    assign RegDst   = (opcode == OP_R);
    assign Jump     = (opcode == OP_JMP || opcode == OP_JAL);
    assign Branch   = (opcode == OP_BEQ || opcode == OP_BNE || opcode == OP_BGZ || opcode == OP_BLZ);
    assign MemRead  = (opcode == OP_LWD || opcode == OP_SWD);
    assign MemtoReg = (opcode == OP_LWD);
    assign MemWrite = (opcode == OP_SWD);
    assign ALUSrc   = !(opcode == OP_R || opcode == OP_BEQ || opcode == OP_BNE);
    assign RegWrite = !(opcode == OP_SWD || opcode == OP_BEQ || opcode == OP_BNE || opcode == OP_BGZ ||
                        opcode == OP_BLZ || opcode == OP_JMP || func == F_WWD);
    assign OpenPort = (opcode == OP_R & func == F_WWD);
    always @(*) begin
        if (opcode == OP_R & func < 8) ALUOp = func[3:0];
        else if (opcode == OP_ADI || opcode == OP_LWD || opcode == OP_SWD) ALUOp = 0;
        else if (opcode == OP_ORI) ALUOp = 3;
        else if (opcode == OP_LHI) ALUOp = 8;
        else if (opcode == OP_BNE) ALUOp = 9;
        else if (opcode == OP_BEQ) ALUOp = 10;
        else if (opcode == OP_BGZ) ALUOp = 11;
        else if (opcode == OP_BLZ) ALUOp = 12;
        else ALUOp = 15;
    end
endmodule

module Ref_RF (
    input         write,
    input         clk,
    input         reset_n,
    input  [1:0]  addr1,
    input  [1:0]  addr2,
    input  [1:0]  addr3,
    output [15:0] data1,
    output [15:0] data2,
    input  [15:0] data3
);
    reg [63:0] register;
    always @(posedge clk, negedge reset_n) begin
        if (!reset_n) register <= 64'b0;
        else if (write) register[16*addr3+: 16] <= data3;
    end
    assign data1 = register[16*addr1+: 16];
    assign data2 = register[16*addr2+: 16];
endmodule

module Ref_ALU (
    input  signed [15:0] A,
    input  signed [15:0] B,
    input         [3:0]  OP,
    output reg    [15:0] C,
    output               bcond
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
    assign bcond = OP == 9  ? (C != 0) :
                   OP == 10 ? (C == 0) :
                   OP == 11 ? (C > 0)  :
                   OP == 12 ? (C < 0)  : 0;
endmodule
