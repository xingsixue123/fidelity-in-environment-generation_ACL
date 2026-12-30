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
    // ce is a registered (synchronous) copy of ~rst.
    always @(posedge clk) begin
        if (rst) ce <= 1'b0;
        else     ce <= 1'b1;
    end

    // Priority: ce==0 (clear) > flush > stall[0] (hold) > branch > +4
    always @(posedge clk) begin
        if (rst || !ce)
            pc <= 32'd0;
        else if (flush)
            pc <= new_pc;
        else if (!stall[0]) begin
            if (branch_flag_i) pc <= branch_target_address_i;
            else               pc <= pc + 32'd4;
        end
    end
endmodule
