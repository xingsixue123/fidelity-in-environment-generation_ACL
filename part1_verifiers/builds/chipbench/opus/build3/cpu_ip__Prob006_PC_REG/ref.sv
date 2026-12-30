// Reference model: OpenMIPS-style PC register.
// ce is a register: 0 after an edge with rst=1, 1 after an edge with rst=0.
// pc is cleared at an edge where the (registered) ce is 0; otherwise flush > stall[0] > branch > +4.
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
        if (rst) ce <= 1'b0;
        else     ce <= 1'b1;
    end

    always @(posedge clk) begin
        if (ce === 1'b0)
            pc <= 32'h0;
        else if (ce !== 1'b1)
            pc <= 32'hxxxxxxxx;          // before the first reset: unknown
        else if (flush)
            pc <= new_pc;
        else if (stall[0] == 1'b0) begin
            if (branch_flag_i) pc <= branch_target_address_i;
            else               pc <= pc + 32'd4;
        end
    end
endmodule
