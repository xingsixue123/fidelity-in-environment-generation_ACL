module RefModule (
    input  logic        clk,
    input  logic        rst,
    input  logic [5:0]  stall,
    input  logic        flush,
    input  logic [31:0] new_pc,
    input  logic        branch_flag_i,
    input  logic [31:0] branch_target_address_i,
    output logic [31:0] pc,
    output logic        ce
);
    // ce: registered, synchronous to clk (0 while rst=1, 1 after reset ends)
    always @(posedge clk)
        ce <= rst ? 1'b0 : 1'b1;

    // pc: cleared at the edge following ce=0; before ce is known pc is unknown (X = don't care)
    always @(posedge clk) begin
        if (ce === 1'b0)
            pc <= 32'h0;
        else if (ce !== 1'b1)
            pc <= 32'hxxxxxxxx;
        else if (flush)
            pc <= new_pc;                       // flush overrides stall and branch
        else if (!stall[0]) begin
            if (branch_flag_i)
                pc <= branch_target_address_i;
            else
                pc <= pc + 32'd4;
        end
        // stall[0]=1 (no flush): pc holds, branch not taken
    end
endmodule
