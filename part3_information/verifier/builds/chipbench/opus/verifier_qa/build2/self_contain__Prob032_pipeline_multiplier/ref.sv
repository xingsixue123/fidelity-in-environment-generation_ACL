`default_nettype wire
module RefModule (
    input            clk,
    input            rst_n,
    input      [3:0] mul_a,
    input      [3:0] mul_b,
    output reg [7:0] mul_out
);
    // stage 1: two partial sums of the shifted partial products
    wire [7:0] pp0 = mul_b[0] ? {4'b0, mul_a}       : 8'd0;
    wire [7:0] pp1 = mul_b[1] ? {3'b0, mul_a, 1'b0} : 8'd0;
    wire [7:0] pp2 = mul_b[2] ? {2'b0, mul_a, 2'b0} : 8'd0;
    wire [7:0] pp3 = mul_b[3] ? {1'b0, mul_a, 3'b0} : 8'd0;
    reg  [7:0] sum01, sum23;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            sum01   <= 8'd0;
            sum23   <= 8'd0;
            mul_out <= 8'd0;
        end else begin
            sum01   <= pp0 + pp1;
            sum23   <= pp2 + pp3;
            mul_out <= sum01 + sum23;
        end
    end
endmodule
