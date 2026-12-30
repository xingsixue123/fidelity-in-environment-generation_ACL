`timescale 1ns/1ps

module RefModule(
    output readM,
    output [15:0] address,
    inout [15:0] data,
    input inputReady,
    input reset_n,
    input clk,
    output [15:0] num_inst,
    output [15:0] output_port
);
    localparam FETCH = 1'b0;
    localparam EXEC  = 1'b1;

    reg [15:0] pc;
    reg [15:0] inst;
    reg [15:0] num_inst_r;
    reg [15:0] data_reg;
    reg state;

    wire [3:0] opcode = inst[15:12];
    wire [5:0] func   = inst[5:0];
    wire RegDst, Jump, Branch, MemRead, MemtoReg, MemWrite, ALUSrc, RegWrite, OpenPort;
    wire [3:0] ALUOp;
    wire [15:0] rf_data1, rf_data2;
    wire [15:0] imm_ext = {{8{inst[7]}}, inst[7:0]};
    wire [15:0] alu_b = ALUSrc ? imm_ext : rf_data2;
    wire [15:0] alu_c;
    wire bcond;
    wire [1:0] write_addr = RegDst ? inst[7:6] : inst[9:8];
    wire [15:0] write_data = MemtoReg ? data_reg : alu_c;
    wire rf_write = (state == EXEC) && RegWrite;
    wire [15:0] branch_target = pc + imm_ext;
    wire [15:0] jump_target = {pc[15:12], inst[11:0]};
    wire [15:0] next_pc = Jump ? jump_target : ((Branch && bcond) ? branch_target : (pc + 16'd1));

    Control ctrl(.opcode(opcode), .func(func), .RegDst(RegDst), .Jump(Jump),
        .Branch(Branch), .MemRead(MemRead), .MemtoReg(MemtoReg), .ALUOp(ALUOp),
        .MemWrite(MemWrite), .ALUSrc(ALUSrc), .RegWrite(RegWrite), .OpenPort(OpenPort));

    RF rf(.write(rf_write), .clk(clk), .reset_n(reset_n),
        .addr1(inst[11:10]), .addr2(inst[9:8]), .addr3(write_addr),
        .data1(rf_data1), .data2(rf_data2), .data3(write_data));

    ALU alu(.A(rf_data1), .B(alu_b), .OP(ALUOp), .C(alu_c), .bcond(bcond));

    assign readM = reset_n && (state == FETCH);
    assign address = pc;
    assign num_inst = num_inst_r;
    assign output_port = (reset_n && (state == EXEC) && OpenPort) ? rf_data1 : 16'bz;
    assign data = (reset_n && (state == EXEC) && MemWrite) ? rf_data2 : 16'bz;

    always @(posedge clk or negedge reset_n) begin
        if (!reset_n) begin
            pc <= 16'd0;
            inst <= 16'd0;
            num_inst_r <= 16'd0;
            data_reg <= 16'd0;
            state <= FETCH;
        end else begin
            case (state)
                FETCH: begin
                    if (inputReady) begin
                        inst <= data;
                        state <= EXEC;
                    end
                end
                EXEC: begin
                    data_reg <= data;
                    pc <= next_pc;
                    num_inst_r <= num_inst_r + 16'd1;
                    state <= FETCH;
                end
                default: begin
                    pc <= 16'd0;
                    num_inst_r <= 16'd0;
                    state <= FETCH;
                end
            endcase
        end
    end
endmodule
