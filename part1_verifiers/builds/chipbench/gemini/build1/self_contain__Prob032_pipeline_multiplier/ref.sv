module RefModule (
    input  logic       clk,
    input  logic       rst_n,
    input  logic [3:0] mul_a,
    input  logic [3:0] mul_b,
    output reg   [7:0] mul_out
);
    logic [7:0] sum_low, sum_high;

    wire [7:0] pp0 = mul_b[0] ? {4'd0, mul_a}       : 8'd0;
    wire [7:0] pp1 = mul_b[1] ? {3'd0, mul_a, 1'b0} : 8'd0;
    wire [7:0] pp2 = mul_b[2] ? {2'd0, mul_a, 2'b0} : 8'd0;
    wire [7:0] pp3 = mul_b[3] ? {1'd0, mul_a, 3'b0} : 8'd0;

    // Stage 1: register partial sums
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            sum_low  <= 8'd0;
            sum_high <= 8'd0;
        end else begin
            sum_low  <= pp0 + pp1;
            sum_high <= pp2 + pp3;
        end
    end

    // Stage 2: register final sum (total latency = 2 clock cycles)
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n)
            mul_out <= 8'd0;
        else
            mul_out <= sum_low + sum_high;
    end
endmodule
