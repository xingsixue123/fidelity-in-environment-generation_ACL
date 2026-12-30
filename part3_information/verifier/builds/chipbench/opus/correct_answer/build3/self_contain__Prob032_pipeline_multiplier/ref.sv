// Reference model: 4x4 unsigned multiplier with a latency of exactly 2 rising edges (both pipeline stages
// cleared by the asynchronous active-low reset, so the first two outputs after reset are 0).
module RefModule (
    input  wire       clk,
    input  wire       rst_n,
    input  wire [3:0] mul_a,
    input  wire [3:0] mul_b,
    output reg  [7:0] mul_out
);
    reg [7:0] p1;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            p1 <= 8'd0; mul_out <= 8'd0;
        end else begin
            p1      <= mul_a * mul_b;
            mul_out <= p1;
        end
    end
endmodule
