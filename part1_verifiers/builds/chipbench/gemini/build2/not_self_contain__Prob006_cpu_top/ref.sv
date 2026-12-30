module Ref_Control (
    input  [3:0] opcode,
    input  [5:0] func,
    output       RegDst,
    output       Jump,
    output       Branch,
    output       MemRead,
    output       MemtoReg,
    output reg [3:0] ALUOp,
    output       MemWrite,
    output       ALUSrc,
    output       RegWrite,
    output       OpenPort
);
    localparam [5:0] FUNC_WWD   = 6'd28;
    localparam [3:0] OPCODE_BNE = 4'd0;
    localparam [3:0] OPCODE_BEQ = 4'd1;
    localparam [3:0] OPCODE_BGZ = 4'd2;
    localparam [3:0] OPCODE_BLZ = 4'd3;
    localparam [3:0] OPCODE_ADI = 4'd4;
    localparam [3:0] OPCODE_ORI = 4'd5;
    localparam [3:0] OPCODE_LHI = 4'd6;
    localparam [3:0] OPCODE_LWD = 4'd7;
    localparam [3:0] OPCODE_SWD = 4'd8;
    localparam [3:0] OPCODE_JMP = 4'd9;
    localparam [3:0] OPCODE_JAL = 4'd10;
    localparam [3:0] OPCODE_R   = 4'd15;

    assign RegDst   = (opcode == OPCODE_R);
    assign Jump     = (opcode == OPCODE_JMP || opcode == OPCODE_JAL);
    assign Branch   = (opcode == OPCODE_BEQ || opcode == OPCODE_BNE || opcode == OPCODE_BGZ || opcode == OPCODE_BLZ);
    assign MemRead  = (opcode == OPCODE_LWD || opcode == OPCODE_SWD);
    assign MemtoReg = (opcode == OPCODE_LWD);
    assign MemWrite = (opcode == OPCODE_SWD);
    assign ALUSrc   = !(opcode == OPCODE_R || opcode == OPCODE_BEQ || opcode == OPCODE_BNE);
    assign RegWrite = !(opcode == OPCODE_SWD || opcode == OPCODE_BEQ || opcode == OPCODE_BNE ||
                        opcode == OPCODE_BGZ || opcode == OPCODE_BLZ || opcode == OPCODE_JMP || func == FUNC_WWD);
    assign OpenPort = (opcode == OPCODE_R & func == FUNC_WWD);

    always @(*) begin
        if (opcode == OPCODE_R & func < 8) ALUOp = func[3:0];
        else if (opcode == OPCODE_ADI || opcode == OPCODE_LWD || opcode == OPCODE_SWD) ALUOp = 4'd0;
        else if (opcode == OPCODE_ORI) ALUOp = 4'd3;
        else if (opcode == OPCODE_LHI) ALUOp = 4'd8;
        else if (opcode == OPCODE_BNE) ALUOp = 4'd9;
        else if (opcode == OPCODE_BEQ) ALUOp = 4'd10;
        else if (opcode == OPCODE_BGZ) ALUOp = 4'd11;
        else if (opcode == OPCODE_BLZ) ALUOp = 4'd12;
        else ALUOp = 4'd15;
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
        else if (write) register[16*addr3 +: 16] <= data3;
    end

    assign data1 = register[16*addr1 +: 16];
    assign data2 = register[16*addr2 +: 16];
endmodule

module Ref_ALU (
    input  signed [15:0] A,
    input  signed [15:0] B,
    input  [3:0]         OP,
    output reg [15:0]    C,
    output               bcond
);
    always @(*) begin
        case (OP)
            4'd0:  C = A + B;
            4'd1:  C = A - B;
            4'd2:  C = A & B;
            4'd3:  C = A | B;
            4'd4:  C = ~A;
            4'd5:  C = ~A + 1'b1;
            4'd6:  C = A << 1;
            4'd7:  C = A >>> 1;
            4'd8:  C = {B[7:0], 8'b0};
            4'd9:  C = A - B;
            4'd10: C = A - B;
            4'd11: C = A;
            4'd12: C = A;
            default: C = 16'bz;
        endcase
    end

    assign bcond = (OP == 4'd9)  ? (C != 0) :
                   (OP == 4'd10) ? (C == 0) :
                   (OP == 4'd11) ? (C > 0)  :
                   (OP == 4'd12) ? (C < 0)  : 1'b0;
endmodule

module RefModule (
    output        readM,
    output [15:0] address,
    inout  [15:0] data,
    input         inputReady,
    input         reset_n,
    input         clk,
    output reg [15:0] num_inst,
    output [15:0] output_port
);

    localparam [1:0] S_FETCH = 2'd0;
    localparam [1:0] S_EXEC  = 2'd1;
    localparam [1:0] S_MEM   = 2'd2;

    reg [1:0]  state;
    reg [15:0] PC;
    reg [15:0] inst;
    reg [15:0] data_reg;

    wire [3:0]  opcode = inst[15:12];
    wire [1:0]  rs     = inst[11:10];
    wire [1:0]  rt     = inst[9:8];
    wire [1:0]  rd     = inst[7:6];
    wire [5:0]  func   = inst[5:0];
    wire [15:0] imm_se = {{8{inst[7]}}, inst[7:0]};

    wire       RegDst, Jump, Branch, MemRead, MemtoReg, MemWrite, ALUSrc, RegWrite, OpenPort;
    wire [3:0] ALUOp;

    Ref_Control u_ctrl (
        .opcode   (opcode),
        .func     (func),
        .RegDst   (RegDst),
        .Jump     (Jump),
        .Branch   (Branch),
        .MemRead  (MemRead),
        .MemtoReg (MemtoReg),
        .ALUOp    (ALUOp),
        .MemWrite (MemWrite),
        .ALUSrc   (ALUSrc),
        .RegWrite (RegWrite),
        .OpenPort (OpenPort)
    );

    wire [15:0] rf_data1, rf_data2;
    wire [15:0] alu_res;
    wire        bcond;

    wire [1:0]  rf_waddr = RegDst ? rd : rt;
    wire [15:0] rf_wdata = MemtoReg ? data_reg : alu_res;
    wire        rf_we    = ((state == S_EXEC) && !MemRead && RegWrite) ||
                           ((state == S_MEM)  && inputReady && MemtoReg && RegWrite);

    Ref_RF u_rf (
        .write   (rf_we),
        .clk     (clk),
        .reset_n (reset_n),
        .addr1   (rs),
        .addr2   (rt),
        .addr3   (rf_waddr),
        .data1   (rf_data1),
        .data2   (rf_data2),
        .data3   (rf_wdata)
    );

    wire [15:0] alu_b = ALUSrc ? imm_se : rf_data2;

    Ref_ALU u_alu (
        .A     (rf_data1),
        .B     (alu_b),
        .OP    (ALUOp),
        .C     (alu_res),
        .bcond (bcond)
    );

    wire [15:0] next_pc = Jump              ? {PC[15:12], inst[11:0]} :
                          (Branch && bcond) ? (PC + imm_se) :
                                              (PC + 16'd1);

    assign readM       = reset_n && ((state == S_FETCH) || (state == S_MEM && MemtoReg));
    assign address     = (state == S_MEM) ? alu_res : PC;
    assign data        = (reset_n && state == S_MEM && MemWrite) ? rf_data2 : 16'bz;
    assign output_port = (reset_n && state == S_EXEC && OpenPort) ? rf_data1 : 16'bz;

    always @(posedge clk or negedge reset_n) begin
        if (!reset_n) begin
            state    <= S_FETCH;
            PC       <= 16'd0;
            num_inst <= 16'd0;
            inst     <= 16'd0;
            data_reg <= 16'd0;
        end else begin
            case (state)
                S_FETCH: begin
                    if (inputReady) begin
                        inst  <= data;
                        state <= S_EXEC;
                    end
                end
                S_EXEC: begin
                    if (MemRead) begin
                        state <= S_MEM;
                    end else begin
                        PC       <= next_pc;
                        num_inst <= num_inst + 16'd1;
                        state    <= S_FETCH;
                    end
                end
                S_MEM: begin
                    if (inputReady) begin
                        if (MemtoReg) data_reg <= data;
                        PC       <= next_pc;
                        num_inst <= num_inst + 16'd1;
                        state    <= S_FETCH;
                    end
                end
                default: state <= S_FETCH;
            endcase
        end
    end

endmodule
