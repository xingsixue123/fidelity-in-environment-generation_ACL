module Ref_Control (
    input  logic [3:0] opcode,
    input  logic [5:0] func,
    output logic       RegDst,
    output logic       Jump,
    output logic       Branch,
    output logic       MemRead,
    output logic       MemtoReg,
    output logic [3:0] ALUOp,
    output logic       MemWrite,
    output logic       ALUSrc,
    output logic       RegWrite,
    output logic       OpenPort
);
    localparam logic [5:0] FUNC_WWD   = 6'd28;
    localparam logic [3:0] OPCODE_BNE = 4'd0;
    localparam logic [3:0] OPCODE_BEQ = 4'd1;
    localparam logic [3:0] OPCODE_BGZ = 4'd2;
    localparam logic [3:0] OPCODE_BLZ = 4'd3;
    localparam logic [3:0] OPCODE_ADI = 4'd4;
    localparam logic [3:0] OPCODE_ORI = 4'd5;
    localparam logic [3:0] OPCODE_LHI = 4'd6;
    localparam logic [3:0] OPCODE_LWD = 4'd7;
    localparam logic [3:0] OPCODE_SWD = 4'd8;
    localparam logic [3:0] OPCODE_JMP = 4'd9;
    localparam logic [3:0] OPCODE_JAL = 4'd10;
    localparam logic [3:0] OPCODE_R   = 4'd15;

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
        if (opcode == OPCODE_R & func < 6'd8) ALUOp = func[3:0];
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
    input  logic        write,
    input  logic        clk,
    input  logic        reset_n,
    input  logic [1:0]  addr1,
    input  logic [1:0]  addr2,
    input  logic [1:0]  addr3,
    output logic [15:0] data1,
    output logic [15:0] data2,
    input  logic [15:0] data3
);
    logic [63:0] register;

    always @(posedge clk or negedge reset_n) begin
        if (!reset_n)
            register <= 64'b0;
        else if (write)
            register[16*addr3 +: 16] <= data3;
    end

    assign data1 = register[16*addr1 +: 16];
    assign data2 = register[16*addr2 +: 16];
endmodule

module Ref_ALU (
    input  logic signed [15:0] A,
    input  logic signed [15:0] B,
    input  logic [3:0]         OP,
    output logic [15:0]        C,
    output logic               bcond
);
    always @(*) begin
        case (OP)
            4'd0:    C = A + B;
            4'd1:    C = A - B;
            4'd2:    C = A & B;
            4'd3:    C = A | B;
            4'd4:    C = ~A;
            4'd5:    C = ~A + 1'b1;
            4'd6:    C = A << 1;
            4'd7:    C = A >>> 1;
            4'd8:    C = {B[7:0], 8'b0};
            4'd9:    C = A - B;
            4'd10:   C = A - B;
            4'd11:   C = A;
            4'd12:   C = A;
            default: C = 16'bz;
        endcase
    end

    assign bcond = (OP == 4'd9)  ? (C != 0) :
                   (OP == 4'd10) ? (C == 0) :
                   (OP == 4'd11) ? (C > 0)  :
                   (OP == 4'd12) ? (C < 0)  : 1'b0;
endmodule

module RefModule (
    output logic        readM,
    output logic [15:0] address,
    inout  wire  [15:0] data,
    input  logic        inputReady,
    input  logic        reset_n,
    input  logic        clk,
    output logic [15:0] num_inst,
    output logic [15:0] output_port
);
    localparam logic ST_FETCH = 1'b0;
    localparam logic ST_EXEC  = 1'b1;

    logic        state;
    logic [15:0] pc;
    logic [15:0] inst;
    logic [15:0] num_inst_r;

    wire [3:0]  opcode = inst[15:12];
    wire [1:0]  rs     = inst[11:10];
    wire [1:0]  rt     = inst[9:8];
    wire [1:0]  rd     = inst[7:6];
    wire [7:0]  imm    = inst[7:0];
    wire [5:0]  func   = inst[5:0];
    wire [15:0] sext_imm = {{8{imm[7]}}, imm};

    logic       RegDst, Jump, Branch, MemRead, MemtoReg, MemWrite, ALUSrc, RegWrite, OpenPort;
    logic [3:0] ALUOp;
    logic [15:0] rf_data1, rf_data2;
    logic [15:0] alu_c;
    logic        bcond;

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

    wire       rf_we    = (state == ST_EXEC) && RegWrite;
    wire [1:0] rf_waddr = RegDst ? rd : rt;

    Ref_RF u_rf (
        .write   (rf_we),
        .clk     (clk),
        .reset_n (reset_n),
        .addr1   (rs),
        .addr2   (rt),
        .addr3   (rf_waddr),
        .data1   (rf_data1),
        .data2   (rf_data2),
        .data3   (alu_c)
    );

    wire [15:0] alu_b = ALUSrc ? sext_imm : rf_data2;

    Ref_ALU u_alu (
        .A     (rf_data1),
        .B     (alu_b),
        .OP    (ALUOp),
        .C     (alu_c),
        .bcond (bcond)
    );

    wire [15:0] next_pc = Jump ? {pc[15:12], inst[11:0]} :
                          ((Branch && bcond) ? (pc + sext_imm) : (pc + 16'd1));

    always @(posedge clk or negedge reset_n) begin
        if (!reset_n) begin
            state      <= ST_FETCH;
            pc         <= 16'd0;
            inst       <= 16'd0;
            num_inst_r <= 16'd0;
        end else begin
            if (state == ST_FETCH) begin
                if (inputReady) begin
                    inst  <= data;
                    state <= ST_EXEC;
                end
            end else begin
                pc         <= next_pc;
                num_inst_r <= num_inst_r + 16'd1;
                state      <= ST_FETCH;
            end
        end
    end

    assign readM       = reset_n && (state == ST_FETCH);
    assign address     = pc;
    assign num_inst    = num_inst_r;
    assign output_port = (reset_n && (state == ST_EXEC) && OpenPort) ? rf_data1 : 16'bz;
    assign data        = 16'bz;
endmodule
