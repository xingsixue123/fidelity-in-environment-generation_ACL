`timescale 1 ps/1 ps
`default_nettype wire

// Reference model: PC register.
//  - ce is registered: ce <= ~rst at every rising edge.
//  - pc: if ce==0 (before the edge) -> 0; else flush -> new_pc; else if !stall[0] ->
//    branch ? target : pc+4; else hold.
//  - At an edge where rst=1 but ce is still 1 the task allows both "pc <= 0" (reset acts on pc
//    directly) and "normal update" (pc is only cleared one edge later through ce=0):
//    pc is X (don't care) for that one cycle.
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
        else if (rst === 1'b1)
            pc <= 32'bx;
        else if (flush)
            pc <= new_pc;
        else if (!stall[0])
            pc <= branch_flag_i ? branch_target_address_i : pc + 32'd4;
    end
endmodule
