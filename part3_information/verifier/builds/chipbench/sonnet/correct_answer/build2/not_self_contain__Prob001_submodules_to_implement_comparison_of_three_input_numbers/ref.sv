// Reference model: d = min(a,b,c) of the inputs sampled at the previous rising edge (two register stages in total:
// stage 1 samples a/b/c, stage 2 registers their minimum). Asynchronous active-low reset clears everything.
module RefModule (
    input        clk,
    input        rst_n,
    input  [7:0] a,
    input  [7:0] b,
    input  [7:0] c,
    output reg [7:0] d
);
    reg [7:0] ra, rb, rc;
    wire [7:0] mab = (ra < rb) ? ra : rb;
    wire [7:0] mabc = (mab < rc) ? mab : rc;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            ra <= 8'd0; rb <= 8'd0; rc <= 8'd0; d <= 8'd0;
        end else begin
            ra <= a; rb <= b; rc <= c;
            d  <= mabc;
        end
    end
endmodule
