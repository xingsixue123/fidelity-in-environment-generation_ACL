module RefModule (
    output wire        readM,
    output wire [15:0] address,
    inout  wire [15:0] data,
    input  wire        inputReady,
    input  wire        reset_n,
    input  wire        clk,
    output wire [15:0] num_inst,
    output wire [15:0] output_port
);
    localparam [0:0] FETCH = 1'b0, EXEC = 1'b1;

    reg [0:0]  state;
    reg [15:0] PC;
    reg [15:0] instr_reg;
    reg [15:0] num_inst_reg;

    wire [3:0] opcode = instr_reg[15:12];
    wire [1:0] rs = instr_reg[11:10];
    wire [1:0] rt = instr_reg[9:8];
    wire [1:0] rd = instr_reg[7:6];
    wire [7:0] imm = instr_reg[7:0];
    wire [5:0] func = instr_reg[5:0];

    wire RegDst, Jump, Branch, MemRead_c, MemtoReg, MemWrite, ALUSrc, RegWrite, OpenPort;
    wire [3:0] ALUOp;
    wire [15:0] ReadData1, ReadData2, ALUResult;
    wire bcond;

    Control ctrl (
        .opcode(opcode), .func(func),
        .RegDst(RegDst), .Jump(Jump), .Branch(Branch),
        .MemRead(MemRead_c), .MemtoReg(MemtoReg), .ALUOp(ALUOp),
        .MemWrite(MemWrite), .ALUSrc(ALUSrc), .RegWrite(RegWrite), .OpenPort(OpenPort)
    );

    RF rf (
        .write(RegWrite && (state == EXEC)),
        .clk(clk), .reset_n(reset_n),
        .addr1(rs), .addr2(rt), .addr3(RegDst ? rd : rt),
        .data1(ReadData1), .data2(ReadData2),
        .data3(ALUResult)
    );

    wire [15:0] imm_ext = {{8{imm[7]}}, imm};
    wire [15:0] alu_b = ALUSrc ? imm_ext : ReadData2;

    ALU alu (
        .A(ReadData1), .B(alu_b), .OP(ALUOp),
        .C(ALUResult), .bcond(bcond)
    );

    wire [15:0] next_pc = Jump ? {PC[15:12], instr_reg[11:0]} :
                          ((Branch && bcond) ? (PC + imm_ext) : (PC + 16'd1));

    assign readM = reset_n && (state == FETCH);
    assign address = PC;
    assign num_inst = num_inst_reg;
    assign output_port = ((state == EXEC) && OpenPort) ? ReadData1 : 16'bz;

    always @(posedge clk or negedge reset_n) begin
        if (!reset_n) begin
            state <= FETCH;
            PC <= 16'd0;
            instr_reg <= 16'd0;
            num_inst_reg <= 16'd0;
        end else if (state == FETCH) begin
            if (inputReady) begin
                instr_reg <= data;
                state <= EXEC;
            end
        end else begin
            PC <= next_pc;
            num_inst_reg <= num_inst_reg + 16'd1;
            state <= FETCH;
        end
    end
endmodule
