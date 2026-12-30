module RefModule (
    input            clk,
    input            rst_n,
    input      [3:0] mul_a,
    input      [3:0] mul_b,
    output reg [7:0] mul_out
);
    wire [7:0] pp0 = mul_b[0] ? {4'd0, mul_a}       : 8'd0;
    wire [7:0] pp1 = mul_b[1] ? {3'd0, mul_a, 1'b0} : 8'd0;
    wire [7:0] pp2 = mul_b[2] ? {2'd0, mul_a, 2'b0} : 8'd0;
    wire [7:0] pp3 = mul_b[3] ? {1'd0, mul_a, 3'b0} : 8'd0;

    reg [7:0] sum_low;
    reg [7:0] sum_high;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            sum_low  <= 8'd0;
            sum_high <= 8'd0;
            mul_out  <= 8'd0;
        end else begin
            sum_low  <= pp0 + pp1;
            sum_high <= pp2 + pp3;
            mul_out  <= sum_low + sum_high;
        end
    end

endmodule
