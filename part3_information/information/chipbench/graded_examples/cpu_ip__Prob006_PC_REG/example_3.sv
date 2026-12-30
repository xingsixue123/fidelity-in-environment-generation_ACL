module TopModule(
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
        ce <= ~rst;                       // fetch enabled one edge after reset is released
        if (!ce)                pc <= 32'd0;                    // ce invalid: clear PC
        else if (flush)         pc <= new_pc;                   // flush overrides stall
        else if (stall[0])      pc <= pc;                       // hold, branch not taken
        else if (branch_flag_i) pc <= branch_target_address_i;  // taken branch / jump
        else                    pc <= pc + 32'd4;
    end
endmodule
