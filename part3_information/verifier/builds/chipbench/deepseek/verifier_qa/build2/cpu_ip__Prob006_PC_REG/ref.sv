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
    always @(posedge clk or posedge rst) begin
        if (rst) begin
            pc <= 32'd0;
            ce <= 1'b0;
        end else begin
            ce <= 1'b1;
            if (!ce)
                pc <= 32'd0;
            else if (flush)
                pc <= new_pc;
            else if (stall[0])
                pc <= pc;
            else if (branch_flag_i)
                pc <= branch_target_address_i;
            else
                pc <= pc + 32'd4;
        end
    end
endmodule
