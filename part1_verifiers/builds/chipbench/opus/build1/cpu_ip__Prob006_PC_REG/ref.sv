// Reference: OpenMIPS-style PC register (all synchronous, posedge clk).
//   ce <= ~rst (registered).
//   if ce == 0 (pre-edge value): pc <= 0
//   else if flush: pc <= new_pc            (even when stall[0] = 1)
//   else if stall[0] == 0: pc <= branch_flag_i ? branch_target_address_i : pc + 4
//   else pc holds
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
        ce <= ~rst;
    end
    always @(posedge clk) begin
        if (ce == 1'b0)       pc <= 32'h0;
        else if (flush)       pc <= new_pc;
        else if (!stall[0])   pc <= branch_flag_i ? branch_target_address_i : pc + 32'd4;
    end
endmodule
