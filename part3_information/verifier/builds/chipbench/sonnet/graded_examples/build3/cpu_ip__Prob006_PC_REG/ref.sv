// Reference model: program counter register with chip-enable.
//   ce  <= ~rst                                  (registered; changes only at a clock edge)
//   pc  : if ce==0 -> 0 ; else flush -> new_pc ; else stall[0] -> hold ;
//         else branch_flag_i -> branch_target_address_i ; else pc + 4
// ce and pc are X until the first clock edge / until ce has been seen low (don't care in the testbench).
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
    always @(posedge clk) begin
        if (rst === 1'b1)      ce <= 1'b0;
        else if (rst === 1'b0) ce <= 1'b1;
        else                   ce <= 1'bx;
    end

    always @(posedge clk) begin
        if (ce === 1'b0)
            pc <= 32'd0;
        else if (ce === 1'b1) begin
            if (flush)              pc <= new_pc;
            else if (stall[0])      pc <= pc;
            else if (branch_flag_i) pc <= branch_target_address_i;
            else                    pc <= pc + 32'd4;
        end
        else
            pc <= 32'bx;
    end
endmodule
