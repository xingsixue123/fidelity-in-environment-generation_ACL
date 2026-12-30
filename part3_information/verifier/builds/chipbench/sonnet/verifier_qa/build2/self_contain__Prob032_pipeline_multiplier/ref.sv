module RefModule (
    input        clk,
    input        rst_n,
    input  [3:0] mul_a,
    input  [3:0] mul_b,
    output reg [7:0] mul_out
);
    // stage 1: partial products of the current inputs (clocked, no reset needed:
    // the inputs are held at 0 during reset)
    reg [7:0] pp0, pp1, pp2, pp3;
    always @(posedge clk) begin
        pp0 <= mul_b[0] ? {4'b0, mul_a}      : 8'd0;
        pp1 <= mul_b[1] ? {3'b0, mul_a, 1'b0} : 8'd0;
        pp2 <= mul_b[2] ? {2'b0, mul_a, 2'b0} : 8'd0;
        pp3 <= mul_b[3] ? {1'b0, mul_a, 3'b0} : 8'd0;
    end
    // stage 2: sum registered into mul_out (asynchronous active-low reset)
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) mul_out <= 8'd0;
        else        mul_out <= (pp0 + pp1) + (pp2 + pp3);
    end
endmodule
