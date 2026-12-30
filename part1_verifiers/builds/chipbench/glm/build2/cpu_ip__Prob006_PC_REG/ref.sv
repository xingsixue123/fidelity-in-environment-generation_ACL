module RefModule(
    input clk,
    input rst,
    input [5:0] stall,
    input flush,
    input [31:0] new_pc,
    input branch_flag_i,
    input [31:0] branch_target_address_i,
    output logic [31:0] pc,
    output logic ce
);
    always_ff @(posedge clk) begin
        if (rst) begin ce <= 0; pc <= 0; end
        else begin
            ce <= 1;
            if (flush) pc <= new_pc;
            else if (!stall[0] && branch_flag_i) pc <= branch_target_address_i;
            else if (!stall[0]) pc <= pc + 4;
        end
    end
endmodule
