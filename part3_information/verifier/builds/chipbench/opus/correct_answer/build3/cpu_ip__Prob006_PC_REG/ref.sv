// Reference model: program counter register.
//  ce  <= ~rst at every rising edge.
//  pc  : if ce (current value) is 0 -> cleared; else flush -> new_pc; else if !stall[0]:
//        branch -> target, otherwise pc + 4; stall[0]=1 -> hold.
// The specification does not say whether rst itself clears pc at the first edge of a reset that
// arrives while ce=1 (ce only drops at that edge); pc is 'x (not compared) after such an edge.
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
    always @(posedge clk) begin
        ce <= ~rst;
        if (ce === 1'b0)
            pc <= 32'd0;
        else if (rst)
            pc <= 32'hxxxxxxxx;                     // unspecified (see above)
        else if (flush)
            pc <= new_pc;
        else if (!stall[0])
            pc <= branch_flag_i ? branch_target_address_i : pc + 32'd4;
    end
endmodule
