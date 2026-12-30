module RefModule(
    output reg readM,
    output reg [15:0] address,
    inout wire [15:0] data,
    input inputReady,
    input reset_n,
    input clk,
    output reg [15:0] num_inst,
    output reg [15:0] output_port
);
localparam FETCH = 2'd0, EXEC = 2'd1;
reg [1:0] state;
reg [15:0] pc;
reg [15:0] instruction;
reg [15:0] regs [0:3];
wire [3:0] opcode = instruction[15:12];
wire [1:0] rs = instruction[11:10];
wire [1:0] rt = instruction[9:8];
wire [1:0] rd = instruction[7:6];
wire [5:0] func = instruction[5:0];
wire [15:0] imm_signed = {{8{instruction[7]}}, instruction[7:0]};
wire [15:0] imm_zero = {8'd0, instruction[7:0]};
reg [15:0] alu_result;
reg write_reg;
reg [1:0] write_addr;
reg take_branch;
reg [15:0] next_pc;
integer i;

always @* begin
    alu_result = 16'd0; write_reg = 1'b0; write_addr = 2'd0; take_branch = 1'b0; next_pc = pc + 16'd1;
    case (opcode)
        4'd4: begin alu_result = regs[rs] + imm_signed; write_reg=1; write_addr=rt; end
        4'd5: begin alu_result = regs[rs] | imm_zero; write_reg=1; write_addr=rt; end
        4'd6: begin alu_result = {instruction[7:0], 8'd0}; write_reg=1; write_addr=rt; end
        4'd1: begin alu_result = regs[rs] - regs[rt]; take_branch=(regs[rs]==regs[rt]); next_pc=pc+ {{11{instruction[7]}},instruction[7:0]}; end
        4'd9: next_pc = {pc[15:12], instruction[11:0]};
        4'd15: case (func)
            6'd0: begin alu_result=regs[rs]+regs[rt]; write_reg=1; write_addr=rd; end
            6'd1: begin alu_result=regs[rs]-regs[rt]; write_reg=1; write_addr=rd; end
            6'd3: begin alu_result=regs[rs]|regs[rt]; write_reg=1; write_addr=rd; end
            default: ;
        endcase
        default: ;
    endcase
end

always @(posedge clk or negedge reset_n) begin
    if (!reset_n) begin
        state <= FETCH; pc <= 16'd0; num_inst <= 16'd0; readM <= 1'b0; address <= 16'd0;
        output_port <= 16'bz; instruction <= 16'd0;
        for (i=0;i<4;i=i+1) regs[i] <= 16'd0;
    end else if (state == FETCH) begin
        if (inputReady) begin
            instruction <= data;
            state <= EXEC;
            readM <= 1'b0;
            address <= pc;
            output_port <= ((opcode == 4'd15) && (func == 6'd28)) ? regs[rs] : 16'bz;
        end
    end else begin
        pc <= next_pc;
        num_inst <= num_inst + 16'd1;
        readM <= 1'b1;
        address <= next_pc;
        output_port <= 16'bz;
        state <= FETCH;
        if (write_reg) regs[write_addr] <= alu_result;
    end
end
endmodule
