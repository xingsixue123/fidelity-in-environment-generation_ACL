module RefModule (
    input clk,
    input rst_n,
    input [3:0] mul_a,
    input [3:0] mul_b,
    output reg [7:0] mul_out
);
    // 2-stage pipelined unsigned 4x4 multiplier.
    // stage 1: registered partial products of the current inputs; stage 2: registered sum -> mul_out.
    // Inputs sampled at edge n appear at mul_out after edge n+1 (two cycles after they were applied).
    reg [7:0] pp0, pp1, pp2, pp3;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            pp0 <= 8'd0; pp1 <= 8'd0; pp2 <= 8'd0; pp3 <= 8'd0;
            mul_out <= 8'd0;
        end else begin
            pp0 <= mul_b[0] ? {4'd0, mul_a}       : 8'd0;
            pp1 <= mul_b[1] ? {3'd0, mul_a, 1'b0} : 8'd0;
            pp2 <= mul_b[2] ? {2'd0, mul_a, 2'b0} : 8'd0;
            pp3 <= mul_b[3] ? {1'd0, mul_a, 3'b0} : 8'd0;
            mul_out <= pp0 + pp1 + pp2 + pp3;
        end
    end
endmodule
