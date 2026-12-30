module RefModule (
    input            clk,
    input            rst_n,
    input      [3:0] mul_a,
    input      [3:0] mul_b,
    output reg [7:0] mul_out
);

    reg [7:0] sum_01;
    reg [7:0] sum_23;

    wire [7:0] pp0 = mul_b[0] ? {4'd0, mul_a}       : 8'd0;
    wire [7:0] pp1 = mul_b[1] ? {3'd0, mul_a, 1'b0} : 8'd0;
    wire [7:0] pp2 = mul_b[2] ? {2'd0, mul_a, 2'b0} : 8'd0;
    wire [7:0] pp3 = mul_b[3] ? {1'd0, mul_a, 3'b0} : 8'd0;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            sum_01  <= 8'd0;
            sum_23  <= 8'd0;
            mul_out <= 8'd0;
        end else begin
            sum_01  <= pp0 + pp1;
            sum_23  <= pp2 + pp3;
            mul_out <= sum_01 + sum_23;
        end
    end

endmodule
