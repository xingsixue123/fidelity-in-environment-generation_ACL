// Reference model: PC register (OpenMIPS-style pc_reg), synchronous, posedge clk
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
    // ce: registered, changes only at a clock edge
    always @(posedge clk) begin
        if (rst == 1'b1) ce <= 1'b0;
        else             ce <= 1'b1;
    end

    // pc: cleared at the edge following ce==0 (uses the pre-edge value of ce)
    always @(posedge clk) begin
        if (ce == 1'b0) begin
            pc <= 32'h00000000;
        end else if (flush == 1'b1) begin
            pc <= new_pc;
        end else if (stall[0] == 1'b0) begin
            if (branch_flag_i == 1'b1) pc <= branch_target_address_i;
            else                       pc <= pc + 32'd4;
        end
    end
endmodule
