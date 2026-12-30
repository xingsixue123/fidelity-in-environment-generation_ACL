module RefModule (
    input  clk,
    input  rst,
    input  d1,
    input  d2,
    input  sel,
    output reg out1,
    output reg out2,
    output reg out3
);
    reg [15:0] amt;
    always @(*) begin
        if (!rst) begin
            out1 = 1'b0;
            out2 = 1'b0;
            out3 = 1'b0;
        end else if (!sel) begin
            out1 = (amt >= 16'd3);
            out2 = 1'b0;
            out3 = (amt > 16'd3);
        end else begin
            out1 = 1'b0;
            out2 = (amt >= 16'd5);
            out3 = (amt > 16'd5);
        end
    end
    always @(posedge clk or negedge rst) begin
        if (!rst) amt <= 16'd0;
        else if ((!sel && amt >= 16'd3) || (sel && amt >= 16'd5))
            amt <= 16'd0;
        else if (d1)
            amt <= amt + 16'd1;
        else if (d2)
            amt <= amt + 16'd2;
    end
endmodule
