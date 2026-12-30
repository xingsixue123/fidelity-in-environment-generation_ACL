module RefModule(
    input  wire       clk,
    input  wire       rst_n,
    input  wire [7:0] a,
    input  wire [7:0] b,
    input  wire [7:0] c,
    output reg  [7:0] d
);
    reg [7:0] stage1;
    reg [7:0] ab_min;
    reg [7:0] abc_min;
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            stage1 <= 8'd0;
            d <= 8'd0;
            ab_min <= 8'd0;
            abc_min <= 8'd0;
        end else begin
            ab_min = (a < b) ? a : b;
            abc_min = (ab_min < c) ? ab_min : c;
            stage1 <= abc_min;
            d <= stage1;
        end
    end
endmodule
