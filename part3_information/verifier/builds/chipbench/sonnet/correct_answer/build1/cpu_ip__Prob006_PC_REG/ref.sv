// Reference model for PC_REG (written from the task prompt).
// ce is a register: ce <= ~rst at every rising clock edge (changes only at a clock edge).
// pc is a register: cleared when ce (the registered value, before the edge) is 0, otherwise
// flush -> new_pc, else stall[0] -> hold, else branch -> target, else pc + 4.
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
        ce <= ~rst;
        if (ce == 1'b0) begin
            pc <= 32'd0;
        end else if (flush) begin
            pc <= new_pc;
        end else if (!stall[0]) begin
            if (branch_flag_i) pc <= branch_target_address_i;
            else               pc <= pc + 32'd4;
        end
    end
endmodule
