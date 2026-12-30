// Reference model: 4x4 unsigned pipelined multiplier, fixed latency of 2 clock cycles.
// Stage 1 registers the four partial products of the current inputs, stage 2 registers their sum into mul_out.
// The asynchronous active-low reset clears every register of the pipeline.
module RefModule (
    input            clk,
    input            rst_n,
    input      [3:0] mul_a,
    input      [3:0] mul_b,
    output reg [7:0] mul_out
);
    reg [7:0] part0, part1, part2, part3;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            part0   <= 8'd0;
            part1   <= 8'd0;
            part2   <= 8'd0;
            part3   <= 8'd0;
            mul_out <= 8'd0;
        end else begin
            part0   <= mul_b[0] ? ({4'd0, mul_a})      : 8'd0;
            part1   <= mul_b[1] ? ({4'd0, mul_a} << 1) : 8'd0;
            part2   <= mul_b[2] ? ({4'd0, mul_a} << 2) : 8'd0;
            part3   <= mul_b[3] ? ({4'd0, mul_a} << 3) : 8'd0;
            mul_out <= part0 + part1 + part2 + part3;
        end
    end
endmodule
