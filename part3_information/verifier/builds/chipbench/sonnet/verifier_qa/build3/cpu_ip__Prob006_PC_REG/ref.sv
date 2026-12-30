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
    // ce: registered, synchronous with the clock
    always @(posedge clk) begin
        if (rst == 1'b1) ce <= 1'b0;
        else             ce <= 1'b1;
    end

    // pc priority: ce==0 (clear) > flush > stall[0] (hold, branch blocked) > branch > pc+4
    always @(posedge clk) begin
        if (ce == 1'b0)
            pc <= 32'h0;
        else if (flush == 1'b1)
            pc <= new_pc;
        else if (stall[0] == 1'b1)
            pc <= pc;
        else if (branch_flag_i == 1'b1)
            pc <= branch_target_address_i;
        else
            pc <= pc + 32'd4;
    end
endmodule
