// Reference model: d = min(a, b, c) of the inputs sampled at the previous rising edge (2-cycle latency).
// Active-low asynchronous reset clears the input stage and d.
module RefModule (
    input            clk,
    input            rst_n,
    input      [7:0] a,
    input      [7:0] b,
    input      [7:0] c,
    output reg [7:0] d
);
    reg [7:0] m;     // minimum of the inputs sampled at the last edge
    wire [7:0] ab  = (a < b) ? a : b;
    wire [7:0] abc = (ab < c) ? ab : c;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            m <= 8'd0;
            d <= 8'd0;
        end else begin
            m <= abc;
            d <= m;
        end
    end
endmodule
