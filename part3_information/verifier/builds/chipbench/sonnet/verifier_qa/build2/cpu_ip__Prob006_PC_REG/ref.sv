// Reference: PC register. ce is a register (0 while rst, 1 from the first edge with rst low on);
// pc is cleared while the registered ce is 0, otherwise priority: flush > stall[0] (holds, blocks branch) > branch > pc+4.
// pc/ce are X until the first clock edges of the start-up reset (X = don't-care in the testbench).
module RefModule (
    input         clk,
    input         rst,
    input  [5:0]  stall,
    input         flush,
    input  [31:0] new_pc,
    input         branch_flag_i,
    input  [31:0] branch_target_address_i,
    output reg [31:0] pc,
    output reg        ce
);
    always @(posedge clk) begin
        if (rst) ce <= 1'b0;
        else     ce <= 1'b1;
    end
    always @(posedge clk) begin
        if (ce == 1'b0)          pc <= 32'h0;
        else if (flush)          pc <= new_pc;
        else if (stall[0])       pc <= pc;
        else if (branch_flag_i)  pc <= branch_target_address_i;
        else                     pc <= pc + 32'd4;
    end
endmodule
