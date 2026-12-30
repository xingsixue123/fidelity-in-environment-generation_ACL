module RefModule(
    input clk,
    input rst_n,
    input [7:0] a,
    input [7:0] b,
    input [7:0] c,
    output reg [7:0] d
);
    reg [7:0] a_r, b_r, c_r;
    wire [7:0] min_ab = (a_r < b_r) ? a_r : b_r;
    wire [7:0] min_abc = (min_ab < c_r) ? min_ab : c_r;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            a_r <= 0; b_r <= 0; c_r <= 0; d <= 0;
        end else begin
            a_r <= a; b_r <= b; c_r <= c;
            d <= min_abc;
        end
    end
endmodule
