module RefModule (
    input             clk,
    input             rst,
    input      [5:0]  stall,
    input             flush,
    input      [31:0] new_pc,
    input             branch_flag_i,
    input      [31:0] branch_target_address_i,
    output reg [31:0] pc,
    output reg        ce
);
    // ce is a registered copy of ~rst; pc is cleared on edges where ce (old value) is 0.
    always @(posedge clk) begin
        ce <= ~rst;
        if (ce == 1'b0)          pc <= 32'd0;
        else if (flush)          pc <= new_pc;                   // flush wins over stall
        else if (stall[0])       pc <= pc;                       // hold, branch not taken
        else if (branch_flag_i)  pc <= branch_target_address_i;
        else                     pc <= pc + 32'd4;
    end
endmodule
