// Reference: program-counter register (two-process style as in the classic MIPS-like CPU).
//   ce  <= !rst                           (registered; changes only on a clock edge)
//   pc  <= 0                  if ce == 0  (ce as it was BEFORE this edge)
//          new_pc             else if flush
//          pc (hold)          else if stall[0]
//          branch_target      else if branch_flag_i
//          pc + 4             otherwise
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
    always @(posedge clk) begin
        if (rst) ce <= 1'b0;
        else     ce <= 1'b1;
    end

    always @(posedge clk) begin
        if (ce == 1'b0) begin
            pc <= 32'h0000_0000;
        end else if (flush) begin
            pc <= new_pc;
        end else if (!stall[0]) begin
            if (branch_flag_i) pc <= branch_target_address_i;
            else               pc <= pc + 32'd4;
        end
    end
endmodule
