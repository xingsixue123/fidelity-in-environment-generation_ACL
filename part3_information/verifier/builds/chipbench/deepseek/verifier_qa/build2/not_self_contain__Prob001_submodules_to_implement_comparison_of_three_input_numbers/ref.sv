module RefModule (
    input  wire       clk,
    input  wire       rst_n,
    input  wire [7:0] a,
    input  wire [7:0] b,
    input  wire [7:0] c,
    output reg  [7:0] d
);
    reg [7:0] a1, b1, c1;
    wire [7:0] min_ab = (a1 < b1) ? a1 : b1;
    wire [7:0] min_abc = (min_ab < c1) ? min_ab : c1;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            a1 <= 8'd0;
            b1 <= 8'd0;
            c1 <= 8'd0;
            d  <= 8'd0;
        end else begin
            a1 <= a;
            b1 <= b;
            c1 <= c;
            d  <= min_abc;
        end
    end
endmodule
