// Reference: minimum of three 8-bit unsigned numbers, two register stages,
// asynchronous active-low reset (both stages cleared).
module RefModule (
    input            clk,
    input            rst_n,
    input      [7:0] a,
    input      [7:0] b,
    input      [7:0] c,
    output reg [7:0] d
);
    reg [7:0] stage1;
    wire [7:0] min_ab  = (a < b) ? a : b;
    wire [7:0] min_abc = (min_ab < c) ? min_ab : c;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            stage1 <= 8'd0;
            d      <= 8'd0;
        end else begin
            stage1 <= min_abc;
            d      <= stage1;
        end
    end
endmodule
