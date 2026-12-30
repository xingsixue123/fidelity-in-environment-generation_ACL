// Reference model: PC register. ce is a registered copy of ~rst; pc is cleared at an edge where ce (before the edge) is 0.
// Priority at an edge with ce=1: flush > (stall[0] hold) > branch > pc+4.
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
        if (rst) ce <= 1'b0;
        else     ce <= 1'b1;
    end

    always @(posedge clk) begin
        if (ce == 1'b0) begin
            pc <= 32'd0;
        end else begin
            if (flush) begin
                pc <= new_pc;
            end else if (!stall[0]) begin
                if (branch_flag_i) pc <= branch_target_address_i;
                else               pc <= pc + 32'd4;
            end
        end
    end
endmodule
