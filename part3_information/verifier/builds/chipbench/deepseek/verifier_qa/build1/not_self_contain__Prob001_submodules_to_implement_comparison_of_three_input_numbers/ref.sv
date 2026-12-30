module RefModule(
    input clk,
    input rst_n,
    input [7:0] a,
    input [7:0] b,
    input [7:0] c,
    output reg [7:0] d
);
    reg [7:0] stage;
    wire [7:0] mn = (a < b) ? ((a < c) ? a : c) : ((b < c) ? b : c);
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin stage <= 8'd0; d <= 8'd0; end
        else begin stage <= mn; d <= stage; end
    end
endmodule
