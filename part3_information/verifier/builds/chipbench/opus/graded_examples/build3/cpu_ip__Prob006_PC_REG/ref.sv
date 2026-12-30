`default_nettype wire

// Reference PC register (OpenMIPS-style pc_reg).
//  - ce: registered, synchronous: rst=1 at a posedge -> ce=0, else ce=1.
//  - pc: at each posedge, using the ce value before the edge:
//      ce==0           -> pc = 0
//      flush           -> pc = new_pc       (even when stall[0]=1)
//      stall[0]        -> pc holds          (branch not taken)
//      branch_flag_i   -> pc = branch_target_address_i
//      otherwise       -> pc = pc + 4
//  Before the first reset ce is unknown, so pc is driven X (don't care) until
//  ce has been 0 at a clock edge.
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
        if (ce === 1'b0)        pc <= 32'h0000_0000;
        else if (ce !== 1'b1)   pc <= 32'hxxxx_xxxx;     // never reset yet
        else if (flush)         pc <= new_pc;
        else if (!stall[0]) begin
            if (branch_flag_i)  pc <= branch_target_address_i;
            else                pc <= pc + 32'd4;
        end
    end

    always @(posedge clk) begin
        if (rst) ce <= 1'b0;
        else     ce <= 1'b1;
    end
endmodule
