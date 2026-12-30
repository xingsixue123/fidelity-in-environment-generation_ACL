module RefModule (
    input wire clk,
    input logic rst,
    input logic [5:0] stall,
    input logic flush,
    input logic [31:0] new_pc,
    input logic branch_flag_i,
    input logic [31:0] branch_target_address_i,
    output logic [31:0] pc,
    output logic ce
);
    logic [31:0] pc_r;
    assign pc = pc_r;
    always_ff @(posedge clk) begin
        if (rst) begin
            pc_r <= 32'b0;
            ce <= 1'b0;
        end else begin
            ce <= 1'b1;
            if (flush) pc_r <= new_pc;
            else if (stall[0]) pc_r <= pc_r;
            else if (branch_flag_i) pc_r <= branch_target_address_i;
            else pc_r <= pc_r + 32'd4;
        end
    end
endmodule

