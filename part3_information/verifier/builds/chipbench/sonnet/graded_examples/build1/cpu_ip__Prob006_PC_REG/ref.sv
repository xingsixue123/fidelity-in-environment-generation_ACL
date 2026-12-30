`timescale 1ns/1ps
`default_nettype wire
module RefModule (
    input  wire        clk,
    input  wire        rst,
    input  wire [5:0]  stall,
    input  wire        flush,
    input  wire [31:0] new_pc,
    input  wire        branch_flag_i,
    input  wire [31:0] branch_target_address_i,
    output reg  [31:0] pc,
    output reg         ce
);
    // ce: registered, follows ~rst at every rising clock edge (1 = fetch enabled, 0 = chip disabled)
    always @(posedge clk) begin
        if (rst) ce <= 1'b0;
        else     ce <= 1'b1;
    end

    // pc: while the (registered) ce is 0 it is cleared at the next clock edge; otherwise
    //     flush > stall[0] (hold, branch ignored) > branch > +4
    always @(posedge clk) begin
        if (ce == 1'b0)                 pc <= 32'd0;
        else if (flush)                 pc <= new_pc;
        else if (stall[0])              pc <= pc;
        else if (branch_flag_i)         pc <= branch_target_address_i;
        else                            pc <= pc + 32'd4;
    end
endmodule
