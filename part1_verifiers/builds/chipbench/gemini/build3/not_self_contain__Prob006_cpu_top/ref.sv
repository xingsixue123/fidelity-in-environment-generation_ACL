module Ref_Control (
    input  wire [3:0] opcode,
    input  wire [5:0] func,
    output wire       RegDst,
    output wire       Jump,
    output wire       Branch,
    output wire       MemRead,
    output wire       MemtoReg,
    output reg  [3:0] ALUOp,
    output wire       MemWrite,
    output wire       ALUSrc,
    output wire       RegWrite,
    output wire       OpenPort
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
                        opcode == OPCODE_BGZ || opcode == OPCODE_BLZ || opcode == OPCODE_JMP ||
                        func == FUNC_WWD);
    assign OpenPort = (opcode == OPCODE_R) && (func == FUNC_WWD);

    always @(*) begin
        if ((opcode == OPCODE_R) && (func < 6'd8))
            ALUOp = func[3:0];
        else if (opcode == OPCODE_ADI || opcode == OPCODE_LWD || opcode == OPCODE_SWD)
            ALUOp = 4'd0;
        else if (opcode == OPCODE_ORI)
            ALUOp = 4'd3;
        else if (opcode == OPCODE_LHI)
            ALUOp = 4'd8;
        else if (opcode == OPCODE_BNE)
            ALUOp = 4'd9;
        else if (opcode == OPCODE_BEQ)
            ALUOp = 4'd10;
        else if (opcode == OPCODE_BGZ)
            ALUOp = 4'd11;
        else if (opcode == OPCODE_BLZ)
            ALUOp = 4'd12;
        else
            ALUOp = 4'd15;
    end
endmodule

module Ref_RF (
    input  wire        write,
    input  wire        clk,
    input  wire        reset_n,
    input  wire [1:0]  addr1,
    input  wire [1:0]  addr2,
    input  wire [1:0]  addr3,
    output wire [15:0] data1,
    output wire [15:0] data2,
    input  wire [15:0] data3
);
    reg [63:0] register;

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
    input  wire signed [15:0] A,
    input  wire signed [15:0] B,
    input  wire        [3:0]  OP,
    output reg         [15:0] C,
    output wire               bcond
);
    always @(*) begin
        case (OP)
            4'd0:    C = A + B;
            4'd1:    C = A - B;
            4'd2:    C = A & B;
            4'd3:    C = A | B;
            4'd4:    C = ~A;
            4'd5:    C = ~A + 16'd1;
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

    assign bcond = (OP == 4'd9)  ? (C != 16'd0) :
                   (OP == 4'd10) ? (C == 16'd0) :
                   (OP == 4'd11) ? (C >  16'd0) :
                   1'b0;
endmodule

module RefModule (
    output wire        readM,
    output wire [15:0] address,
    inout  wire [15:0] data,
    input  wire        inputReady,
    input  wire        reset_n,
    input  wire        clk,
    output reg  [15:0] num_inst,
    output wire [15:0] output_port
);
    localparam S_FETCH = 1'b0;
    localparam S_EXEC  = 1'b1;

    reg        state;
    reg [15:0] pc;
    reg [15:0] inst;

    wire       reg_dst;
    wire       jump;
    wire       branch;
    wire       mem_read;
    wire       mem_to_reg;
    wire [3:0] alu_op;
    wire       mem_write;
    wire       alu_src;
    wire       reg_write;
    wire       open_port;

    wire [15:0] rf_data1;
    wire [15:0] rf_data2;
    wire [1:0]  rf_waddr;
    wire        rf_we;

    wire [15:0] imm_sext;
    wire [15:0] alu_b;
    wire [15:0] alu_result;
    wire        bcond;
    wire [15:0] next_pc;

    Ref_Control u_ctrl (
        .opcode   (inst[15:12]),
        .func     (inst[5:0]),
        .RegDst   (reg_dst),
        .Jump     (jump),
        .Branch   (branch),
        .MemRead  (mem_read),
        .MemtoReg (mem_to_reg),
        .ALUOp    (alu_op),
        .MemWrite (mem_write),
        .ALUSrc   (alu_src),
        .RegWrite (reg_write),
        .OpenPort (open_port)
    );

    assign rf_waddr = reg_dst ? inst[7:6] : inst[9:8];
    assign rf_we    = (state == S_EXEC) && reg_write;

    Ref_RF u_rf (
        .write   (rf_we),
        .clk     (clk),
        .reset_n (reset_n),
        .addr1   (inst[11:10]),
        .addr2   (inst[9:8]),
        .addr3   (rf_waddr),
        .data1   (rf_data1),
        .data2   (rf_data2),
        .data3   (alu_result)
    );

    assign imm_sext = {{8{inst[7]}}, inst[7:0]};
    assign alu_b    = alu_src ? imm_sext : rf_data2;

    Ref_ALU u_alu (
        .A     (rf_data1),
        .B     (alu_b),
        .OP    (alu_op),
        .C     (alu_result),
        .bcond (bcond)
    );

    assign next_pc = jump ? {pc[15:12], inst[11:0]} :
                     ((branch && bcond) ? (pc + imm_sext) : (pc + 16'd1));

    always @(posedge clk or negedge reset_n) begin
        if (!reset_n) begin
            state    <= S_FETCH;
            pc       <= 16'd0;
            inst     <= 16'd0;
            num_inst <= 16'd0;
        end else begin
            if (state == S_FETCH) begin
                if (inputReady) begin
                    inst  <= data;
                    state <= S_EXEC;
                end
            end else begin
                pc       <= next_pc;
                num_inst <= num_inst + 16'd1;
                state    <= S_FETCH;
            end
        end
    end

    assign readM       = reset_n && (state == S_FETCH);
    assign address     = pc;
    assign data        = 16'bz;
    assign output_port = (reset_n && (state == S_EXEC) && open_port) ? rf_data1 : 16'bz;
endmodule
