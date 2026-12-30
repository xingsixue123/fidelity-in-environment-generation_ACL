// Reference PC register.
//  - ce is a register: ce <= ~rst at every posedge (reset disables fetch one edge later, release enables one edge later).
//  - pc: if ce==0 (value seen before the edge) -> 0 ; else flush -> new_pc ; else stall[0] -> hold ;
//        else branch_flag_i -> branch_target_address_i ; else pc+4.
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
        if (ce !== 1'b1)             pc <= 32'd0;
        else if (flush)              pc <= new_pc;
        else if (stall[0])           pc <= pc;
        else if (branch_flag_i)      pc <= branch_target_address_i;
        else                         pc <= pc + 32'd4;
    end
endmodule
